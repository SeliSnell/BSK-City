from io import BytesIO
from tempfile import TemporaryDirectory
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.properties.models import Property, PropertyUnit
from apps.tenancies.models import Tenancy, TenancyStatus
from apps.tenants.models import Tenant

from .models import (
    HandoverMeterReading,
    InspectionHandoverRecord,
    Inspection,
    InspectionChecklistItem,
    InspectionChecklistPhoto,
    InspectionCondition,
    InspectionStatus,
    InspectionType,
)


User = get_user_model()


class InspectionAPITests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Inspection Estate")
        self.manager = User.objects.create_user(email="inspector@example.com")
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.manager,
            role=MembershipRole.ESTATE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        self.client = self.client_for(self.manager, self.organization)
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="INSPECT-PROP-001",
            property_name="Inspection Home",
        )
        self.unit = PropertyUnit.objects.create(
            property=self.property,
            unit_reference="INSPECT-UNIT-001",
            unit_name="Unit 1",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="INSPECT-TENANT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        today = timezone.localdate()
        self.tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=self.property,
            property_unit=self.unit,
            tenant=self.tenant,
            agreement_reference="INSPECT-LEASE-001",
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=180),
            rent_amount=Decimal("1200.00"),
            status=TenancyStatus.ACTIVE,
        )
        self.inspection = Inspection.objects.create(
            organization=self.organization,
            property=self.property,
            property_unit=self.unit,
            tenancy=self.tenancy,
            inspection_type=InspectionType.MOVE_IN,
            inspector=self.manager,
        )

    def client_for(self, user, organization):
        token, _ = Token.objects.get_or_create(user=user)
        client = APIClient()
        client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}",
            HTTP_X_ORGANIZATION_ID=str(organization.id),
        )
        return client

    def create_png_upload(self, name="inspection.png"):
        image_buffer = BytesIO()
        Image.new("RGB", (2, 2), color="blue").save(image_buffer, format="PNG")
        return SimpleUploadedFile(
            name,
            image_buffer.getvalue(),
            content_type="image/png",
        )

    def test_create_list_update_and_soft_delete_inspection(self):
        response = self.client.post(
            "/api/v1/inspections/",
            {
                "property": str(self.property.id),
                "property_unit": str(self.unit.id),
                "tenancy": str(self.tenancy.id),
                "inspection_type": InspectionType.OTHER,
                "inspection_date": timezone.localdate().isoformat(),
                "summary": "  Pre-occupancy review  ",
                "notes": "  Check the water meter.  ",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        inspection_id = response.data["data"]["id"]
        inspection = Inspection.objects.get(pk=inspection_id)
        self.assertEqual(inspection.organization, self.organization)
        self.assertEqual(inspection.inspector, self.manager)
        self.assertEqual(inspection.status, InspectionStatus.SCHEDULED)
        self.assertEqual(inspection.summary, "Pre-occupancy review")
        self.assertEqual(inspection.notes, "Check the water meter.")

        listing = self.client.get(
            "/api/v1/inspections/",
            {
                "inspection_type": InspectionType.OTHER,
                "status": InspectionStatus.SCHEDULED,
            },
        )
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["data"]["count"], 1)

        update = self.client.patch(
            f"/api/v1/inspections/{inspection_id}/",
            {"status": InspectionStatus.COMPLETED, "summary": "Review complete."},
            format="json",
        )
        self.assertEqual(update.status_code, status.HTTP_200_OK)
        self.assertEqual(update.data["data"]["status"], InspectionStatus.COMPLETED)

        deleted = self.client.delete(f"/api/v1/inspections/{inspection_id}/")
        self.assertEqual(deleted.status_code, status.HTTP_200_OK)
        self.assertTrue(Inspection.all_objects.get(pk=inspection_id).is_deleted)
        self.assertEqual(
            self.client.get(f"/api/v1/inspections/{inspection_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_tenancy_and_unit_are_optional_and_inspector_defaults_to_request_user(self):
        response = self.client.post(
            "/api/v1/inspections/",
            {
                "property": str(self.property.id),
                "inspection_type": InspectionType.MAINTENANCE,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(response.data["data"]["property_unit"])
        self.assertIsNone(response.data["data"]["tenancy"])
        self.assertEqual(response.data["data"]["inspector"], self.manager.id)

        resident = User.objects.create_user(email="ineligible-inspector@example.com")
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=resident,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        invalid_inspector = self.client.post(
            "/api/v1/inspections/",
            {
                "property": str(self.property.id),
                "inspection_type": InspectionType.ROUTINE,
                "inspector": str(resident.id),
            },
            format="json",
        )
        self.assertEqual(
            invalid_inspector.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_rejects_mismatched_unit_tenancy_and_invalid_choices(self):
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="INSPECT-PROP-002",
            property_name="Other Inspection Home",
        )
        other_unit = PropertyUnit.objects.create(
            property=other_property,
            unit_reference="INSPECT-UNIT-002",
            unit_name="Other Unit",
        )
        responses = [
            self.client.post(
                "/api/v1/inspections/",
                {
                    "property": str(self.property.id),
                    "property_unit": str(other_unit.id),
                    "inspection_type": InspectionType.ROUTINE,
                },
                format="json",
            ),
            self.client.post(
                "/api/v1/inspections/",
                {
                    "property": str(other_property.id),
                    "tenancy": str(self.tenancy.id),
                    "inspection_type": InspectionType.MOVE_OUT,
                },
                format="json",
            ),
            self.client.post(
                "/api/v1/inspections/",
                {
                    "property": str(self.property.id),
                    "inspection_type": "NOT_AN_INSPECTION",
                },
                format="json",
            ),
        ]
        for response in responses:
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inspection_is_scoped_to_organization_and_management_roles(self):
        other_organization = Organization.objects.create(name="Other Inspection Estate")
        other_manager = User.objects.create_user(email="other-inspector@example.com")
        OrganizationMembership.objects.create(
            organization=other_organization,
            user=other_manager,
            role=MembershipRole.PROPERTY_MANAGER,
            status=MembershipStatus.ACTIVE,
        )
        other_property = Property.objects.create(
            organization=other_organization,
            property_reference="OTHER-INSPECT-PROP-001",
            property_name="Other Organization Home",
        )
        other_inspection = Inspection.objects.create(
            organization=other_organization,
            property=other_property,
            inspection_type=InspectionType.ROUTINE,
            inspector=other_manager,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/inspections/{other_inspection.id}/"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        resident = User.objects.create_user(email="inspection-resident@example.com")
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=resident,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        resident_client = self.client_for(resident, self.organization)
        self.assertEqual(
            resident_client.get("/api/v1/inspections/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_move_in_handover_meter_readings_and_acknowledgements(self):
        endpoint = f"/api/v1/inspections/{self.inspection.id}/handover/"
        create = self.client.post(
            endpoint,
            {
                "key_count": 3,
                "key_notes": "Front door and mailbox keys.",
                "property_condition": "Property accepted in good condition.",
                "damage_observations": "Minor paint marks in the hallway.",
            },
            format="json",
        )
        self.assertEqual(create.status_code, status.HTTP_201_CREATED)
        handover_id = create.data["data"]["id"]
        handover = InspectionHandoverRecord.objects.get(pk=handover_id)
        self.assertEqual(handover.tenancy, self.tenancy)
        self.assertEqual(create.data["data"]["inspection_type"], InspectionType.MOVE_IN)
        self.assertFalse(create.data["data"]["tenant_acknowledged"])
        self.assertFalse(create.data["data"]["management_acknowledged"])
        self.assertEqual(create.data["data"]["meter_readings"], [])

        duplicate = self.client.post(endpoint, {}, format="json")
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

        meter_endpoint = f"{endpoint}meter-readings/"
        reading_response = self.client.post(
            meter_endpoint,
            {
                "meter_type": "ELECTRICITY",
                "meter_identifier": "MTR-001",
                "reading": "1234.500",
                "unit": "kWh",
            },
            format="json",
        )
        self.assertEqual(reading_response.status_code, status.HTTP_201_CREATED)
        reading_id = reading_response.data["data"]["id"]
        self.assertEqual(
            reading_response.data["data"]["meter_type_display"],
            "Electricity",
        )
        self.assertEqual(HandoverMeterReading.objects.get(pk=reading_id).recorded_by, self.manager)

        meter_update = self.client.patch(
            f"{meter_endpoint}{reading_id}/",
            {"reading": "1235.000"},
            format="json",
        )
        self.assertEqual(meter_update.status_code, status.HTTP_200_OK)
        self.assertEqual(
            Decimal(meter_update.data["data"]["reading"]),
            Decimal("1235.000"),
        )

        invalid_reading = self.client.post(
            meter_endpoint,
            {"meter_type": "WATER", "reading": "-1"},
            format="json",
        )
        self.assertEqual(invalid_reading.status_code, status.HTTP_400_BAD_REQUEST)

        tenant_acknowledgement = self.client.post(
            f"{endpoint}tenant-acknowledgement/",
            {
                "acknowledged_by_name": "Ama Mensah",
                "notes": "Signed on the inspection date.",
            },
            format="json",
        )
        self.assertEqual(tenant_acknowledgement.status_code, status.HTTP_200_OK)
        self.assertTrue(tenant_acknowledgement.data["data"]["tenant_acknowledged"])
        self.assertEqual(
            tenant_acknowledgement.data["data"]["tenant_acknowledgement_name"],
            "Ama Mensah",
        )
        handover.refresh_from_db()
        self.assertEqual(
            handover.tenant_acknowledgement_recorded_by,
            self.manager,
        )
        duplicate_tenant_acknowledgement = self.client.post(
            f"{endpoint}tenant-acknowledgement/",
            {"acknowledged_by_name": "Ama Mensah"},
            format="json",
        )
        self.assertEqual(
            duplicate_tenant_acknowledgement.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        management_acknowledgement = self.client.post(
            f"{endpoint}management-acknowledgement/",
            {"notes": "Verified by the estate officer."},
            format="json",
        )
        self.assertEqual(management_acknowledgement.status_code, status.HTTP_200_OK)
        self.assertTrue(
            management_acknowledgement.data["data"]["management_acknowledged"]
        )
        handover.refresh_from_db()
        self.assertEqual(
            handover.management_acknowledged_by,
            self.manager,
        )

    def test_handovers_require_move_in_or_move_out_inspection_with_tenancy(self):
        move_out_inspection = Inspection.objects.create(
            organization=self.organization,
            property=self.property,
            property_unit=self.unit,
            tenancy=self.tenancy,
            inspection_type=InspectionType.MOVE_OUT,
            inspector=self.manager,
        )
        move_out_response = self.client.post(
            f"/api/v1/inspections/{move_out_inspection.id}/handover/",
            {"key_count": 2},
            format="json",
        )
        self.assertEqual(move_out_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            move_out_response.data["data"]["inspection_type"],
            InspectionType.MOVE_OUT,
        )

        routine_inspection = Inspection.objects.create(
            organization=self.organization,
            property=self.property,
            tenancy=self.tenancy,
            inspection_type=InspectionType.ROUTINE,
            inspector=self.manager,
        )
        routine_response = self.client.post(
            f"/api/v1/inspections/{routine_inspection.id}/handover/",
            {},
            format="json",
        )
        self.assertEqual(routine_response.status_code, status.HTTP_400_BAD_REQUEST)

        no_tenancy_inspection = Inspection.objects.create(
            organization=self.organization,
            property=self.property,
            inspection_type=InspectionType.MOVE_OUT,
            inspector=self.manager,
        )
        no_tenancy_response = self.client.post(
            f"/api/v1/inspections/{no_tenancy_inspection.id}/handover/",
            {},
            format="json",
        )
        self.assertEqual(
            no_tenancy_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_checklist_items_support_condition_comments_actions_and_soft_delete(self):
        create = self.client.post(
            f"/api/v1/inspections/{self.inspection.id}/checklist-items/",
            {
                "area": "  Walls and paint  ",
                "condition": InspectionCondition.FAIR,
                "comments": "  Small marks near the entrance.  ",
                "required_action": "  Touch up the paint.  ",
                "position": 2,
            },
            format="json",
        )
        self.assertEqual(create.status_code, status.HTTP_201_CREATED)
        item_id = create.data["data"]["id"]
        item = InspectionChecklistItem.objects.get(pk=item_id)
        self.assertEqual(item.organization, self.organization)
        self.assertEqual(item.area, "Walls and paint")
        self.assertEqual(item.comments, "Small marks near the entrance.")
        self.assertEqual(item.required_action, "Touch up the paint.")
        self.assertEqual(item.condition, InspectionCondition.FAIR)

        listing = self.client.get(
            f"/api/v1/inspections/{self.inspection.id}/checklist-items/"
        )
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["data"][0]["id"], item_id)
        self.assertEqual(
            listing.data["data"][0]["condition_display"],
            InspectionCondition.FAIR.label,
        )

        update = self.client.patch(
            f"/api/v1/inspections/{self.inspection.id}/checklist-items/{item_id}/",
            {"condition": InspectionCondition.POOR},
            format="json",
        )
        self.assertEqual(update.status_code, status.HTTP_200_OK)
        self.assertEqual(update.data["data"]["condition"], InspectionCondition.POOR)

        deleted = self.client.delete(
            f"/api/v1/inspections/{self.inspection.id}/checklist-items/{item_id}/"
        )
        self.assertEqual(deleted.status_code, status.HTTP_200_OK)
        self.assertTrue(
            InspectionChecklistItem.all_objects.get(pk=item_id).is_deleted
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/inspections/{self.inspection.id}/checklist-items/{item_id}/"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_checklist_photo_upload_is_validated_private_and_scoped(self):
        item = InspectionChecklistItem.objects.create(
            organization=self.organization,
            inspection=self.inspection,
            area="Kitchen",
            created_by=self.manager,
        )
        private_directory = TemporaryDirectory()
        self.addCleanup(private_directory.cleanup)
        storage_settings = {
            **settings.STORAGES,
            "private": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": private_directory.name},
            },
        }
        endpoint = (
            f"/api/v1/inspections/{self.inspection.id}/"
            f"checklist-items/{item.id}/photos/"
        )
        with override_settings(STORAGES=storage_settings):
            upload = self.client.post(
                endpoint,
                {"photo": self.create_png_upload("kitchen.png")},
                format="multipart",
            )
            self.assertEqual(upload.status_code, status.HTTP_201_CREATED)
            photo = InspectionChecklistPhoto.objects.get(pk=upload.data["data"]["id"])
            self.assertEqual(photo.original_filename, "kitchen.png")
            with self.assertRaises(ValueError):
                _ = photo.file.url

            download = self.client.get(upload.data["data"]["download_url"])
            self.assertEqual(download.status_code, status.HTTP_200_OK)
            self.assertEqual(download["Content-Type"], "image/png")
            self.assertEqual(download["Cache-Control"], "private, no-store")
            self.assertEqual(download["X-Content-Type-Options"], "nosniff")
            self.assertTrue(b"".join(download.streaming_content))

            invalid = self.client.post(
                endpoint,
                {
                    "photo": SimpleUploadedFile(
                        "fake.png",
                        b"not an image",
                        content_type="image/png",
                    )
                },
                format="multipart",
            )
            self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(InspectionChecklistPhoto.objects.count(), 1)

        other_organization = Organization.objects.create(
            name="Other Checklist Estate"
        )
        other_manager = User.objects.create_user(
            email="other-checklist-inspector@example.com"
        )
        OrganizationMembership.objects.create(
            organization=other_organization,
            user=other_manager,
            role=MembershipRole.PROPERTY_MANAGER,
            status=MembershipStatus.ACTIVE,
        )
        other_property = Property.objects.create(
            organization=other_organization,
            property_reference="OTHER-CHECKLIST-PROP",
            property_name="Other Checklist Property",
        )
        other_inspection = Inspection.objects.create(
            organization=other_organization,
            property=other_property,
            inspection_type=InspectionType.ROUTINE,
            inspector=other_manager,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/inspections/{other_inspection.id}/checklist-items/"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
