from datetime import date
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.properties.models import Property, PropertyUnit
from apps.tenants.models import Tenant
from apps.communications.models import Notification, NotificationCategory
from .models import (
    PaymentFrequency,
    Tenancy,
    TenancyDocument,
    TenancyDocumentType,
    TenancyEvent,
    TenancyEventType,
    TenancyStatus,
    TenancyType,
)
from . import services


User = get_user_model()


class TenancyFoundationTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Tenancy Organization")
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="TEN-001",
            property_name="Tenancy Test Property",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="TENANT-001",
            first_name="Ama",
            last_name="Mensah",
        )

    def create_tenancy(self, **overrides):
        values = {
            "organization": self.organization,
            "property": self.property,
            "tenant": self.tenant,
            "agreement_reference": "LEASE-001",
            "start_date": date(2026, 1, 1),
            "end_date": date(2026, 12, 31),
            "rent_amount": Decimal("2500.00"),
            "currency": "ghs",
            "payment_frequency": PaymentFrequency.MONTHLY,
            "payment_due_day": 5,
            "security_deposit": Decimal("5000.00"),
            "tenancy_type": TenancyType.RESIDENTIAL,
            "status": TenancyStatus.DRAFT,
        }
        values.update(overrides)
        return Tenancy.objects.create(**values)

    def test_creates_valid_tenancy_and_normalizes_reference_and_currency(self):
        tenancy = self.create_tenancy()

        self.assertEqual(tenancy.agreement_reference, "LEASE-001")
        self.assertEqual(tenancy.currency, "GHS")
        self.assertEqual(tenancy.tenant, self.tenant)

    def test_rejects_mismatched_unit_tenant_property_dates_and_reference(self):
        other_organization = Organization.objects.create(name="Other Tenancy Org")
        other_property = Property.objects.create(
            organization=other_organization,
            property_reference="OTHER-001",
            property_name="Other Property",
        )
        other_unit = PropertyUnit.objects.create(
            property=other_property,
            unit_reference="UNIT-001",
            unit_name="Other Unit",
        )
        other_tenant = Tenant.objects.create(
            organization=other_organization,
            tenant_reference="OTHER-TENANT",
            first_name="Kofi",
            last_name="Mensah",
        )

        with self.assertRaises(ValidationError):
            self.create_tenancy(
                property_unit=other_unit,
            )
        with self.assertRaises(ValidationError):
            self.create_tenancy(tenant=other_tenant)
        with self.assertRaises(ValidationError):
            self.create_tenancy(
                start_date=date(2026, 12, 1),
                end_date=date(2026, 11, 30),
            )
        self.create_tenancy()
        with self.assertRaises(ValidationError):
            self.create_tenancy(agreement_reference="lease-001")

    def test_optional_unit_and_private_agreement_document_field_are_supported(self):
        unit = PropertyUnit.objects.create(
            property=self.property,
            unit_reference="UNIT-001",
            unit_name="Apartment 1",
        )
        tenancy = self.create_tenancy(
            property_unit=unit,
            end_date=None,
            payment_frequency=PaymentFrequency.QUARTERLY,
        )

        self.assertEqual(tenancy.property_unit, unit)
        self.assertIsNone(tenancy.agreement_document.name if tenancy.agreement_document else None)


