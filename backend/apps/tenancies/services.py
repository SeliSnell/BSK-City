"""Tenancy lifecycle service — the single source of truth for status transitions.

All status changes after a tenancy is created must go through these functions
so the state machine and preconditions are enforced server-side. Views and
serializers never mutate ``Tenancy.status`` directly outside of create()
(where the model default DRAFT applies).

Lifecycle:
    DRAFT -> PENDING_APPROVAL -> PENDING_ACTIVATION -> ACTIVE -> EXPIRED/TERMINATED
    DRAFT / PENDING_APPROVAL / PENDING_ACTIVATION -> CANCELLED

EXPIRED, TERMINATED and CANCELLED are terminal.

Overlap validation (no two active tenancies on the same unit in the same
period) is enforced inside ``Tenancy.clean()`` (P1-LEASE-03). Every transition
and term change is recorded as an immutable ``TenancyEvent`` (P1-LEASE-04).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone

from apps.communications.models import NotificationCategory
from apps.communications.notification_service import create_notification

from .models import Tenancy, TenancyEvent, TenancyEventType, TenancyStatus


class TenancyTransitionError(Exception):
    """Raised when a requested lifecycle transition is not allowed."""

    def __init__(self, message: str, errors: Optional[dict] = None):
        super().__init__(message)
        self.message = message
        self.errors = errors or {}


# Map of source status -> set of statuses a tenancy may move to from there.
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    TenancyStatus.DRAFT: {
        TenancyStatus.PENDING_APPROVAL,
        TenancyStatus.CANCELLED,
    },
    TenancyStatus.PENDING_APPROVAL: {
        TenancyStatus.PENDING_ACTIVATION,
        TenancyStatus.CANCELLED,
    },
    TenancyStatus.PENDING_ACTIVATION: {
        TenancyStatus.ACTIVE,
        TenancyStatus.CANCELLED,
    },
    TenancyStatus.ACTIVE: {
        TenancyStatus.TERMINATED,
        TenancyStatus.EXPIRED,
    },
    TenancyStatus.EXPIRED: set(),
    TenancyStatus.TERMINATED: set(),
    TenancyStatus.CANCELLED: set(),
}

STATUS_LABELS = dict(TenancyStatus.choices)


# ---------------------------------------------------------------------------
# Audit log helpers (P1-LEASE-04)
# ---------------------------------------------------------------------------
# Lease terms whose modification must be recorded. Free-text notes are
# deliberately excluded — they are not lease terms.
TRACKED_TERM_FIELDS = (
    "agreement_reference",
    "tenancy_type",
    "start_date",
    "end_date",
    "rent_amount",
    "currency",
    "payment_frequency",
    "payment_due_day",
    "security_deposit",
    "property",
    "property_unit",
    "tenant",
)


def record_event(
    tenancy: Tenancy,
    event_type: str,
    *,
    actor=None,
    description: str = "",
    from_status: Optional[str] = None,
    to_status: Optional[str] = None,
    changes: Optional[dict] = None,
) -> TenancyEvent:
    """Create an immutable TenancyEvent audit record for ``tenancy``.

    Must be called within the same transaction as the change it documents so
    the event and the underlying record stay consistent.
    """
    return TenancyEvent.objects.create(
        organization=tenancy.organization,
        tenancy=tenancy,
        event_type=event_type,
        from_status=from_status,
        to_status=to_status,
        description=description or "",
        changes=changes or {},
        actor=actor,
    )


def snapshot_tenancy_terms(tenancy: Tenancy) -> dict:
    """Capture the human-readable value of auditable lease terms.

    Called before an update so ``record_terms_change`` can diff the before/
    after state and log only the fields that actually changed.
    """
    return {
        "agreement_reference": tenancy.agreement_reference,
        "tenancy_type": tenancy.tenancy_type,
        "start_date": tenancy.start_date.isoformat() if tenancy.start_date else None,
        "end_date": tenancy.end_date.isoformat() if tenancy.end_date else None,
        "rent_amount": str(tenancy.rent_amount) if tenancy.rent_amount is not None else None,
        "currency": tenancy.currency,
        "payment_frequency": tenancy.payment_frequency,
        "payment_due_day": tenancy.payment_due_day,
        "security_deposit": (
            str(tenancy.security_deposit) if tenancy.security_deposit is not None else None
        ),
        "property": tenancy.property.property_reference if tenancy.property_id else None,
        "property_unit": (
            tenancy.property_unit.unit_reference if tenancy.property_unit_id else None
        ),
        "tenant": tenancy.tenant.tenant_reference if tenancy.tenant_id else None,
    }


def record_terms_change(tenancy: Tenancy, before: dict, *, actor=None) -> dict:
    """Record a TERMS_UPDATED event when auditable terms changed.

    Returns the dict of changed fields (empty when nothing tracked changed).
    """
    after = snapshot_tenancy_terms(tenancy)
    changes = {}
    for field in TRACKED_TERM_FIELDS:
        if before.get(field) != after.get(field):
            changes[field] = {"from": before.get(field), "to": after.get(field)}
    if changes:
        record_event(
            tenancy,
            TenancyEventType.TERMS_UPDATED,
            actor=actor,
            description="Tenancy terms updated.",
            changes=changes,
        )
    return changes


def _assert_transition(tenancy: Tenancy, target: str) -> None:
    """Raise if ``tenancy`` cannot move to ``target`` from its current status."""
    allowed = ALLOWED_TRANSITIONS.get(tenancy.status, set())
    if target not in allowed:
        raise TenancyTransitionError(
            f"A tenancy in status '{STATUS_LABELS[tenancy.status]}' "
            f"cannot transition to '{STATUS_LABELS[target]}'."
        )


def _save_status(tenancy: Tenancy, update_fields: list[str]) -> Tenancy:
    """Persist the tenancy with the supplied update_fields list.

    Model validation (including P1-LEASE-03 overlap checks) runs inside
    ``save()`` via ``clean()``. A transition that fails that validation is
    surfaced as a ``TenancyTransitionError`` so the API returns a structured
    400 response rather than an unhandled 500.
    """
    update_fields = list(dict.fromkeys(update_fields + ["updated_at"]))
    try:
        tenancy.save(update_fields=update_fields)
    except DjangoValidationError as exc:
        raise TenancyTransitionError(
            "Tenancy cannot be advanced while it fails validation.",
            errors=exc.message_dict,
        ) from exc
    return tenancy


def _coerce_date(value, field_label: str = "termination_date") -> date:
    """Coerce a request value (str | date | None) into a date, validating format."""
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            raise TenancyTransitionError(
                f"Invalid {field_label} format.",
                errors={field_label: "Enter a valid date (YYYY-MM-DD)."},
            )
    raise TenancyTransitionError(
        f"Invalid {field_label} format.",
        errors={field_label: "Enter a valid date (YYYY-MM-DD)."},
    )


@transaction.atomic
def submit_for_approval(tenancy: Tenancy, actor=None) -> Tenancy:
    """DRAFT -> PENDING_APPROVAL."""
    _assert_transition(tenancy, TenancyStatus.PENDING_APPROVAL)
    from_status = tenancy.status
    tenancy.status = TenancyStatus.PENDING_APPROVAL
    tenancy = _save_status(tenancy, ["status"])
    record_event(
        tenancy,
        TenancyEventType.SUBMITTED_FOR_APPROVAL,
        actor=actor,
        from_status=from_status,
        to_status=TenancyStatus.PENDING_APPROVAL,
        description="Tenancy submitted for approval.",
    )
    return tenancy


@transaction.atomic
def approve(tenancy: Tenancy, actor=None) -> Tenancy:
    """PENDING_APPROVAL -> PENDING_ACTIVATION."""
    _assert_transition(tenancy, TenancyStatus.PENDING_ACTIVATION)
    from_status = tenancy.status
    tenancy.status = TenancyStatus.PENDING_ACTIVATION
    tenancy = _save_status(tenancy, ["status"])
    record_event(
        tenancy,
        TenancyEventType.APPROVED,
        actor=actor,
        from_status=from_status,
        to_status=TenancyStatus.PENDING_ACTIVATION,
        description="Tenancy approved and pending activation.",
    )
    return tenancy


@transaction.atomic
def activate(tenancy: Tenancy, actor=None) -> Tenancy:
    """PENDING_ACTIVATION -> ACTIVE, after preconditions are met."""
    _assert_transition(tenancy, TenancyStatus.ACTIVE)
    errors = {}
    if not tenancy.start_date:
        errors["start_date"] = "A start date is required before activation."
    if tenancy.rent_amount is None or tenancy.rent_amount <= Decimal("0"):
        errors["rent_amount"] = "Rent amount must be greater than zero before activation."
    if errors:
        raise TenancyTransitionError(
            "Tenancy cannot be activated until required terms are set.",
            errors=errors,
        )
    from_status = tenancy.status
    tenancy.status = TenancyStatus.ACTIVE
    tenancy = _save_status(tenancy, ["status"])
    record_event(
        tenancy,
        TenancyEventType.ACTIVATED,
        actor=actor,
        from_status=from_status,
        to_status=TenancyStatus.ACTIVE,
        description="Tenancy activated.",
    )
    from apps.finances.services import (
        RentScheduleGenerationError,
        generate_rent_schedule,
    )

    try:
        generate_rent_schedule(tenancy, created_by=actor)
    except RentScheduleGenerationError as exc:
        raise TenancyTransitionError(
            "Tenancy cannot be activated until its rent schedule can be generated.",
            errors=exc.errors,
        ) from exc
    return tenancy


@transaction.atomic
def terminate(
    tenancy: Tenancy,
    reason: str,
    termination_date: Optional[date] = None,
    actor=None,
) -> Tenancy:
    """ACTIVE -> TERMINATED, recording an effective date and reason."""
    _assert_transition(tenancy, TenancyStatus.TERMINATED)
    reason = (reason or "").strip()
    if not reason:
        raise TenancyTransitionError(
            "A termination reason is required.",
            errors={"reason": "This field is required."},
        )
    effective_date = _coerce_date(termination_date) or timezone.now().date()
    if tenancy.start_date and effective_date < tenancy.start_date:
        raise TenancyTransitionError(
            "Termination date cannot be before the tenancy start date.",
            errors={"termination_date": "Termination date cannot be before the start date."},
        )
    from_status = tenancy.status
    tenancy.status = TenancyStatus.TERMINATED
    tenancy.termination_date = effective_date
    tenancy.termination_reason = reason
    tenancy = _save_status(tenancy, ["status", "termination_date", "termination_reason"])
    record_event(
        tenancy,
        TenancyEventType.TERMINATED,
        actor=actor,
        from_status=from_status,
        to_status=TenancyStatus.TERMINATED,
        description=f"Tenancy terminated effective {effective_date.isoformat()}: {reason}",
    )
    return tenancy


@transaction.atomic
def cancel(
    tenancy: Tenancy,
    reason: str,
    termination_date: Optional[date] = None,
    actor=None,
) -> Tenancy:
    """DRAFT/PENDING_APPROVAL/PENDING_ACTIVATION -> CANCELLED, with a reason."""
    _assert_transition(tenancy, TenancyStatus.CANCELLED)
    reason = (reason or "").strip()
    if not reason:
        raise TenancyTransitionError(
            "A cancellation reason is required.",
            errors={"reason": "This field is required."},
        )
    effective_date = _coerce_date(termination_date) or timezone.now().date()
    if tenancy.start_date and effective_date < tenancy.start_date:
        raise TenancyTransitionError(
            "Cancellation date cannot be before the tenancy start date.",
            errors={"termination_date": "Cancellation date cannot be before the start date."},
        )
    from_status = tenancy.status
    tenancy.status = TenancyStatus.CANCELLED
    tenancy.termination_date = effective_date
    tenancy.termination_reason = reason
    tenancy = _save_status(tenancy, ["status", "termination_date", "termination_reason"])
    record_event(
        tenancy,
        TenancyEventType.CANCELLED,
        actor=actor,
        from_status=from_status,
        to_status=TenancyStatus.CANCELLED,
        description=f"Tenancy cancelled effective {effective_date.isoformat()}: {reason}",
    )
    return tenancy


@transaction.atomic
def mark_expired(tenancy: Tenancy, actor=None) -> Tenancy:
    """ACTIVE -> EXPIRED, only when the end date has passed."""
    _assert_transition(tenancy, TenancyStatus.EXPIRED)
    if not tenancy.end_date:
        raise TenancyTransitionError(
            "An open-ended tenancy (no end date) cannot be marked as expired.",
            errors={"end_date": "End date must be set to expire a tenancy."},
        )
    today = timezone.now().date()
    if tenancy.end_date > today:
        raise TenancyTransitionError(
            "Tenancy cannot be marked as expired before its end date.",
            errors={"end_date": f"End date ({tenancy.end_date}) has not yet been reached."},
        )
    from_status = tenancy.status
    tenancy.status = TenancyStatus.EXPIRED
    tenancy.termination_date = tenancy.end_date
    tenancy = _save_status(tenancy, ["status", "termination_date"])
    record_event(
        tenancy,
        TenancyEventType.EXPIRED,
        actor=actor,
        from_status=from_status,
        to_status=TenancyStatus.EXPIRED,
        description=f"Tenancy expired at end date {tenancy.end_date.isoformat()}.",
    )
    tenant_user = tenancy.tenant.user
    if tenant_user and tenant_user.is_active:
        create_notification(
            organization=tenancy.organization,
            user=tenant_user,
            category=NotificationCategory.TENANCY_EXPIRING,
            title="Tenancy expired",
            message=(
                f"Tenancy {tenancy.agreement_reference} expired on "
                f"{tenancy.end_date.isoformat()}."
            ),
            action_url="/tenancy",
            dedupe_key=f"tenancy-expired:{tenancy.id}",
        )
    return tenancy


def get_allowed_transitions(tenancy: Tenancy) -> list[dict]:
    """Return the transitions available from the tenancy's current status.

    Used to expose actionable next steps to the frontend without leaking the
    internal state-machine representation.
    """
    actions_map = {
        TenancyStatus.DRAFT: [("submit", "submit_for_approval")],
        TenancyStatus.PENDING_APPROVAL: [("approve", "approve")],
        TenancyStatus.PENDING_ACTIVATION: [("activate", "activate")],
        TenancyStatus.ACTIVE: [("terminate", "terminate"), ("mark-expired", "mark_expired")],
    }
    available = ALLOWED_TRANSITIONS.get(tenancy.status, set())
    result = []
    for action, target in actions_map.get(tenancy.status, []):
        # Determine the target status each action leads to.
        target_status = {
            "submit_for_approval": TenancyStatus.PENDING_APPROVAL,
            "approve": TenancyStatus.PENDING_ACTIVATION,
            "activate": TenancyStatus.ACTIVE,
            "terminate": TenancyStatus.TERMINATED,
            "mark_expired": TenancyStatus.EXPIRED,
        }[target]
        if target_status in available:
            result.append({"action": action, "target_status": target_status})
    if TenancyStatus.CANCELLED in available:
        result.append({"action": "cancel", "target_status": TenancyStatus.CANCELLED})
    return result
