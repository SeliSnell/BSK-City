from datetime import date, timedelta
from decimal import Decimal
from html import unescape
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.conf import settings
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from apps.finances.models import (
    Charge,
    ChargeType,
    Payment,
    PaymentAllocation,
    PaymentMethod,
)
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.properties.models import Property
from apps.tenancies.models import (
    Tenancy,
    TenancyDocument,
    TenancyDocumentType,
    TenancyStatus,
)
from apps.finances.receipt_service import issue_payment_receipt
from .models import Tenant, TenantStatus


User = get_user_model()


class TenantModelTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Tenant Management Ltd")

    def test_tenant_profile_can_exist_without_a_user_and_normalizes_fields(self):
        tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="  tnt-001 ",
            first_name=" Ama ",
            last_name=" Mensah ",
            email=" AMA@EXAMPLE.COM ",
            phone=" +233 24 000 0000 ",
            emergency_contact_name="  Kofi Mensah ",
        )

        self.assertIsNone(tenant.user)
        self.assertEqual(tenant.tenant_reference, "TNT-001")
        self.assertEqual(tenant.first_name, "Ama")
        self.assertEqual(tenant.last_name, "Mensah")
        self.assertEqual(tenant.email, "ama@example.com")
        self.assertEqual(tenant.phone, "+233 24 000 0000")
        self.assertEqual(tenant.emergency_contact_name, "Kofi Mensah")
        self.assertEqual(tenant.status, TenantStatus.ACTIVE)

    def test_tenant_reference_is_unique_per_organization_and_reusable_after_soft_delete(self):
        tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="TNT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        with self.assertRaises(ValidationError):
            Tenant.objects.create(
                organization=self.organization,
                tenant_reference="tnt-001",
                first_name="Other",
                last_name="Tenant",
            )

        tenant.delete()
        replacement = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="TNT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        self.assertNotEqual(tenant.pk, replacement.pk)

    def test_tenant_requires_names_reference_and_active_organization(self):
        with self.assertRaises(ValidationError):
            Tenant.objects.create(
                organization=self.organization,
                tenant_reference=" ",
                first_name="",
                last_name="",
            )

        inactive_organization = Organization.objects.create(
            name="Inactive Tenant Organization",
            is_active=False,
        )
        with self.assertRaises(ValidationError):
            Tenant.objects.create(
                organization=inactive_organization,
                tenant_reference="TNT-002",
                first_name="Ama",
                last_name="Mensah",
            )


class TenantAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.organization = Organization.objects.create(name="Tenant Management Ltd")
        self.other_organization = Organization.objects.create(name="Other Organization")
        self.user = User.objects.create_user(email="tenant-manager@example.com")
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

    def create_tenant(self, **overrides):
        payload = {
            "tenant_reference": "TNT-001",
            "first_name": "Ama",
            "last_name": "Mensah",
            "email": "ama@example.com",
            "phone": "+233 24 000 0000",
            "alternative_phone": "+233 20 000 0000",
            "emergency_contact_name": "Kofi Mensah",
            "emergency_contact_phone": "+233 55 000 0000",
            "address": "Accra, Ghana",
            "status": TenantStatus.ACTIVE,
        }
        payload.update(overrides)
        return self.client.post("/api/v1/tenants/", payload, format="json")

    def test_create_list_retrieve_update_and_soft_delete(self):
        create_response = self.create_tenant()
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        tenant_id = create_response.data["data"]["id"]
        self.assertEqual(
            create_response.data["data"]["organization_id"],
            str(self.organization.id),
        )
        self.assertEqual(create_response.data["data"]["tenant_reference"], "TNT-001")
        self.assertIsNone(create_response.data["data"]["user"])

        list_response = self.client.get("/api/v1/tenants/?status=ACTIVE&search=Ama")
        detail_response = self.client.get(f"/api/v1/tenants/{tenant_id}/")
        update_response = self.client.patch(
            f"/api/v1/tenants/{tenant_id}/",
            {"phone": "+233 50 000 0000", "status": TenantStatus.INACTIVE},
            format="json",
        )
        delete_response = self.client.delete(f"/api/v1/tenants/{tenant_id}/")

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["data"]["last_name"], "Mensah")
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["data"]["status"], TenantStatus.INACTIVE)
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            Tenant.all_objects.filter(pk=tenant_id, is_deleted=True).exists()
        )

    def test_tenant_profiles_are_isolated_by_active_organization(self):
        other_tenant = Tenant.objects.create(
            organization=self.other_organization,
            tenant_reference="OTHER-001",
            first_name="Other",
            last_name="Tenant",
        )
        list_response = self.client.get("/api/v1/tenants/")
        detail_response = self.client.get(f"/api/v1/tenants/{other_tenant.id}/")

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 0)
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_writes_are_limited_to_org_admins_and_property_managers(self):
        self.membership.role = MembershipRole.FINANCE_OFFICER
        self.membership.save(update_fields=["role"])

        read_response = self.client.get("/api/v1/tenants/")
        write_response = self.create_tenant()

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_tenant_invitation_activates_account_and_membership(self):
        tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="INVITE-001",
            first_name="Ama",
            last_name="Mensah",
            email="ama.invited@example.com",
            phone="+233 24 000 0000",
        )

        invitation_response = self.client.post(
            f"/api/v1/tenants/{tenant.id}/invite/",
            format="json",
        )

        self.assertEqual(invitation_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("activate-account?uid=", mail.outbox[0].body)
        self.assertIn("&membership=", mail.outbox[0].body)
        self.assertIn("&token=", mail.outbox[0].body)
        self.assertNotIn("&amp;membership=", mail.outbox[0].body)
        tenant.refresh_from_db()
        user = tenant.user
        membership = OrganizationMembership.objects.get(
            organization=self.organization,
            user=user,
        )
        self.assertFalse(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(membership.role, MembershipRole.TENANT)
        self.assertEqual(membership.status, MembershipStatus.PENDING)
        self.assertEqual(invitation_response.data["data"]["account_status"], "INVITED")

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        membership_uid = urlsafe_base64_encode(force_bytes(membership.pk))
        token = default_token_generator.make_token(user)
        invitation_data = {
            "uid": uid,
            "membership": membership_uid,
            "token": token,
        }
        validation_response = self.client.post(
            "/api/v1/auth/tenant-invitation/validate/",
            invitation_data,
            format="json",
        )
        activation_response = self.client.post(
            "/api/v1/auth/tenant-invitation/accept/",
            {
                **invitation_data,
                "password": "Resident-Secure-2026!",
                "password_confirm": "Resident-Secure-2026!",
            },
            format="json",
        )

        self.assertEqual(validation_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            validation_response.data["data"]["organization_name"],
            self.organization.name,
        )
        self.assertEqual(activation_response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        membership.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_email_verified)
        self.assertTrue(user.check_password("Resident-Secure-2026!"))
        self.assertEqual(membership.status, MembershipStatus.ACTIVE)

        login_response = self.client.post(
            "/api/v1/auth/login/",
            {"email": user.email, "password": "Resident-Secure-2026!"},
            format="json",
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        replay_response = self.client.post(
            "/api/v1/auth/tenant-invitation/validate/",
            invitation_data,
            format="json",
        )
        self.assertEqual(replay_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_tenant_invitation_can_be_resent_but_existing_accounts_are_not_overwritten(self):
        tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="INVITE-RESEND",
            first_name="Ama",
            last_name="Mensah",
            email="ama.resend@example.com",
        )
        first_response = self.client.post(
            f"/api/v1/tenants/{tenant.id}/invite/",
            format="json",
        )
        first_url = next(
            line for line in mail.outbox[0].body.splitlines()
            if "/activate-account?" in line
        )
        first_token = parse_qs(urlsplit(unescape(first_url)).query)["token"][0]
        second_response = self.client.post(
            f"/api/v1/tenants/{tenant.id}/invite/",
            format="json",
        )
        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 2)
        tenant.refresh_from_db()
        second_url = next(
            line for line in mail.outbox[1].body.splitlines()
            if "/activate-account?" in line
        )
        second_token = parse_qs(urlsplit(unescape(second_url)).query)["token"][0]
        self.assertFalse(default_token_generator.check_token(tenant.user, first_token))
        self.assertTrue(default_token_generator.check_token(tenant.user, second_token))

        existing_tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="INVITE-EXISTING",
            first_name="Existing",
            last_name="Account",
            email="existing@example.com",
        )
        existing_user = User.objects.create_user(
            email="existing@example.com",
            password="Existing-Secure-2026!",
        )
        existing_response = self.client.post(
            f"/api/v1/tenants/{existing_tenant.id}/invite/",
            format="json",
        )
        self.assertEqual(existing_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(existing_tenant.user_id)
        self.assertTrue(existing_user.check_password("Existing-Secure-2026!"))

    def test_invitation_requires_email_and_tenant_write_permission(self):
        tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="INVITE-NO-EMAIL",
            first_name="No",
            last_name="Email",
        )
        missing_email_response = self.client.post(
            f"/api/v1/tenants/{tenant.id}/invite/",
            format="json",
        )
        self.membership.role = MembershipRole.FINANCE_OFFICER
        self.membership.save(update_fields=["role"])
        denied_response = self.client.post(
            f"/api/v1/tenants/{tenant.id}/invite/",
            format="json",
        )

        self.assertEqual(missing_email_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(denied_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(User.objects.filter(email="").exists())

    def test_failed_invitation_email_is_reported_and_can_be_retried(self):
        tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="INVITE-EMAIL-FAILURE",
            first_name="Ama",
            last_name="Mensah",
            email="ama.retry@example.com",
        )
        with patch("apps.tenants.views.EmailMultiAlternatives.send", return_value=0):
            failed_response = self.client.post(
                f"/api/v1/tenants/{tenant.id}/invite/",
                format="json",
            )

        tenant.refresh_from_db()
        self.assertEqual(failed_response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertFalse(tenant.user.is_active)
        self.assertEqual(
            OrganizationMembership.objects.get(user=tenant.user).status,
            MembershipStatus.PENDING,
        )
        retry_response = self.client.post(
            f"/api/v1/tenants/{tenant.id}/invite/",
            format="json",
        )
        self.assertEqual(retry_response.status_code, status.HTTP_200_OK)

    def test_missing_active_organization_membership_is_denied(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.other_organization.id),
        )
        response = self.client.get("/api/v1/tenants/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_resident_context_is_tenant_role_only_and_scoped_to_own_tenancies(self):
        self.membership.role = MembershipRole.TENANT
        self.membership.save(update_fields=["role"])
        tenant = Tenant.objects.create(
            organization=self.organization,
            user=self.user,
            tenant_reference="RESIDENT-001",
            first_name="Ama",
            last_name="Mensah",
            email=self.user.email,
        )
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference="RESIDENT-PROP-001",
            property_name="Resident Home",
        )
        tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=property_record,
            tenant=tenant,
            agreement_reference="RESIDENT-LEASE-001",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("1200.00"),
            currency="GHS",
            status=TenancyStatus.ACTIVE,
        )

        other_user = User.objects.create_user(email="another.resident@example.com")
        other_tenant = Tenant.objects.create(
            organization=self.organization,
            user=other_user,
            tenant_reference="RESIDENT-002",
            first_name="Kojo",
            last_name="Asare",
        )
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="RESIDENT-PROP-002",
            property_name="Another Home",
        )
        Tenancy.objects.create(
            organization=self.organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="RESIDENT-LEASE-002",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("1500.00"),
            currency="GHS",
            status=TenancyStatus.ACTIVE,
        )

        response = self.client.get("/api/v1/resident/me/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["organization_id"], str(self.organization.id))
        self.assertEqual(len(response.data["data"]["tenants"]), 1)
        self.assertEqual(response.data["data"]["tenants"][0]["id"], str(tenant.id))
        self.assertEqual(len(response.data["data"]["tenants"][0]["tenancies"]), 1)
        self.assertEqual(
            response.data["data"]["tenants"][0]["tenancies"][0]["id"],
            str(tenancy.id),
        )
        self.assertEqual(
            response.data["data"]["tenants"][0]["tenancies"][0]["property_name"],
            "Resident Home",
        )
        resident_tenancy = response.data["data"]["tenants"][0]["tenancies"][0]
        self.assertEqual(resident_tenancy["status_display"], "Active")
        self.assertEqual(str(resident_tenancy["rent_amount"]), "1200.00")
        self.assertEqual(resident_tenancy["payment_frequency_display"], "Monthly")
        self.assertEqual(resident_tenancy["payment_due_day"], 1)
        self.assertFalse(resident_tenancy["has_agreement_document"])

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.other_organization.id),
        )
        other_org_response = self.client.get("/api/v1/resident/me/")
        self.assertEqual(other_org_response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.membership.role = MembershipRole.ORG_ADMIN
        self.membership.save(update_fields=["role"])
        management_role_response = self.client.get("/api/v1/resident/me/")
        self.assertEqual(management_role_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_resident_agreement_document_is_viewable_only_for_own_tenancy(self):
        private_directory = TemporaryDirectory()
        self.addCleanup(private_directory.cleanup)
        storage_settings = {
            **settings.STORAGES,
            "private": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": private_directory.name},
            },
        }
        self.membership.role = MembershipRole.TENANT
        self.membership.save(update_fields=["role"])
        tenant = Tenant.objects.create(
            organization=self.organization,
            user=self.user,
            tenant_reference="AGREEMENT-RESIDENT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        other_tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="AGREEMENT-RESIDENT-002",
            first_name="Kojo",
            last_name="Asare",
        )
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference="AGREEMENT-PROP-001",
            property_name="Agreement Home",
        )
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="AGREEMENT-PROP-002",
            property_name="Other Agreement Home",
        )
        with override_settings(STORAGES=storage_settings):
            tenancy = Tenancy.objects.create(
                organization=self.organization,
                property=property_record,
                tenant=tenant,
                agreement_reference="AGREEMENT-LEASE-001",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                rent_amount=Decimal("1200.00"),
                status=TenancyStatus.ACTIVE,
                agreement_document=ContentFile(
                    b"%PDF-1.4\nresident agreement",
                    name="resident-agreement.pdf",
                ),
            )
            other_tenancy = Tenancy.objects.create(
                organization=self.organization,
                property=other_property,
                tenant=other_tenant,
                agreement_reference="AGREEMENT-LEASE-002",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                rent_amount=Decimal("1500.00"),
                status=TenancyStatus.ACTIVE,
                agreement_document=ContentFile(
                    b"%PDF-1.4\nother agreement",
                    name="other-agreement.pdf",
                ),
            )

            response = self.client.get(
                f"/api/v1/resident/tenancies/{tenancy.id}/agreement-document/"
            )
            content = b"".join(response.streaming_content)
            other_response = self.client.get(
                f"/api/v1/resident/tenancies/{other_tenancy.id}/agreement-document/"
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(content, b"%PDF-1.4\nresident agreement")
        self.assertEqual(other_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_resident_documents_list_and_download_only_authorized_own_files(self):
        private_directory = TemporaryDirectory()
        self.addCleanup(private_directory.cleanup)
        storage_settings = {
            **settings.STORAGES,
            "private": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": private_directory.name},
            },
        }
        self.membership.role = MembershipRole.TENANT
        self.membership.save(update_fields=["role"])
        tenant = Tenant.objects.create(
            organization=self.organization,
            user=self.user,
            tenant_reference="DOCUMENTS-RESIDENT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        other_user = User.objects.create_user(email="documents.other@example.com")
        other_tenant = Tenant.objects.create(
            organization=self.organization,
            user=other_user,
            tenant_reference="DOCUMENTS-RESIDENT-002",
            first_name="Kojo",
            last_name="Asare",
        )
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference="DOCUMENTS-PROP-001",
            property_name="Documents Home",
        )
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="DOCUMENTS-PROP-002",
            property_name="Other Documents Home",
        )

        with override_settings(STORAGES=storage_settings):
            tenancy = Tenancy.objects.create(
                organization=self.organization,
                property=property_record,
                tenant=tenant,
                agreement_reference="DOCUMENTS-LEASE-001",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                rent_amount=Decimal("1200.00"),
                status=TenancyStatus.ACTIVE,
                agreement_document=ContentFile(
                    b"%PDF-1.4\nresident agreement",
                    name="resident-agreement.pdf",
                ),
            )
            other_tenancy = Tenancy.objects.create(
                organization=self.organization,
                property=other_property,
                tenant=other_tenant,
                agreement_reference="DOCUMENTS-LEASE-002",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                rent_amount=Decimal("1500.00"),
                status=TenancyStatus.ACTIVE,
            )
            signed_agreement = TenancyDocument.objects.create(
                organization=self.organization,
                tenancy=tenancy,
                document_type=TenancyDocumentType.SIGNED_AGREEMENT,
                file=ContentFile(b"%PDF-1.4\nsigned agreement", name="signed.pdf"),
                original_filename="signed-agreement.pdf",
            )
            inspection_report = TenancyDocument.objects.create(
                organization=self.organization,
                tenancy=tenancy,
                document_type=TenancyDocumentType.INSPECTION_REPORT,
                file=ContentFile(b"%PDF-1.4\ninspection report", name="inspection.pdf"),
                original_filename="inspection-report.pdf",
            )
            identity_document = TenancyDocument.objects.create(
                organization=self.organization,
                tenancy=tenancy,
                document_type=TenancyDocumentType.ID_DOCUMENT,
                file=ContentFile(b"%PDF-1.4\nidentity", name="identity.pdf"),
                original_filename="identity.pdf",
            )
            other_report = TenancyDocument.objects.create(
                organization=self.organization,
                tenancy=other_tenancy,
                document_type=TenancyDocumentType.INSPECTION_REPORT,
                file=ContentFile(b"%PDF-1.4\nother report", name="other.pdf"),
                original_filename="other-inspection-report.pdf",
            )

            response = self.client.get("/api/v1/resident/documents/")
            report_download = self.client.get(
                f"/api/v1/resident/documents/{inspection_report.id}/download/"
            )
            report_content = b"".join(report_download.streaming_content)
            identity_download = self.client.get(
                f"/api/v1/resident/documents/{identity_document.id}/download/"
            )
            other_download = self.client.get(
                f"/api/v1/resident/documents/{other_report.id}/download/"
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(len(data["agreements"]), 2)
        self.assertEqual(
            {document["source"] for document in data["agreements"]},
            {"TENANCY_AGREEMENT", "TENANCY_DOCUMENT"},
        )
        self.assertEqual(
            data["agreements"][0]["download_path"],
            f"/resident/tenancies/{tenancy.id}/agreement-document/",
        )
        self.assertEqual(len(data["inspection_reports"]), 1)
        self.assertEqual(
            data["inspection_reports"][0]["id"],
            str(inspection_report.id),
        )
        self.assertEqual(report_download.status_code, status.HTTP_200_OK)
        self.assertEqual(report_download["Cache-Control"], "private, no-store")
        self.assertTrue(report_content.startswith(b"%PDF-1.4\ninspection report"))
        self.assertEqual(identity_download.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(other_download.status_code, status.HTTP_404_NOT_FOUND)

    def test_resident_dashboard_aggregates_only_own_active_tenancy_and_finances(self):
        self.membership.role = MembershipRole.TENANT
        self.membership.save(update_fields=["role"])
        tenant = Tenant.objects.create(
            organization=self.organization,
            user=self.user,
            tenant_reference="DASHBOARD-RESIDENT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference="DASHBOARD-PROP-001",
            property_name="Dashboard Home",
            address="10 Example Road",
            city="Accra",
        )
        today = timezone.localdate()
        tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=property_record,
            tenant=tenant,
            agreement_reference="DASHBOARD-LEASE-001",
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=365),
            rent_amount=Decimal("1200.00"),
            currency="GHS",
            status=TenancyStatus.ACTIVE,
        )
        first_charge = Charge.objects.create(
            organization=self.organization,
            tenancy=tenancy,
            charge_type=ChargeType.OTHER,
            description="Monthly rent",
            amount=Decimal("500.00"),
            currency="GHS",
            due_date=today + timedelta(days=5),
        )
        Charge.objects.create(
            organization=self.organization,
            tenancy=tenancy,
            charge_type=ChargeType.UTILITY,
            description="Water",
            amount=Decimal("200.00"),
            currency="GHS",
            due_date=today + timedelta(days=10),
        )
        payment = Payment.objects.create(
            organization=self.organization,
            tenant=tenant,
            tenancy=tenancy,
            payment_reference="DASHBOARD-PAYMENT-001",
            amount=Decimal("150.00"),
            currency="GHS",
            payment_method=PaymentMethod.CASH,
            payment_date=today,
        )
        PaymentAllocation.objects.create(
            organization=self.organization,
            payment=payment,
            charge=first_charge,
            allocated_amount=Decimal("150.00"),
        )

        other_currency_property = Property.objects.create(
            organization=self.organization,
            property_reference="DASHBOARD-PROP-USD",
            property_name="Former Home",
        )
        former_tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=other_currency_property,
            tenant=tenant,
            agreement_reference="DASHBOARD-LEASE-USD",
            start_date=today - timedelta(days=365),
            end_date=today - timedelta(days=1),
            rent_amount=Decimal("1000.00"),
            currency="USD",
            status=TenancyStatus.EXPIRED,
        )
        Charge.objects.create(
            organization=self.organization,
            tenancy=former_tenancy,
            charge_type=ChargeType.OTHER,
            description="Former tenancy balance",
            amount=Decimal("40.00"),
            currency="USD",
            due_date=today - timedelta(days=30),
        )

        other_tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="DASHBOARD-RESIDENT-002",
            first_name="Kojo",
            last_name="Asare",
        )
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="DASHBOARD-PROP-002",
            property_name="Another Home",
        )
        other_tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="DASHBOARD-LEASE-002",
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=365),
            rent_amount=Decimal("1500.00"),
            currency="GHS",
            status=TenancyStatus.ACTIVE,
        )
        Charge.objects.create(
            organization=self.organization,
            tenancy=other_tenancy,
            charge_type=ChargeType.OTHER,
            description="Other resident charge",
            amount=Decimal("900.00"),
            currency="GHS",
            due_date=today + timedelta(days=1),
        )

        response = self.client.get("/api/v1/resident/dashboard/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["current_property"]["name"], "Dashboard Home")
        self.assertEqual(
            data["current_property"]["tenancy_reference"],
            "DASHBOARD-LEASE-001",
        )
        self.assertEqual(data["next_payment"]["amount_due"], "350.00")
        self.assertEqual(data["next_payment"]["due_date"], (today + timedelta(days=5)).isoformat())
        self.assertEqual(
            data["outstanding_balances"],
            [
                {"currency": "GHS", "amount": "550.00"},
                {"currency": "USD", "amount": "40.00"},
            ],
        )
        self.assertIn(
            "DASHBOARD-PAYMENT-001",
            [activity["detail"] for activity in data["recent_activity"]],
        )
        self.assertNotIn(
            "Other resident charge",
            [activity["detail"] for activity in data["recent_activity"]],
        )
        self.assertEqual(data["announcement_count"], 0)

    def test_resident_dashboard_requires_a_linked_tenant_profile(self):
        self.membership.role = MembershipRole.TENANT
        self.membership.save(update_fields=["role"])

        response = self.client.get("/api/v1/resident/dashboard/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_resident_payments_api_scopes_balances_charges_payments_and_receipts(self):
        self.membership.role = MembershipRole.TENANT
        self.membership.save(update_fields=["role"])
        tenant = Tenant.objects.create(
            organization=self.organization,
            user=self.user,
            tenant_reference="PAYMENTS-RESIDENT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        other_tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="PAYMENTS-RESIDENT-002",
            first_name="Kojo",
            last_name="Asare",
        )
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference="PAYMENTS-PROP-001",
            property_name="Payments Home",
        )
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="PAYMENTS-PROP-002",
            property_name="Other Payments Home",
        )
        usd_property = Property.objects.create(
            organization=self.organization,
            property_reference="PAYMENTS-PROP-USD",
            property_name="Payments USD Home",
        )
        today = timezone.localdate()
        tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=property_record,
            tenant=tenant,
            agreement_reference="PAYMENTS-LEASE-001",
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=365),
            rent_amount=Decimal("1000.00"),
            currency="GHS",
            status=TenancyStatus.ACTIVE,
        )
        other_tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="PAYMENTS-LEASE-002",
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=365),
            rent_amount=Decimal("900.00"),
            currency="GHS",
            status=TenancyStatus.ACTIVE,
        )
        usd_tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=usd_property,
            tenant=tenant,
            agreement_reference="PAYMENTS-LEASE-USD",
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=365),
            rent_amount=Decimal("1000.00"),
            currency="USD",
            status=TenancyStatus.ACTIVE,
        )
        paid_charge = Charge.objects.create(
            organization=self.organization,
            tenancy=tenancy,
            charge_type=ChargeType.OTHER,
            description="Previous charge",
            amount=Decimal("100.00"),
            currency="GHS",
            due_date=today - timedelta(days=5),
        )
        open_charge = Charge.objects.create(
            organization=self.organization,
            tenancy=tenancy,
            charge_type=ChargeType.OTHER,
            description="Current charge",
            amount=Decimal("200.00"),
            currency="GHS",
            due_date=today + timedelta(days=5),
        )
        Charge.objects.create(
            organization=self.organization,
            tenancy=other_tenancy,
            charge_type=ChargeType.OTHER,
            description="Other resident charge",
            amount=Decimal("900.00"),
            currency="GHS",
            due_date=today + timedelta(days=1),
        )
        usd_charge = Charge.objects.create(
            organization=self.organization,
            tenancy=usd_tenancy,
            charge_type=ChargeType.OTHER,
            description="USD resident charge",
            amount=Decimal("40.00"),
            currency="USD",
            due_date=today + timedelta(days=10),
        )
        payment = Payment.objects.create(
            organization=self.organization,
            tenant=tenant,
            tenancy=tenancy,
            payment_reference="PAYMENTS-001",
            amount=Decimal("100.00"),
            currency="GHS",
            payment_method=PaymentMethod.CASH,
            payment_date=today,
        )
        PaymentAllocation.objects.create(
            organization=self.organization,
            payment=payment,
            charge=paid_charge,
            allocated_amount=Decimal("100.00"),
        )
        other_payment = Payment.objects.create(
            organization=self.organization,
            tenant=other_tenant,
            tenancy=other_tenancy,
            payment_reference="PAYMENTS-OTHER-001",
            amount=Decimal("50.00"),
            currency="GHS",
            payment_method=PaymentMethod.CASH,
            payment_date=today,
        )
        other_receipt, _ = issue_payment_receipt(
            organization_id=self.organization.id,
            payment_id=other_payment.id,
            issued_by=self.user,
        )
        receipt, _ = issue_payment_receipt(
            organization_id=self.organization.id,
            payment_id=payment.id,
            issued_by=self.user,
        )

        response = self.client.get(
            "/api/v1/resident/payments/?charges_page=1&payments_page=1&page_size=1"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(
            data["balances"],
            [
                {"currency": "GHS", "outstanding_balance": "200.00"},
                {"currency": "USD", "outstanding_balance": "40.00"},
            ],
        )
        self.assertEqual(data["charges"]["count"], 3)
        self.assertEqual(data["charges"]["total_pages"], 3)
        self.assertEqual(data["charges"]["results"][0]["id"], str(paid_charge.id))
        self.assertEqual(data["charges"]["results"][0]["status"], "PAID")
        self.assertEqual(data["payments"]["count"], 1)
        self.assertEqual(
            data["payments"]["results"][0]["payment_reference"],
            "PAYMENTS-001",
        )
        self.assertEqual(
            data["payments"]["results"][0]["receipt"],
            {"id": str(receipt.id), "receipt_number": receipt.receipt_number},
        )

        next_charge_page = self.client.get(
            "/api/v1/resident/payments/?charges_page=2&payments_page=1&page_size=1"
        )
        self.assertEqual(
            next_charge_page.data["data"]["charges"]["results"][0]["id"],
            str(open_charge.id),
        )
        last_charge_page = self.client.get(
            "/api/v1/resident/payments/?charges_page=3&payments_page=1&page_size=1"
        )
        self.assertEqual(
            last_charge_page.data["data"]["charges"]["results"][0]["id"],
            str(usd_charge.id),
        )
        own_receipt_download = self.client.get(
            f"/api/v1/receipts/{receipt.id}/download/"
        )
        self.assertEqual(own_receipt_download.status_code, status.HTTP_200_OK)
        self.assertTrue(b"".join(own_receipt_download.streaming_content).startswith(b"%PDF-"))
        other_receipt_download = self.client.get(
            f"/api/v1/receipts/{other_receipt.id}/download/"
        )
        self.assertEqual(other_receipt_download.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.get(
                "/api/v1/resident/payments/?page_size=101"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_tenant_tenancies_endpoint_returns_only_tenant_scoped_active_records(self):
        tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="TENANCY-LIST",
            first_name="Ama",
            last_name="Mensah",
        )
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference="TENANCY-LIST-PROP",
            property_name="Tenant Tenancy Property",
        )
        tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=property_record,
            tenant=tenant,
            agreement_reference="TENANCY-LIST-001",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("1000.00"),
            currency="GHS",
            status=TenancyStatus.ACTIVE,
        )
        another_tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="OTHER-TENANCY-LIST",
            first_name="Other",
            last_name="Tenant",
        )
        Tenancy.objects.create(
            organization=self.organization,
            property=property_record,
            tenant=another_tenant,
            agreement_reference="OTHER-TENANCY-LIST-001",
            start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31),
            rent_amount=Decimal("1000.00"),
            currency="GHS",
            status=TenancyStatus.ACTIVE,
        )
        response = self.client.get(
            f"/api/v1/tenants/{tenant.id}/tenancies/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(str(response.data["data"][0]["id"]), str(tenancy.id))
        self.assertEqual(
            response.data["data"][0]["property_name"],
            "Tenant Tenancy Property",
        )

    def test_profile_photo_is_served_only_through_authenticated_org_scoped_route(self):
        private_directory = TemporaryDirectory()
        self.addCleanup(private_directory.cleanup)
        private_storage = {
            **settings.STORAGES,
            "private": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": private_directory.name},
            },
        }
        with override_settings(STORAGES=private_storage):
            tenant = Tenant.objects.create(
                organization=self.organization,
                tenant_reference="TNT-PHOTO",
                first_name="Ama",
                last_name="Mensah",
            )
            tenant.profile_photo.save(
                "profile.png",
                ContentFile(b"private tenant photo"),
                save=True,
            )
            try:
                tenant_response = self.client.get(f"/api/v1/tenants/{tenant.id}/")
                photo_response = self.client.get(
                    f"/api/v1/tenants/{tenant.id}/photo/"
                )
                self.assertEqual(tenant_response.status_code, status.HTTP_200_OK)
                self.assertTrue(
                    tenant_response.data["data"]["profile_photo"].endswith(
                        f"/api/v1/tenants/{tenant.id}/photo/"
                    )
                )
                self.assertEqual(photo_response.status_code, status.HTTP_200_OK)
                self.assertEqual(
                    b"".join(photo_response.streaming_content),
                    b"private tenant photo",
                )

                self.client.credentials()
                unauthenticated_response = self.client.get(
                    f"/api/v1/tenants/{tenant.id}/photo/"
                )
                self.assertEqual(
                    unauthenticated_response.status_code,
                    status.HTTP_401_UNAUTHORIZED,
                )
            finally:
                tenant.profile_photo.delete(save=False)