class TenancyOverlapTests(TestCase):
    """P1-LEASE-03 — no two active tenancies on the same space/period."""

    def setUp(self):
        self.organization = Organization.objects.create(name="Overlap Org")
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="OVL-001",
            property_name="Overlap Property",
        )
        self.unit_a = PropertyUnit.objects.create(
            property=self.property,
            unit_reference="UNIT-A",
            unit_name="Unit A",
        )
        self.unit_b = PropertyUnit.objects.create(
            property=self.property,
            unit_reference="UNIT-B",
            unit_name="Unit B",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="OVL-TENANT",
            first_name="Kwame",
            last_name="Boateng",
        )
        self.second_tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="OVL-TENANT-2",
            first_name="Abena",
            last_name="Owusu",
        )

    def make_tenancy(
        self,
        *,
        ref,
        status=TenancyStatus.ACTIVE,
        unit=None,
        start=date(2026, 1, 1),
        end=date(2026, 12, 31),
        tenant=None,
        allow_shared=False,
        property=None,
    ):
        return Tenancy.objects.create(
            organization=self.organization,
            property=property or self.property,
            property_unit=unit,
            tenant=tenant or self.tenant,
            agreement_reference=ref,
            tenancy_type=TenancyType.RESIDENTIAL,
            start_date=start,
            end_date=end,
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            security_deposit=Decimal("5000.00"),
            status=status,
            allow_shared_occupancy=allow_shared,
        )

    # -- core rule ----------------------------------------------------------
    def test_two_overlapping_active_tenancies_on_same_unit_are_blocked(self):
        self.make_tenancy(ref="A", unit=self.unit_a)
        with self.assertRaises(ValidationError):
            self.make_tenancy(
                ref="B",
                unit=self.unit_a,
                start=date(2026, 6, 1),
                end=date(2026, 11, 30),
                tenant=self.second_tenant,
            )

    def test_back_to_back_active_tenancies_on_same_unit_are_allowed(self):
        self.make_tenancy(ref="A", unit=self.unit_a, end=date(2026, 6, 30))
        # Non-overlapping (starts the day after A ends) is fine.
        b = self.make_tenancy(
            ref="B",
            unit=self.unit_a,
            start=date(2026, 7, 1),
            end=date(2026, 12, 31),
            tenant=self.second_tenant,
        )
        self.assertEqual(b.status, TenancyStatus.ACTIVE)

    def test_same_day_boundary_is_treated_as_overlap(self):
        self.make_tenancy(ref="A", unit=self.unit_a, end=date(2026, 6, 30))
        with self.assertRaises(ValidationError):
            self.make_tenancy(
                ref="B",
                unit=self.unit_a,
                start=date(2026, 6, 30),
                end=date(2026, 12, 31),
                tenant=self.second_tenant,
            )

    def test_open_ended_active_tenancy_blocks_any_later_active_tenancy(self):
        self.make_tenancy(ref="A", unit=self.unit_a, end=None)
        with self.assertRaises(ValidationError):
            self.make_tenancy(
                ref="B",
                unit=self.unit_a,
                start=date(2027, 1, 1),
                end=date(2027, 12, 31),
                tenant=self.second_tenant,
            )

    # -- different spaces never conflict ------------------------------------
    def test_active_tenancies_on_different_units_are_allowed(self):
        self.make_tenancy(ref="A", unit=self.unit_a)
        b = self.make_tenancy(
            ref="B",
            unit=self.unit_b,
            tenant=self.second_tenant,
        )
        self.assertEqual(b.status, TenancyStatus.ACTIVE)

    def test_active_tenancies_on_different_properties_are_allowed(self):
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="OVL-002",
            property_name="Other Property",
        )
        self.make_tenancy(ref="A", unit=self.unit_a)
        b = self.make_tenancy(
            ref="B",
            property=other_property,
            tenant=self.second_tenant,
        )
        self.assertEqual(b.status, TenancyStatus.ACTIVE)

    # -- whole-property vs unit --------------------------------------------
    def test_whole_property_tenancy_blocks_unit_tenancy(self):
        self.make_tenancy(ref="A", unit=None)  # whole-property
        with self.assertRaises(ValidationError):
            self.make_tenancy(
                ref="B",
                unit=self.unit_a,
                start=date(2026, 6, 1),
                end=date(2026, 11, 30),
                tenant=self.second_tenant,
            )

    def test_unit_tenancy_blocks_whole_property_tenancy(self):
        self.make_tenancy(ref="A", unit=self.unit_a)
        with self.assertRaises(ValidationError):
            self.make_tenancy(
                ref="B",
                unit=None,
                start=date(2026, 6, 1),
                end=date(2026, 11, 30),
                tenant=self.second_tenant,
            )

    # -- shared occupancy ---------------------------------------------------
    def test_shared_occupancy_allowed_when_both_tenancies_opt_in(self):
        self.make_tenancy(ref="A", unit=self.unit_a, allow_shared=True)
        b = self.make_tenancy(
            ref="B",
            unit=self.unit_a,
            start=date(2026, 6, 1),
            end=date(2026, 11, 30),
            tenant=self.second_tenant,
            allow_shared=True,
        )
        self.assertEqual(b.status, TenancyStatus.ACTIVE)

    def test_shared_occupancy_blocked_when_only_one_tenancy_opts_in(self):
        self.make_tenancy(ref="A", unit=self.unit_a, allow_shared=True)
        with self.assertRaises(ValidationError):
            self.make_tenancy(
                ref="B",
                unit=self.unit_a,
                start=date(2026, 6, 1),
                end=date(2026, 11, 30),
                tenant=self.second_tenant,
                allow_shared=False,
            )

    # -- isolation -----------------------------------------------------------
    def test_cross_organization_tenancies_do_not_conflict(self):
        other_org = Organization.objects.create(name="Other Overlap Org")
        other_property = Property.objects.create(
            organization=other_org,
            property_reference="OVL-001",
            property_name="Other Property",
        )
        other_unit = PropertyUnit.objects.create(
            property=other_property,
            unit_reference="UNIT-A",
            unit_name="Unit A",
        )
        self.make_tenancy(ref="A", unit=self.unit_a)
        # Same reference/unit in a different organization must not be blocked.
        b = Tenancy.objects.create(
            organization=other_org,
            property=other_property,
            property_unit=other_unit,
            tenant=Tenant.objects.create(
                organization=other_org,
                tenant_reference="OVL-TENANT",
                first_name="Kofi",
                last_name="Asante",
            ),
            agreement_reference="A",
            tenancy_type=TenancyType.RESIDENTIAL,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            security_deposit=Decimal("5000.00"),
            status=TenancyStatus.ACTIVE,
        )
        self.assertEqual(b.status, TenancyStatus.ACTIVE)

    # -- lifecycle integration ----------------------------------------------
    def test_draft_and_pending_tenancies_may_overlap_an_active_tenancy(self):
        self.make_tenancy(ref="A", unit=self.unit_a)
        # A draft application for the same space/period is allowed.
        b = self.make_tenancy(
            ref="B",
            unit=self.unit_a,
            start=date(2026, 6, 1),
            end=date(2026, 11, 30),
            tenant=self.second_tenant,
            status=TenancyStatus.DRAFT,
        )
        # Advancing through the application pipeline does not occupy the space.
        services.submit_for_approval(b)
        services.approve(b)
        self.assertEqual(b.status, TenancyStatus.PENDING_ACTIVATION)

    def test_activate_blocks_when_overlapping_an_active_tenancy(self):
        self.make_tenancy(ref="A", unit=self.unit_a)
        b = self.make_tenancy(
            ref="B",
            unit=self.unit_a,
            start=date(2026, 6, 1),
            end=date(2026, 11, 30),
            tenant=self.second_tenant,
            status=TenancyStatus.PENDING_ACTIVATION,
        )
        with self.assertRaises(services.TenancyTransitionError):
            services.activate(b)
        # The failed transition must not change the persisted status.
        b.refresh_from_db()
        self.assertEqual(b.status, TenancyStatus.PENDING_ACTIVATION)

    # -- terminal states release the space ---------------------------------
    def test_terminated_tenancy_does_not_block(self):
        a = self.make_tenancy(ref="A", unit=self.unit_a)
        services.terminate(a, reason="Tenant vacated early", termination_date=date(2026, 3, 31))
        self.assertEqual(a.status, TenancyStatus.TERMINATED)
        # After termination the unit is free again.
        b = self.make_tenancy(
            ref="B",
            unit=self.unit_a,
            start=date(2026, 4, 1),
            end=date(2026, 12, 31),
            tenant=self.second_tenant,
        )
        self.assertEqual(b.status, TenancyStatus.ACTIVE)

    def test_expired_tenancy_does_not_block(self):
        self.make_tenancy(
            ref="A",
            unit=self.unit_a,
            start=date(2025, 1, 1),
            end=date(2025, 12, 31),
            status=TenancyStatus.EXPIRED,
        )
        b = self.make_tenancy(
            ref="B",
            unit=self.unit_a,
            start=date(2026, 1, 1),
            end=date(2026, 12, 31),
            tenant=self.second_tenant,
        )
        self.assertEqual(b.status, TenancyStatus.ACTIVE)

    # -- editing an active tenancy -----------------------------------------
    def test_editing_an_active_tenancy_does_not_conflict_with_itself(self):
        a = self.make_tenancy(ref="A", unit=self.unit_a)
        a.notes = "Updated terms note."
        a.save()  # re-runs clean(); must exclude itself from the overlap query
        a.refresh_from_db()
        self.assertEqual(a.notes, "Updated terms note.")


