import uuid
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Sum
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .balances import get_tenancy_balance_rows
from .models import (
    Payment,
    PaymentAllocation,
    PaymentReceipt,
    PaymentStatus,
)


class PaymentReceiptError(Exception):
    def __init__(self, message, errors=None):
        super().__init__(message)
        self.message = message
        self.errors = errors or {}


@transaction.atomic
def issue_payment_receipt(*, organization_id, payment_id, issued_by):
    """Create one immutable receipt snapshot for a completed payment."""
    try:
        payment = (
            Payment.objects.select_for_update()
            .select_related("organization", "tenant", "tenancy__property")
            .get(
                pk=payment_id,
                organization_id=organization_id,
                organization__is_active=True,
                organization__is_deleted=False,
                tenant__is_deleted=False,
                tenancy__is_deleted=False,
                tenancy__property__is_deleted=False,
            )
        )
    except Payment.DoesNotExist as exc:
        raise PaymentReceiptError(
            "Payment was not found in the active organization.",
            errors={"payment": "Select a payment from the active organization."},
        ) from exc

    if payment.payment_status != PaymentStatus.COMPLETED:
        raise PaymentReceiptError(
            "A receipt can only be issued for a completed payment.",
            errors={"payment": "Only completed payments can receive a receipt."},
        )

    existing = PaymentReceipt.objects.filter(payment=payment).first()
    if existing:
        return existing, False

    allocations = list(
        PaymentAllocation.objects.filter(
            organization_id=organization_id,
            payment=payment,
            payment__payment_status=PaymentStatus.COMPLETED,
            charge__is_deleted=False,
        )
        .select_related("charge")
        .order_by("created_at", "id")
    )
    allocated_total = sum(
        (allocation.allocated_amount for allocation in allocations),
        Decimal("0.00"),
    )
    charge_ids = [allocation.charge_id for allocation in allocations]
    charged_totals = dict(
        PaymentAllocation.objects.filter(
            organization_id=organization_id,
            charge_id__in=charge_ids,
            payment__payment_status=PaymentStatus.COMPLETED,
            charge__is_deleted=False,
        )
        .values_list("charge_id")
        .annotate(total=Sum("allocated_amount"))
        .values_list("charge_id", "total")
    )
    tenancy_rows = get_tenancy_balance_rows(
        organization_id,
        tenancy_id=payment.tenancy_id,
    )
    receipt_data = {
        "organization": {
            "name": payment.organization.name,
        },
        "tenant": {
            "name": f"{payment.tenant.first_name} {payment.tenant.last_name}".strip(),
            "reference": payment.tenant.tenant_reference,
            "email": payment.tenant.email,
        },
        "property": {
            "name": payment.tenancy.property.property_name,
            "reference": payment.tenancy.property.property_reference,
        },
        "payment": {
            "reference": payment.payment_reference,
            "date": payment.payment_date.isoformat(),
            "amount": str(payment.amount),
            "currency": payment.currency,
            "method": payment.get_payment_method_display(),
            "transaction_reference": payment.transaction_reference,
        },
        "allocations": [
            {
                "charge_type": allocation.charge.get_charge_type_display(),
                "description": allocation.charge.description,
                "due_date": allocation.charge.due_date.isoformat(),
                "amount": str(allocation.allocated_amount),
                "outstanding_balance": str(
                    allocation.charge.amount
                    - charged_totals.get(allocation.charge_id, Decimal("0.00"))
                ),
            }
            for allocation in allocations
        ],
        "allocated_amount": str(allocated_total),
        "unallocated_amount": str(payment.amount - allocated_total),
        "tenancy_outstanding_balance": (
            str(tenancy_rows[0]["outstanding_balance"]) if tenancy_rows else None
        ),
    }
    receipt = PaymentReceipt(
        organization_id=organization_id,
        payment=payment,
        receipt_number=f"RCT-{uuid.uuid4().hex[:20].upper()}",
        receipt_data=receipt_data,
        issued_by=issued_by,
    )
    try:
        receipt.save()
    except DjangoValidationError as exc:
        raise PaymentReceiptError(
            "Receipt could not be issued.",
            errors=exc.message_dict if hasattr(exc, "message_dict") else {
                "receipt": exc.messages
            },
        ) from exc
    return receipt, True


def _paragraph(value, style):
    return Paragraph(escape(str(value or "")), style)


