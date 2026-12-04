import os

from rest_framework.exceptions import PermissionDenied

from apps.tenancies.models import Tenancy, TenancyDocument, TenancyDocumentType
from .models import Tenant


RESIDENT_DOCUMENT_TYPES = (
    TenancyDocumentType.SIGNED_AGREEMENT,
    TenancyDocumentType.INSPECTION_REPORT,
)


def get_resident_tenancy_document_queryset(user, organization):
    return TenancyDocument.objects.select_related(
        "tenancy",
        "tenancy__property",
    ).filter(
        organization=organization,
        organization__is_active=True,
        organization__is_deleted=False,
        tenancy__organization=organization,
        tenancy__tenant__user=user,
        tenancy__tenant__organization=organization,
        tenancy__tenant__is_deleted=False,
        tenancy__is_deleted=False,
        tenancy__property__organization=organization,
        tenancy__property__is_deleted=False,
        document_type__in=RESIDENT_DOCUMENT_TYPES,
        is_deleted=False,
    ).order_by("-created_at", "id")


def build_resident_documents_data(user, organization):
    tenants = Tenant.objects.filter(
        user=user,
        organization=organization,
        organization__is_active=True,
        organization__is_deleted=False,
        is_deleted=False,
    )
    if not tenants.exists():
        raise PermissionDenied(
            "Your resident account is not linked to a tenant profile in this organization."
        )

    tenancies = Tenancy.objects.filter(
        organization=organization,
        organization__is_active=True,
        organization__is_deleted=False,
        tenant__in=tenants,
        tenant__is_deleted=False,
        is_deleted=False,
        property__organization=organization,
        property__is_deleted=False,
    ).select_related("property")

    agreements = []
    for tenancy in tenancies:
        if not tenancy.agreement_document:
            continue
        extension = os.path.splitext(tenancy.agreement_document.name)[1].lower()
        agreements.append(
            {
                "id": str(tenancy.id),
                "source": "TENANCY_AGREEMENT",
                "document_type": TenancyDocumentType.SIGNED_AGREEMENT,
                "document_type_display": TenancyDocumentType.SIGNED_AGREEMENT.label,
                "filename": f"{tenancy.agreement_reference}-agreement{extension}",
                "description": "",
                "tenancy_id": str(tenancy.id),
                "tenancy_reference": tenancy.agreement_reference,
                "property_name": tenancy.property.property_name,
                "created_at": None,
                "download_path": (
                    f"/resident/tenancies/{tenancy.id}/agreement-document/"
                ),
            }
        )

    inspection_reports = []
    for document in get_resident_tenancy_document_queryset(
        user,
        organization,
    ):
        data = {
            "id": str(document.id),
            "source": "TENANCY_DOCUMENT",
            "document_type": document.document_type,
            "document_type_display": document.get_document_type_display(),
            "filename": document.original_filename,
            "description": document.description,
            "tenancy_id": str(document.tenancy_id),
            "tenancy_reference": document.tenancy.agreement_reference,
            "property_name": document.tenancy.property.property_name,
            "created_at": document.created_at.isoformat(),
            "download_path": f"/resident/documents/{document.id}/download/",
        }
        if document.document_type == TenancyDocumentType.SIGNED_AGREEMENT:
            agreements.append(data)
        elif document.document_type == TenancyDocumentType.INSPECTION_REPORT:
            inspection_reports.append(data)

    return {
        "agreements": agreements,
        "inspection_reports": inspection_reports,
    }