class TenancyOverlapAPITests(TestCase):
    """End-to-end overlap enforcement through /api/v1/tenancies/."""

    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="Overlap API Org")
        self.user = User.objects.create_user(email="overlap-admin@example.com")
        self.token, _ = Token.objects.get_or_create(user=self.user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="API-001",
            property_name="Overlap API Property",
        )
        self.unit = PropertyUnit.objects.create(
            property=self.property,
            unit_reference="API-UNIT-A",
            unit_name="API Unit A",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="API-TENANT",
            first_name="Yaw",
            last_name="Asare",
        )
        self.second_tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="API-TENANT-2",
            first_name="Akos",
            last_name="Darko",
        )

    def tenancy_payload(self, **overrides):
        payload = {
            "property": str(self.property.id),
            "property_unit": str(self.unit.id),
            "tenant": str(self.tenant.id),
            "agreement_reference": "API-LEASE-001",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "rent_amount": "2500.00",
            "status": "ACTIVE",
        }
        payload.update(overrides)
        return payload

    def test_first_active_tenancy_is_created(self):
        response = self.client.post(
            "/api/v1/tenancies/", self.tenancy_payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_overlapping_active_tenancy_is_rejected_with_overlap_error(self):
        self.client.post("/api/v1/tenancies/", self.tenancy_payload(), format="json")
        response = self.client.post(
            "/api/v1/tenancies/",
            self.tenancy_payload(
                agreement_reference="API-LEASE-002",
                tenant=str(self.second_tenant.id),
                start_date="2026-06-01",
                end_date="2026-11-30",
            ),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", response.data["errors"])
        self.assertIn("overlaps", response.data["errors"]["non_field_errors"][0])

    def test_non_overlapping_active_tenancy_is_accepted(self):
        self.client.post(
            "/api/v1/tenancies/",
            self.tenancy_payload(end_date="2026-06-30"),
            format="json",
        )
        response = self.client.post(
            "/api/v1/tenancies/",
            self.tenancy_payload(
                agreement_reference="API-LEASE-002",
                tenant=str(self.second_tenant.id),
                start_date="2026-07-01",
                end_date="2026-12-31",
            ),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_shared_occupancy_payload_allows_overlap(self):
        self.client.post(
            "/api/v1/tenancies/",
            self.tenancy_payload(allow_shared_occupancy=True),
            format="json",
        )
        response = self.client.post(
            "/api/v1/tenancies/",
            self.tenancy_payload(
                agreement_reference="API-LEASE-002",
                tenant=str(self.second_tenant.id),
                start_date="2026-06-01",
                end_date="2026-11-30",
                allow_shared_occupancy=True,
            ),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)


class TenancyEventHistoryTests(TestCase):
    """P1-LEASE-04 — every transition and term change is audited."""

    def setUp(self):
        self.organization = Organization.objects.create(name="Event Org")
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="EVT-001",
            property_name="Event Property",
        )
        self.unit = PropertyUnit.objects.create(
            property=self.property,
            unit_reference="EVT-UNIT-A",
            unit_name="Event Unit A",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="EVT-TENANT",
            first_name="Kwabena",
            last_name="Adjei",
        )

    def make_tenancy(self, **overrides):
        values = {
            "organization": self.organization,
            "property": self.property,
            "tenant": self.tenant,
            "agreement_reference": "EVT-LEASE-001",
            "tenancy_type": TenancyType.RESIDENTIAL,
            "start_date": date(2026, 1, 1),
            "end_date": date(2026, 12, 31),
            "rent_amount": Decimal("2500.00"),
            "currency": "GHS",
            "payment_frequency": PaymentFrequency.MONTHLY,
            "payment_due_day": 5,
            "security_deposit": Decimal("5000.00"),
            "status": TenancyStatus.DRAFT,
        }
        values.update(overrides)
        return Tenancy.objects.create(**values)

    def test_lifecycle_transitions_record_status_change_events(self):
        tenancy = self.make_tenancy()
        services.submit_for_approval(tenancy)
        services.approve(tenancy)
        services.activate(tenancy)

        types = list(tenancy.events.values_list("event_type", flat=True))
        self.assertIn(TenancyEventType.SUBMITTED_FOR_APPROVAL, types)
        self.assertIn(TenancyEventType.APPROVED, types)
        self.assertIn(TenancyEventType.ACTIVATED, types)

        activated = tenancy.events.get(event_type=TenancyEventType.ACTIVATED)
        self.assertEqual(activated.from_status, TenancyStatus.PENDING_ACTIVATION)
        self.assertEqual(activated.to_status, TenancyStatus.ACTIVE)
        self.assertEqual(tenancy.events.count(), 3)

    def test_terminate_records_reason_and_effective_date_in_description(self):
        tenancy = self.make_tenancy(status=TenancyStatus.ACTIVE)
        services.terminate(
            tenancy,
            reason="Tenant vacated early",
            termination_date=date(2026, 6, 30),
        )
        event = tenancy.events.get(event_type=TenancyEventType.TERMINATED)
        self.assertEqual(event.from_status, TenancyStatus.ACTIVE)
        self.assertEqual(event.to_status, TenancyStatus.TERMINATED)
        self.assertIn("Tenant vacated early", event.description)
        self.assertIn("2026-06-30", event.description)

    def test_cancel_and_expire_record_events(self):
        tenancy = self.make_tenancy(status=TenancyStatus.DRAFT)
        services.cancel(tenancy, reason="No longer required")
        self.assertTrue(
            tenancy.events.filter(event_type=TenancyEventType.CANCELLED).exists()
        )

        expired = self.make_tenancy(
            agreement_reference="EVT-LEASE-002",
            status=TenancyStatus.ACTIVE,
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
        )
        resident_user = User.objects.create_user(email="expired-resident@example.com")
        self.tenant.user = resident_user
        self.tenant.save(update_fields=["user"])
        services.mark_expired(expired)
        self.assertTrue(
            expired.events.filter(event_type=TenancyEventType.EXPIRED).exists()
        )
        notification = Notification.objects.get(
            user=resident_user,
            category=NotificationCategory.TENANCY_EXPIRING,
        )
        self.assertEqual(notification.dedupe_key, f"tenancy-expired:{expired.id}")

    def test_record_terms_change_captures_before_and_after(self):
        tenancy = self.make_tenancy(
            status=TenancyStatus.DRAFT, rent_amount=Decimal("2500.00")
        )
        before = services.snapshot_tenancy_terms(tenancy)
        tenancy.rent_amount = Decimal("3000.00")
        tenancy.end_date = date(2027, 12, 31)
        tenancy.save()

        changes = services.record_terms_change(tenancy, before)
        self.assertEqual(
            changes["rent_amount"], {"from": "2500.00", "to": "3000.00"}
        )
        self.assertEqual(
            changes["end_date"], {"from": "2026-12-31", "to": "2027-12-31"}
        )
        event = tenancy.events.get(event_type=TenancyEventType.TERMS_UPDATED)
        self.assertEqual(event.changes["rent_amount"]["from"], "2500.00")
        self.assertEqual(event.changes["end_date"]["to"], "2027-12-31")

    def test_terms_change_ignores_notes_only_modification(self):
        tenancy = self.make_tenancy(status=TenancyStatus.DRAFT, notes="old notes")
        before = services.snapshot_tenancy_terms(tenancy)
        tenancy.notes = "completely new notes"
        tenancy.save(update_fields=["notes"])

        changes = services.record_terms_change(tenancy, before)
        self.assertEqual(changes, {})
        self.assertFalse(
            tenancy.events.filter(event_type=TenancyEventType.TERMS_UPDATED).exists()
        )

    def test_events_carry_the_tenancy_organization(self):
        tenancy = self.make_tenancy()
        services.submit_for_approval(tenancy)
        self.assertEqual(tenancy.events.first().organization, self.organization)

    def test_transition_records_actor_when_provided(self):
        actor = User.objects.create_user(email="actor@example.com")
        tenancy = self.make_tenancy()
        services.submit_for_approval(tenancy, actor=actor)
        event = tenancy.events.get(event_type=TenancyEventType.SUBMITTED_FOR_APPROVAL)
        self.assertEqual(event.actor, actor)


class TenancyEventAPITests(TestCase):
    """End-to-end event history through /api/v1/tenancies/."""

    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="Event API Org")
        self.other_organization = Organization.objects.create(name="Other Org")
        self.user = User.objects.create_user(email="event-admin@example.com")
        self.token, _ = Token.objects.get_or_create(user=self.user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="EVAPI-001",
            property_name="Event API Property",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="EVAPI-TENANT",
            first_name="Esi",
            last_name="Mensah",
        )

    def tenancy_payload(self, **overrides):
        payload = {
            "property": str(self.property.id),
            "tenant": str(self.tenant.id),
            "agreement_reference": "EVAPI-LEASE-001",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "rent_amount": "2500.00",
            "status": "DRAFT",
        }
        payload.update(overrides)
        return payload

    def create_tenancy(self, **overrides):
        response = self.client.post(
            "/api/v1/tenancies/", self.tenancy_payload(**overrides), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data["data"]["id"]

    def events(self, tenancy_id):
        response = self.client.get(f"/api/v1/tenancies/{tenancy_id}/events/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["data"]["results"]

    def test_create_records_created_event(self):
        tenancy_id = self.create_tenancy()
        types = [e["event_type"] for e in self.events(tenancy_id)]
        self.assertIn("CREATED", types)

    def test_term_update_records_terms_updated_with_changes(self):
        tenancy_id = self.create_tenancy()
        response = self.client.patch(
            f"/api/v1/tenancies/{tenancy_id}/",
            {"rent_amount": "3000.00", "end_date": "2027-12-31"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        events = self.events(tenancy_id)
        terms_event = next(
            (e for e in events if e["event_type"] == "TERMS_UPDATED"), None
        )
        self.assertIsNotNone(terms_event)
        self.assertEqual(terms_event["changes"]["rent_amount"]["from"], "2500.00")
        self.assertEqual(terms_event["changes"]["rent_amount"]["to"], "3000.00")
        self.assertEqual(terms_event["changes"]["end_date"]["to"], "2027-12-31")

    def test_notes_only_update_records_no_event(self):
        tenancy_id = self.create_tenancy()
        self.client.patch(
            f"/api/v1/tenancies/{tenancy_id}/",
            {"notes": "internal note"},
            format="json",
        )
        types = [e["event_type"] for e in self.events(tenancy_id)]
        self.assertNotIn("TERMS_UPDATED", types)

    def test_lifecycle_transitions_are_visible_in_events_with_actor(self):
        tenancy_id = self.create_tenancy()
        self.client.post(f"/api/v1/tenancies/{tenancy_id}/submit/")
        self.client.post(f"/api/v1/tenancies/{tenancy_id}/approve/")
        self.client.post(f"/api/v1/tenancies/{tenancy_id}/activate/")

        events = self.events(tenancy_id)
        types = [e["event_type"] for e in events]
        self.assertIn("SUBMITTED_FOR_APPROVAL", types)
        self.assertIn("APPROVED", types)
        self.assertIn("ACTIVATED", types)
        activated = next(e for e in events if e["event_type"] == "ACTIVATED")
        self.assertEqual(activated["actor_email"], "event-admin@example.com")

    def test_events_endpoint_is_organization_scoped(self):
        other_property = Property.objects.create(
            organization=self.other_organization,
            property_reference="EVAPI-001",
            property_name="Other Org Property",
        )
        other_tenant = Tenant.objects.create(
            organization=self.other_organization,
            tenant_reference="EVAPI-TENANT",
            first_name="Kojo",
            last_name="Sarpong",
        )
        other_user = User.objects.create_user(email="other-admin@example.com")
        Token.objects.get_or_create(user=other_user)
        OrganizationMembership.objects.create(
            organization=self.other_organization,
            user=other_user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        other_client = APIClient()
        other_client.credentials(
            HTTP_AUTHORIZATION=f"Token {Token.objects.get(user=other_user).key}",
            HTTP_X_ORGANIZATION_ID=str(self.other_organization.id),
        )
        other_create = other_client.post(
            "/api/v1/tenancies/",
            {
                "property": str(other_property.id),
                "tenant": str(other_tenant.id),
                "agreement_reference": "EVAPI-LEASE-001",
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
                "rent_amount": "2500.00",
                "status": "DRAFT",
            },
            format="json",
        )
        other_id = other_create.data["data"]["id"]

        # The first org's user must not see the other org's tenancy events.
        response = self.client.get(f"/api/v1/tenancies/{other_id}/events/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


# ---------------------------------------------------------------------------
# P1-LEASE-05 — Tenancy Document Uploads
# ---------------------------------------------------------------------------

def _make_private_storage_override():
    """Return a context-manager that redirects private storage to a temp dir."""
    tmp = TemporaryDirectory()
    override = override_settings(
        STORAGES={
            **settings.STORAGES,
            "private": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": tmp.name},
            },
        }
    )
    return tmp, override


def _make_pdf(name="agreement.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4\n% test\n", content_type="application/pdf")


def _make_png(name="scan.png"):
    buf = BytesIO()
    Image.new("RGB", (4, 4), color="green").save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


class TenancyDocumentModelTests(TestCase):
    """Model-level validation and storage path for TenancyDocument."""

    def setUp(self):
        self.tmp, self.storage_override = _make_private_storage_override()
        self.storage_override.enable()
        self.addCleanup(self.storage_override.disable)
        self.addCleanup(self.tmp.cleanup)

        self.organization = Organization.objects.create(name="Doc Model Org")
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="DOC-001",
            property_name="Doc Model Property",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="DOC-TENANT",
            first_name="Yaa",
            last_name="Asante",
        )
        self.tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=self.property,
            tenant=self.tenant,
            agreement_reference="DOC-LEASE-001",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            status=TenancyStatus.DRAFT,
        )

    def test_document_stored_under_org_and_tenancy_path(self):
        doc = TenancyDocument.objects.create(
            organization=self.organization,
            tenancy=self.tenancy,
            document_type=TenancyDocumentType.SIGNED_AGREEMENT,
            file=_make_pdf(),
            original_filename="agreement.pdf",
        )
        self.assertTrue(
            doc.file.name.startswith(
                f"{self.organization.id}/tenancies/{self.tenancy.id}/"
            )
        )
        self.assertTrue(doc.file.storage.exists(doc.file.name))

    def test_private_storage_has_no_public_url(self):
        doc = TenancyDocument.objects.create(
            organization=self.organization,
            tenancy=self.tenancy,
            document_type=TenancyDocumentType.OTHER,
            file=_make_pdf(),
            original_filename="private.pdf",
        )
        with self.assertRaises(ValueError):
            _ = doc.file.url

    def test_organization_must_match_tenancy_organization(self):
        other_org = Organization.objects.create(name="Other Doc Org")
        with self.assertRaises(ValidationError):
            TenancyDocument.objects.create(
                organization=other_org,
                tenancy=self.tenancy,
                document_type=TenancyDocumentType.OTHER,
                file=_make_pdf(),
                original_filename="mismatch.pdf",
            )

    def test_blank_original_filename_is_rejected(self):
        with self.assertRaises(ValidationError):
            TenancyDocument.objects.create(
                organization=self.organization,
                tenancy=self.tenancy,
                document_type=TenancyDocumentType.OTHER,
                file=_make_pdf(),
                original_filename="   ",
            )

    def test_soft_delete_does_not_remove_file(self):
        doc = TenancyDocument.objects.create(
            organization=self.organization,
            tenancy=self.tenancy,
            document_type=TenancyDocumentType.OTHER,
            file=_make_pdf(),
            original_filename="keep.pdf",
        )
        file_name = doc.file.name
        doc.delete()
        self.assertFalse(TenancyDocument.objects.filter(pk=doc.pk).exists())
        self.assertTrue(TenancyDocument.all_objects.filter(pk=doc.pk, is_deleted=True).exists())
        self.assertTrue(doc.file.storage.exists(file_name))


class TenancyDocumentAPITests(TestCase):
    """End-to-end tests for /api/v1/tenancy-documents/."""

    def setUp(self):
        self.tmp, self.storage_override = _make_private_storage_override()
        self.storage_override.enable()
        self.addCleanup(self.storage_override.disable)
        self.addCleanup(self.tmp.cleanup)

        self.client = APIClient()
        self.organization = Organization.objects.create(name="Doc API Org")
        self.other_organization = Organization.objects.create(name="Other Doc API Org")

        self.user = User.objects.create_user(email="doc-manager@example.com")
        self.token, _ = Token.objects.get_or_create(user=self.user)
        self.membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="DOCAPI-001",
            property_name="Doc API Property",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="DOCAPI-TENANT",
            first_name="Nana",
            last_name="Boateng",
        )
        self.tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=self.property,
            tenant=self.tenant,
            agreement_reference="DOCAPI-LEASE-001",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            status=TenancyStatus.DRAFT,
        )

    def upload(self, file, document_type=TenancyDocumentType.SIGNED_AGREEMENT, tenancy=None):
        return self.client.post(
            "/api/v1/tenancy-documents/",
            {
                "tenancy": str((tenancy or self.tenancy).id),
                "document_type": document_type,
                "file": file,
                "description": "Test upload",
            },
            format="multipart",
        )

    # -- upload and download ------------------------------------------------

    def test_upload_pdf_and_download_via_private_endpoint(self):
        response = self.upload(_make_pdf())

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]
        doc = TenancyDocument.objects.get(pk=data["id"])
        self.assertEqual(data["original_filename"], "agreement.pdf")
        self.assertEqual(data["organization_id"], str(self.organization.id))
        self.assertNotIn("file", data)
        self.assertIn("/api/v1/tenancy-documents/", data["download_url"])
        self.assertEqual(data["uploaded_by_email"], "doc-manager@example.com")
        self.assertTrue(
            doc.file.name.startswith(
                f"{self.organization.id}/tenancies/{self.tenancy.id}/"
            )
        )

        download_response = self.client.get(
            f"/api/v1/tenancy-documents/{doc.id}/download/"
        )
        self.assertEqual(download_response.status_code, status.HTTP_200_OK)
        self.assertEqual(download_response["Content-Type"], "application/pdf")
        self.assertIn("attachment", download_response["Content-Disposition"])
        self.assertEqual(download_response["Cache-Control"], "private, no-store")
        self.assertEqual(download_response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(
            b"".join(download_response.streaming_content),
            b"%PDF-1.4\n% test\n",
        )

    def test_upload_scanned_image_as_id_document(self):
        response = self.upload(_make_png("id-scan.png"), TenancyDocumentType.ID_DOCUMENT)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]
        self.assertEqual(data["document_type"], TenancyDocumentType.ID_DOCUMENT)
        download_response = self.client.get(
            f"/api/v1/tenancy-documents/{data['id']}/download/"
        )
        self.assertEqual(download_response.status_code, status.HTTP_200_OK)
        self.assertEqual(download_response["Content-Type"], "image/png")

    def test_no_public_media_url_for_uploaded_document(self):
        self.upload(_make_pdf())
        doc = TenancyDocument.objects.first()
        public_response = self.client.get(f"/media/{doc.file.name}")
        self.assertEqual(public_response.status_code, status.HTTP_404_NOT_FOUND)

    # -- validation ---------------------------------------------------------

    def test_invalid_file_types_are_rejected(self):
        self.assertEqual(
            self.upload(
                SimpleUploadedFile("bad.png", b"not an image", content_type="image/png"),
                TenancyDocumentType.SIGNED_AGREEMENT,
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.upload(
                SimpleUploadedFile("bad.pdf", b"not a pdf", content_type="application/pdf"),
                TenancyDocumentType.SIGNED_AGREEMENT,
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.upload(
                SimpleUploadedFile("doc.xlsx", b"PK\x03\x04", content_type="application/vnd.ms-excel"),
                TenancyDocumentType.SIGNED_AGREEMENT,
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(TenancyDocument.objects.count(), 0)

    def test_oversized_file_is_rejected(self):
        big = SimpleUploadedFile(
            "large.pdf",
            b"%PDF-" + b"0" * (10 * 1024 * 1024),
            content_type="application/pdf",
        )
        self.assertEqual(
            self.upload(big).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_missing_file_on_create_is_rejected(self):
        response = self.client.post(
            "/api/v1/tenancy-documents/",
            {"tenancy": str(self.tenancy.id), "document_type": "SIGNED_AGREEMENT"},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", response.data["errors"])

    # -- replace and soft-delete --------------------------------------------

    def test_replace_file_cleans_old_storage(self):
        response = self.upload(_make_pdf("original.pdf"))
        doc = TenancyDocument.objects.get(pk=response.data["data"]["id"])
        old_name = doc.file.name

        replace_response = self.client.patch(
            f"/api/v1/tenancy-documents/{doc.id}/",
            {"file": _make_pdf("replacement.pdf")},
            format="multipart",
        )
        self.assertEqual(replace_response.status_code, status.HTTP_200_OK)
        doc.refresh_from_db()
        self.assertNotEqual(doc.file.name, old_name)
        self.assertFalse(doc.file.storage.exists(old_name))
        self.assertEqual(doc.original_filename, "replacement.pdf")

    def test_soft_delete_hides_record_and_blocks_download(self):
        response = self.upload(_make_pdf())
        doc_id = response.data["data"]["id"]

        delete_response = self.client.delete(f"/api/v1/tenancy-documents/{doc_id}/")
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)

        self.assertFalse(TenancyDocument.objects.filter(pk=doc_id).exists())
        self.assertTrue(
            TenancyDocument.all_objects.filter(pk=doc_id, is_deleted=True).exists()
        )
        self.assertEqual(
            self.client.get(f"/api/v1/tenancy-documents/{doc_id}/download/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # -- org isolation and permissions --------------------------------------

    def test_documents_are_isolated_by_organization(self):
        other_property = Property.objects.create(
            organization=self.other_organization,
            property_reference="DOCAPI-001",
            property_name="Other Org Property",
        )
        other_tenant = Tenant.objects.create(
            organization=self.other_organization,
            tenant_reference="DOCAPI-TENANT",
            first_name="Kweku",
            last_name="Ofori",
        )
        other_tenancy = Tenancy.objects.create(
            organization=self.other_organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="DOCAPI-LEASE-001",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            status=TenancyStatus.DRAFT,
        )
        other_doc = TenancyDocument.objects.create(
            organization=self.other_organization,
            tenancy=other_tenancy,
            document_type=TenancyDocumentType.OTHER,
            file=SimpleUploadedFile("other.pdf", b"%PDF-1.4\n"),
            original_filename="other.pdf",
        )

        list_response = self.client.get("/api/v1/tenancy-documents/")
        detail_response = self.client.get(f"/api/v1/tenancy-documents/{other_doc.id}/")
        download_response = self.client.get(
            f"/api/v1/tenancy-documents/{other_doc.id}/download/"
        )
        cross_upload = self.upload(_make_pdf(), tenancy=other_tenancy)

        self.assertEqual(list_response.data["data"]["count"], 0)
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(download_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(cross_upload.status_code, status.HTTP_400_BAD_REQUEST)

    def test_finance_officer_cannot_read_or_write_documents(self):
        self.membership.role = MembershipRole.FINANCE_OFFICER
        self.membership.save(update_fields=["role"])

        read_response = self.client.get("/api/v1/tenancy-documents/")
        write_response = self.upload(_make_pdf())

        self.assertEqual(read_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_estate_officer_cannot_read_or_write_documents(self):
        self.membership.role = MembershipRole.ESTATE_OFFICER
        self.membership.save(update_fields=["role"])

        read_response = self.client.get("/api/v1/tenancy-documents/")
        write_response = self.upload(_make_pdf())

        self.assertEqual(read_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_request_is_denied(self):
        self.client.credentials()
        self.assertEqual(
            self.client.get("/api/v1/tenancy-documents/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # -- filtering and listing ----------------------------------------------

    def test_list_filters_by_document_type(self):
        self.upload(_make_pdf("a.pdf"), TenancyDocumentType.SIGNED_AGREEMENT)
        self.upload(_make_pdf("b.pdf"), TenancyDocumentType.ID_DOCUMENT)

        response = self.client.get(
            f"/api/v1/tenancy-documents/?document_type={TenancyDocumentType.SIGNED_AGREEMENT}"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["count"], 1)
        self.assertEqual(
            response.data["data"]["results"][0]["document_type"],
            TenancyDocumentType.SIGNED_AGREEMENT,
        )

    def test_list_filters_by_tenancy(self):
        second_tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="DOCAPI-TENANT-2",
            first_name="Efua",
            last_name="Asare",
        )
        second_tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=self.property,
            tenant=second_tenant,
            agreement_reference="DOCAPI-LEASE-002",
            start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31),
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            status=TenancyStatus.DRAFT,
        )
        self.upload(_make_pdf("first.pdf"))
        self.upload(_make_pdf("second.pdf"), tenancy=second_tenancy)

        response = self.client.get(
            f"/api/v1/tenancy-documents/?tenancy={self.tenancy.id}"
        )
        self.assertEqual(response.data["data"]["count"], 1)
        self.assertEqual(
            response.data["data"]["results"][0]["tenancy_reference"],
            "DOCAPI-LEASE-001",
        )