def generate_receipt_pdf(receipt):
    """Render a receipt's persisted snapshot as a downloadable PDF."""
    data = receipt.receipt_data
    organization = data["organization"]
    tenant = data["tenant"]
    property_data = data["property"]
    payment = data["payment"]
    currency = payment["currency"]
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ReceiptTitle",
            parent=styles["Title"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#183B56"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="ReceiptLabel",
            parent=styles["BodyText"],
            textColor=colors.HexColor("#52606D"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="ReceiptAmount",
            parent=styles["BodyText"],
            alignment=TA_RIGHT,
        )
    )
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Receipt {receipt.receipt_number}",
    )
    content = [
        _paragraph("PAYMENT RECEIPT", styles["ReceiptTitle"]),
        Spacer(1, 4 * mm),
        _paragraph(f"<b>{organization['name']}</b>", styles["Heading2"]),
        _paragraph(f"Receipt number: {receipt.receipt_number}", styles["BodyText"]),
        _paragraph(
            f"Issued: {receipt.issued_at.strftime('%Y-%m-%d %H:%M %Z')}",
            styles["BodyText"],
        ),
        Spacer(1, 5 * mm),
    ]

    details = [
        ["Tenant", tenant["name"]],
        ["Tenant reference", tenant["reference"]],
        ["Property", property_data["name"]],
        ["Property reference", property_data["reference"]],
        ["Payment reference", payment["reference"]],
        ["Payment date", payment["date"]],
        ["Payment method", payment["method"]],
        ["Transaction reference", payment["transaction_reference"] or "—"],
    ]
    details_table = Table(
        [
            [_paragraph(label, styles["ReceiptLabel"]), _paragraph(value, styles["BodyText"])]
            for label, value in details
        ],
        colWidths=[48 * mm, 112 * mm],
    )
    details_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#D9E2EC")),
            ]
        )
    )
    content.extend(
        [
            details_table,
            Spacer(1, 7 * mm),
            _paragraph("Allocated charges", styles["Heading2"]),
        ]
    )

    charge_rows = [
        [
            _paragraph("Charge", styles["ReceiptLabel"]),
            _paragraph("Due date", styles["ReceiptLabel"]),
            _paragraph("Allocated", styles["ReceiptLabel"]),
            _paragraph("Balance after allocation", styles["ReceiptLabel"]),
        ]
    ]
    if data["allocations"]:
        for allocation in data["allocations"]:
            charge_name = allocation["charge_type"]
            if allocation["description"]:
                charge_name = f"{charge_name}: {allocation['description']}"
            charge_rows.append(
                [
                    _paragraph(charge_name, styles["BodyText"]),
                    _paragraph(allocation["due_date"], styles["BodyText"]),
                    _paragraph(
                        f"{currency} {Decimal(allocation['amount']):,.2f}",
                        styles["ReceiptAmount"],
                    ),
                    _paragraph(
                        f"{currency} {Decimal(allocation['outstanding_balance']):,.2f}",
                        styles["ReceiptAmount"],
                    ),
                ]
            )
    else:
        charge_rows.append(
            [
                _paragraph("No charges allocated at issue.", styles["BodyText"]),
                "",
                "",
                "",
            ]
        )
    charge_table = Table(
        charge_rows,
        colWidths=[65 * mm, 25 * mm, 35 * mm, 35 * mm],
        repeatRows=1,
    )
    charge_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF2F8")),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D9E2EC")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    content.extend(
        [
            charge_table,
            Spacer(1, 7 * mm),
        ]
    )

    summary_rows = [
        ["Amount received", f"{currency} {Decimal(payment['amount']):,.2f}"],
        ["Allocated", f"{currency} {Decimal(data['allocated_amount']):,.2f}"],
        [
            "Unallocated credit",
            f"{currency} {Decimal(data['unallocated_amount']):,.2f}",
        ],
    ]
    if data["tenancy_outstanding_balance"] is not None:
        summary_rows.append(
            [
                "Tenancy outstanding at issue",
                (
                    f"{currency} "
                    f"{Decimal(data['tenancy_outstanding_balance']):,.2f}"
                ),
            ]
        )
    summary_table = Table(
        [
            [
                _paragraph(label, styles["ReceiptLabel"]),
                _paragraph(amount, styles["ReceiptAmount"]),
            ]
            for label, amount in summary_rows
        ],
        colWidths=[110 * mm, 50 * mm],
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 0.75, colors.HexColor("#183B56")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    content.extend(
        [
            summary_table,
            Spacer(1, 8 * mm),
            _paragraph("Thank you.", styles["BodyText"]),
        ]
    )
    try:
        document.build(content)
    except (KeyError, TypeError, ValueError, DjangoValidationError):
        buffer.close()
        raise
    buffer.seek(0)
    return buffer
