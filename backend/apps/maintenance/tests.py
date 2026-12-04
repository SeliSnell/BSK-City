from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory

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
from apps.communications.models import Notification, NotificationCategory

from .models import (
    Contractor,
    ContractorStatus,
    MaintenanceRequest,
    MaintenanceRequestCategory,
    MaintenanceRequestStatus,
    MaintenanceRequestUpdate,
    WorkOrder,
    WorkOrderCost,
    WorkOrderCostCategory,
    WorkOrderPhoto,
    WorkOrderPriority,
    WorkOrderStatus,
    WorkOrderUpdate,
)


User = get_user_model()


class ResidentMaintenanceRequestAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="Maintenance Estate")
        self.user = User.objects.create_user(email="resident@example.com")
        self.token, _ = Token.objects.get_or_create(user=self.user)
        self.membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            user=self.user,
            tenant_reference="MAINT-RESIDENT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="MAINT-PROP-001",
            property_name="Resident Home",
        )
        today = timezone.localdate()
        self.tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=self.property,
            tenant=self.tenant,
            agreement_reference="MAINT-LEASE-001",
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=180),
            rent_amount=Decimal("1200.00"),
            status=TenancyStatus.ACTIVE,
        )

    def create_png_upload(self, name="leak.png"):
        image_buffer = BytesIO()
        Image.new("RGB", (2, 2), color="blue").save(image_buffer, format="PNG")
        return SimpleUploadedFile(name, image_buffer.getvalue(), content_type="image/png")

    def create_completed_request(self, suffix):
        create_response = self.client.post(
            "/api/v1/resident/maintenance-requests/",
            {
                "tenancy_id": str(self.tenancy.id),
                "category": MaintenanceRequestCategory.PLUMBING,
                "description": "The bathroom tap is leaking.",
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        request_id = create_response.data["data"]["id"]

        manager = User.objects.create_user(email=f"maintenance-manager-{suffix}@example.com")
        manager_token, _ = Token.objects.get_or_create(user=manager)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=manager,
            role=MembershipRole.ESTATE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        manager_client = APIClient()
        manager_client.credentials(
            HTTP_AUTHORIZATION=f"Token {manager_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        for request_status in (
            MaintenanceRequestStatus.UNDER_REVIEW,
            MaintenanceRequestStatus.IN_PROGRESS,
            MaintenanceRequestStatus.COMPLETED,
        ):
            update_response = manager_client.post(
                f"/api/v1/maintenance/requests/{request_id}/updates/",
                {
                    "status": request_status,
                    "response": f"Request moved to {request_status.lower()}.",
                },
                format="json",
            )
            self.assertEqual(update_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                category=NotificationCategory.MAINTENANCE_UPDATES,
            ).count(),
            3,
        )
        return request_id, manager_client

    def test_resident_can_submit_request_with_private_photos(self):
        private_directory = TemporaryDirectory()
        self.addCleanup(private_directory.cleanup)
        storage_settings = {
            **settings.STORAGES,
            "private": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": private_directory.name},
            },
        }

        with override_settings(STORAGES=storage_settings):
            response = self.client.post(
                "/api/v1/resident/maintenance-requests/",
                {
                    "tenancy_id": str(self.tenancy.id),
                    "category": MaintenanceRequestCategory.PLUMBING,
                    "description": "There is a leak under the kitchen sink.",
                    "preferred_access_time": "Weekdays after 3 pm",
                    "photos": [self.create_png_upload()],
                },
                format="multipart",
            )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data["data"]
        request_record = MaintenanceRequest.objects.get(pk=data["id"])
        self.assertEqual(request_record.tenant, self.tenant)
        self.assertEqual(request_record.property, self.property)
        self.assertEqual(request_record.status, "SUBMITTED")
        self.assertEqual(data["category_display"], "Plumbing")
        self.assertEqual(data["photo_files"][0]["original_filename"], "leak.png")
        self.assertEqual(len(data["updates"]), 1)
        self.assertEqual(data["updates"][0]["status"], MaintenanceRequestStatus.SUBMITTED)
        self.assertEqual(data["updates"][0]["author_label"], "You")
        self.assertEqual(request_record.photos.count(), 1)
        with self.assertRaises(ValueError):
            _ = request_record.photos.first().file.url

    def test_resident_tracks_status_and_management_responses_in_timeline(self):
        create_response = self.client.post(
            "/api/v1/resident/maintenance-requests/",
            {
                "tenancy_id": str(self.tenancy.id),
                "category": MaintenanceRequestCategory.PLUMBING,
                "description": "The bathroom tap is leaking.",
            },
            format="json",
        )
        request_id = create_response.data["data"]["id"]

        manager = User.objects.create_user(email="estate-manager@example.com")
        manager_token, _ = Token.objects.get_or_create(user=manager)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=manager,
            role=MembershipRole.ESTATE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        manager_client = APIClient()
        manager_client.credentials(
            HTTP_AUTHORIZATION=f"Token {manager_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        list_response = manager_client.get("/api/v1/maintenance/requests/")
        invalid_transition = manager_client.post(
            f"/api/v1/maintenance/requests/{request_id}/updates/",
            {
                "status": MaintenanceRequestStatus.COMPLETED,
                "response": "The request is complete.",
            },
            format="json",
        )
        update_response = manager_client.post(
            f"/api/v1/maintenance/requests/{request_id}/updates/",
            {
                "status": MaintenanceRequestStatus.UNDER_REVIEW,
                "response": "Our estate team is reviewing the issue.",
            },
            format="json",
        )
        resident_response = self.client.get(
            "/api/v1/resident/maintenance-requests/"
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)
        self.assertEqual(invalid_transition.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(update_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resident_response.status_code, status.HTTP_200_OK)
        tracked_request = resident_response.data["data"]["results"][0]
        self.assertEqual(tracked_request["status"], MaintenanceRequestStatus.UNDER_REVIEW)
        self.assertEqual(tracked_request["status_display"], "Under review")
        self.assertEqual(
            [update["status"] for update in tracked_request["updates"]],
            [
                MaintenanceRequestStatus.SUBMITTED,
                MaintenanceRequestStatus.UNDER_REVIEW,
            ],
        )
        self.assertEqual(
            tracked_request["updates"][1]["response"],
            "Our estate team is reviewing the issue.",
        )
        self.assertEqual(
            tracked_request["updates"][1]["author_label"],
            "Estate management",
        )

    def test_resident_request_history_and_management_actions_are_scoped(self):
        create_response = self.client.post(
            "/api/v1/resident/maintenance-requests/",
            {
                "tenancy_id": str(self.tenancy.id),
                "category": MaintenanceRequestCategory.GENERAL,
                "description": "Please check the front gate.",
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        request_id = create_response.data["data"]["id"]

        other_organization = Organization.objects.create(name="Other Maintenance Estate")
        other_user = User.objects.create_user(email="other-maintenance@example.com")
        other_tenant = Tenant.objects.create(
            organization=other_organization,
            user=other_user,
            tenant_reference="OTHER-MAINT-001",
            first_name="Kojo",
            last_name="Asare",
        )
        other_property = Property.objects.create(
            organization=other_organization,
            property_reference="OTHER-MAINT-PROP-001",
            property_name="Other Resident Home",
        )
        other_tenancy = Tenancy.objects.create(
            organization=other_organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="OTHER-MAINT-LEASE-001",
            start_date=timezone.localdate() - timedelta(days=10),
            end_date=timezone.localdate() + timedelta(days=30),
            rent_amount=Decimal("1000.00"),
            status=TenancyStatus.ACTIVE,
        )
        other_request = MaintenanceRequest.objects.create(
            organization=other_organization,
            tenancy=other_tenancy,
            property=other_property,
            tenant=other_tenant,
            category=MaintenanceRequestCategory.GENERAL,
            description="Other organization's request.",
        )

        manager = User.objects.create_user(email="scoped-manager@example.com")
        manager_token, _ = Token.objects.get_or_create(user=manager)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=manager,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        manager_client = APIClient()
        manager_client.credentials(
            HTTP_AUTHORIZATION=f"Token {manager_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        resident_list = self.client.get("/api/v1/resident/maintenance-requests/")
        denied_management_list = self.client.get("/api/v1/maintenance/requests/")
        denied_management_update = self.client.post(
            f"/api/v1/maintenance/requests/{request_id}/updates/",
            {
                "status": MaintenanceRequestStatus.UNDER_REVIEW,
                "response": "Reviewing.",
            },
            format="json",
        )
        manager_list = manager_client.get("/api/v1/maintenance/requests/")
        cross_organization_update = manager_client.post(
            f"/api/v1/maintenance/requests/{other_request.id}/updates/",
            {
                "status": MaintenanceRequestStatus.UNDER_REVIEW,
                "response": "Reviewing.",
            },
            format="json",
        )

        self.assertEqual(resident_list.status_code, status.HTTP_200_OK)
        self.assertEqual(resident_list.data["data"]["count"], 1)
        self.assertEqual(
            resident_list.data["data"]["results"][0]["id"],
            request_id,
        )
        self.assertEqual(denied_management_list.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(denied_management_update.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(manager_list.status_code, status.HTTP_200_OK)
        self.assertEqual(manager_list.data["data"]["count"], 1)
        self.assertEqual(cross_organization_update.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(MaintenanceRequestUpdate.objects.count(), 1)

    def test_resident_can_confirm_resolution_once_for_a_completed_request(self):
        request_id, _ = self.create_completed_request("confirm")

        feedback_response = self.client.post(
            f"/api/v1/resident/maintenance-requests/{request_id}/feedback/",
            {
                "action": "CONFIRM",
                "feedback": "The leak has been fixed.",
            },
            format="json",
        )
        duplicate_response = self.client.post(
            f"/api/v1/resident/maintenance-requests/{request_id}/feedback/",
            {"action": "CONFIRM"},
            format="json",
        )

        maintenance_request = MaintenanceRequest.objects.get(pk=request_id)
        latest_update = maintenance_request.updates.order_by("-created_at").first()
        self.assertEqual(feedback_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(maintenance_request.status, MaintenanceRequestStatus.CONFIRMED)
        self.assertEqual(latest_update.status, MaintenanceRequestStatus.CONFIRMED)
        self.assertIn("The leak has been fixed.", latest_update.response)
        self.assertEqual(latest_update.author_type, "RESIDENT")

    def test_resident_can_reopen_completed_request_with_reason_for_own_tenancy(self):
        request_id, manager_client = self.create_completed_request("reopen")
        missing_reason = self.client.post(
            f"/api/v1/resident/maintenance-requests/{request_id}/feedback/",
            {"action": "REOPEN"},
            format="json",
        )
        reopen_response = self.client.post(
            f"/api/v1/resident/maintenance-requests/{request_id}/feedback/",
            {
                "action": "REOPEN",
                "feedback": "The leak returned after the repair.",
            },
            format="json",
        )
        management_follow_up = manager_client.post(
            f"/api/v1/maintenance/requests/{request_id}/updates/",
            {
                "status": MaintenanceRequestStatus.UNDER_REVIEW,
                "response": "We will inspect the issue again.",
            },
            format="json",
        )
        request_history = self.client.get(
            "/api/v1/resident/maintenance-requests/"
        ).data["data"]["results"][0]

        self.assertEqual(missing_reason.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(reopen_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(management_follow_up.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            MaintenanceRequest.objects.get(pk=request_id).status,
            MaintenanceRequestStatus.UNDER_REVIEW,
        )
        self.assertEqual(
            [update["status"] for update in request_history["updates"]][-2:],
            [
                MaintenanceRequestStatus.REOPENED,
                MaintenanceRequestStatus.UNDER_REVIEW,
            ],
        )
        self.assertIn(
            "The leak returned after the repair.",
            request_history["updates"][-2]["response"],
        )

        other_user = User.objects.create_user(email="unrelated-resident@example.com")
        other_token, _ = Token.objects.get_or_create(user=other_user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=other_user,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        other_client = APIClient()
        other_client.credentials(
            HTTP_AUTHORIZATION=f"Token {other_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        unauthorized_feedback = other_client.post(
            f"/api/v1/resident/maintenance-requests/{request_id}/feedback/",
            {"action": "CONFIRM"},
            format="json",
        )
        self.assertEqual(unauthorized_feedback.status_code, status.HTTP_404_NOT_FOUND)

    def test_management_can_filter_and_view_maintenance_request_detail(self):
        create_response = self.client.post(
            "/api/v1/resident/maintenance-requests/",
            {
                "tenancy_id": str(self.tenancy.id),
                "category": MaintenanceRequestCategory.PLUMBING,
                "description": "Kitchen sink pipe is leaking.",
                "preferred_access_time": "Weekdays after 4 pm",
            },
            format="json",
        )
        request_id = create_response.data["data"]["id"]

        manager = User.objects.create_user(email="queue-manager@example.com")
        manager_token, _ = Token.objects.get_or_create(user=manager)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=manager,
            role=MembershipRole.ESTATE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        manager_client = APIClient()
        manager_client.credentials(
            HTTP_AUTHORIZATION=f"Token {manager_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        filtered = manager_client.get(
            "/api/v1/maintenance/requests/",
            {"status": "SUBMITTED", "category": "PLUMBING", "search": "sink"},
        )
        detail = manager_client.get(
            f"/api/v1/maintenance/requests/{request_id}/"
        )

        self.assertEqual(filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(filtered.data["data"]["count"], 1)
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["data"]["id"], request_id)
        self.assertEqual(detail.data["data"]["preferred_access_time"], "Weekdays after 4 pm")
        self.assertEqual(detail.data["data"]["updates"][0]["status"], "SUBMITTED")

        invalid_filter = manager_client.get(
            "/api/v1/maintenance/requests/",
            {"status": "NOT_A_STATUS"},
        )
        self.assertEqual(invalid_filter.status_code, status.HTTP_400_BAD_REQUEST)

    def test_management_full_lifecycle_can_hold_approve_and_resume_request(self):
        create_response = self.client.post(
            "/api/v1/resident/maintenance-requests/",
            {
                "tenancy_id": str(self.tenancy.id),
                "category": MaintenanceRequestCategory.ELECTRICAL,
                "description": "The corridor light is not working.",
            },
            format="json",
        )
        request_id = create_response.data["data"]["id"]

        manager = User.objects.create_user(email="lifecycle-manager@example.com")
        manager_token, _ = Token.objects.get_or_create(user=manager)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=manager,
            role=MembershipRole.ESTATE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        manager_client = APIClient()
        manager_client.credentials(
            HTTP_AUTHORIZATION=f"Token {manager_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        under_review = manager_client.post(
            f"/api/v1/maintenance/requests/{request_id}/updates/",
            {"status": "UNDER_REVIEW", "response": "We are reviewing the lighting fault."},
            format="json",
        )
        approved = manager_client.post(
            f"/api/v1/maintenance/requests/{request_id}/updates/",
            {"status": "APPROVED", "response": "The repair has been approved."},
            format="json",
        )
        held = manager_client.post(
            f"/api/v1/maintenance/requests/{request_id}/updates/",
            {"status": "ON_HOLD", "response": "Waiting for a replacement fitting."},
            format="json",
        )
        resumed = manager_client.post(
            f"/api/v1/maintenance/requests/{request_id}/updates/",
            {"status": "IN_PROGRESS", "response": "The replacement fitting is available."},
            format="json",
        )

        self.assertEqual(under_review.status_code, status.HTTP_201_CREATED)
        self.assertEqual(approved.status_code, status.HTTP_201_CREATED)
        self.assertEqual(held.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resumed.status_code, status.HTTP_201_CREATED)
        request_record = MaintenanceRequest.objects.get(pk=request_id)
        self.assertEqual(request_record.status, MaintenanceRequestStatus.IN_PROGRESS)
        self.assertEqual(
            list(request_record.updates.values_list("status", flat=True)),
            [
                MaintenanceRequestStatus.SUBMITTED,
                MaintenanceRequestStatus.UNDER_REVIEW,
                MaintenanceRequestStatus.APPROVED,
                MaintenanceRequestStatus.ON_HOLD,
                MaintenanceRequestStatus.IN_PROGRESS,
            ],
        )

    def test_resident_feedback_is_only_allowed_after_management_completes_request(self):
        create_response = self.client.post(
            "/api/v1/resident/maintenance-requests/",
            {
                "tenancy_id": str(self.tenancy.id),
                "category": MaintenanceRequestCategory.GENERAL,
                "description": "Please check the front gate.",
            },
            format="json",
        )
        request_id = create_response.data["data"]["id"]

        response = self.client.post(
            f"/api/v1/resident/maintenance-requests/{request_id}/feedback/",
            {"action": "CONFIRM"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            MaintenanceRequest.objects.get(pk=request_id).status,
            MaintenanceRequestStatus.SUBMITTED,
        )
        self.assertEqual(MaintenanceRequestUpdate.objects.count(), 1)

    def test_submission_rejects_tenancies_not_owned_or_not_current(self):
        other_user = User.objects.create_user(email="other-resident@example.com")
        other_tenant = Tenant.objects.create(
            organization=self.organization,
            user=other_user,
            tenant_reference="MAINT-RESIDENT-002",
            first_name="Kojo",
            last_name="Asare",
        )
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="MAINT-PROP-002",
            property_name="Other Resident Home",
        )
        other_tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="MAINT-LEASE-002",
            start_date=timezone.localdate() - timedelta(days=10),
            end_date=timezone.localdate() + timedelta(days=30),
            rent_amount=Decimal("1000.00"),
            status=TenancyStatus.ACTIVE,
        )
        expired_tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=Property.objects.create(
                organization=self.organization,
                property_reference="MAINT-PROP-003",
                property_name="Past Home",
            ),
            tenant=self.tenant,
            agreement_reference="MAINT-LEASE-003",
            start_date=timezone.localdate() - timedelta(days=60),
            end_date=timezone.localdate() - timedelta(days=1),
            rent_amount=Decimal("900.00"),
            status=TenancyStatus.ACTIVE,
        )

        for tenancy in (other_tenancy, expired_tenancy):
            response = self.client.post(
                "/api/v1/resident/maintenance-requests/",
                {
                    "tenancy_id": str(tenancy.id),
                    "category": MaintenanceRequestCategory.GENERAL,
                    "description": "Please check this issue.",
                },
                format="multipart",
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(MaintenanceRequest.objects.count(), 0)

    def test_management_membership_cannot_submit_resident_request(self):
        self.membership.role = MembershipRole.ORG_ADMIN
        self.membership.save(update_fields=["role"])

        response = self.client.post(
            "/api/v1/resident/maintenance-requests/",
            {
                "tenancy_id": str(self.tenancy.id),
                "category": MaintenanceRequestCategory.GENERAL,
                "description": "Please inspect the front door.",
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(MaintenanceRequest.objects.count(), 0)

    def test_photo_validation_rejects_invalid_and_oversized_uploads(self):
        oversized_image = SimpleUploadedFile(
            "large.png",
            b"x" * (10 * 1024 * 1024 + 1),
            content_type="image/png",
        )
        oversized_response = self.client.post(
            "/api/v1/resident/maintenance-requests/",
            {
                "tenancy_id": str(self.tenancy.id),
                "category": MaintenanceRequestCategory.GENERAL,
                "description": "Please inspect the front door.",
                "photos": [oversized_image],
            },
            format="multipart",
        )
        self.assertEqual(oversized_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(MaintenanceRequest.objects.count(), 0)

        invalid_image = SimpleUploadedFile(
            "fake.png",
            b"not an image",
            content_type="image/png",
        )
        response = self.client.post(
            "/api/v1/resident/maintenance-requests/",
            {
                "tenancy_id": str(self.tenancy.id),
                "category": MaintenanceRequestCategory.GENERAL,
                "description": "Please inspect the front door.",
                "photos": [invalid_image],
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(MaintenanceRequest.objects.count(), 0)


class WorkOrderAPITests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Work Order Estate")
        self.manager = User.objects.create_user(email="work-order-manager@example.com")
        self.manager_token, _ = Token.objects.get_or_create(user=self.manager)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.manager,
            role=MembershipRole.ESTATE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.manager_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="WO-PROP-001",
            property_name="Work Order Home",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="WO-TENANT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        self.tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=self.property,
            tenant=self.tenant,
            agreement_reference="WO-LEASE-001",
            start_date=timezone.localdate() - timedelta(days=30),
            end_date=timezone.localdate() + timedelta(days=180),
            rent_amount=Decimal("1200.00"),
            status=TenancyStatus.ACTIVE,
        )
        self.request = MaintenanceRequest.objects.create(
            organization=self.organization,
            tenancy=self.tenancy,
            property=self.property,
            tenant=self.tenant,
            category=MaintenanceRequestCategory.PLUMBING,
            description="Kitchen pipe is leaking.",
            status=MaintenanceRequestStatus.UNDER_REVIEW,
        )

    def create_png_upload(self, name="work-order.png"):
        image_buffer = BytesIO()
        Image.new("RGB", (2, 2), color="blue").save(image_buffer, format="PNG")
        return SimpleUploadedFile(name, image_buffer.getvalue(), content_type="image/png")

    def test_create_list_detail_update_and_delete_work_order(self):
        create = self.client.post(
            "/api/v1/maintenance/work-orders/",
            {
                "maintenance_request_id": str(self.request.id),
                "title": "Repair kitchen pipe",
                "description": "Replace the damaged pipe fitting.",
                "priority": WorkOrderPriority.HIGH,
                "scheduled_date": timezone.localdate().isoformat(),
            },
            format="json",
        )
        self.assertEqual(create.status_code, status.HTTP_201_CREATED)
        work_order_id = create.data["data"]["id"]
        work_order = WorkOrder.objects.get(pk=work_order_id)
        self.assertEqual(work_order.organization, self.organization)
        self.assertEqual(work_order.maintenance_request, self.request)
        self.assertEqual(work_order.status, WorkOrderStatus.DRAFT)
        self.assertTrue(work_order.work_order_reference.startswith("WO-"))

        duplicate = self.client.post(
            "/api/v1/maintenance/work-orders/",
            {
                "maintenance_request_id": str(self.request.id),
                "title": "Duplicate work order",
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

        listing = self.client.get(
            "/api/v1/maintenance/work-orders/",
            {"status": "DRAFT", "priority": "HIGH", "search": "kitchen"},
        )
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["data"]["count"], 1)

        detail = self.client.get(
            f"/api/v1/maintenance/work-orders/{work_order_id}/"
        )
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["data"]["work_order_reference"], work_order.work_order_reference)

        update = self.client.patch(
            f"/api/v1/maintenance/work-orders/{work_order_id}/",
            {"status": "SCHEDULED", "scheduled_date": timezone.localdate().isoformat()},
            format="json",
        )
        self.assertEqual(update.status_code, status.HTTP_200_OK)
        work_order.refresh_from_db()
        self.assertEqual(work_order.status, WorkOrderStatus.SCHEDULED)

        deleted = self.client.delete(
            f"/api/v1/maintenance/work-orders/{work_order_id}/"
        )
        self.assertEqual(deleted.status_code, status.HTTP_400_BAD_REQUEST)

    def test_work_orders_are_organization_scoped_and_reject_terminal_requests(self):
        other_org = Organization.objects.create(name="Other Work Order Org")
        other_property = Property.objects.create(
            organization=other_org,
            property_reference="OTHER-WO-PROP",
            property_name="Other Work Order Home",
        )
        other_tenant = Tenant.objects.create(
            organization=other_org,
            tenant_reference="OTHER-WO-TENANT",
            first_name="Kofi",
            last_name="Asare",
        )
        other_tenancy = Tenancy.objects.create(
            organization=other_org,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="OTHER-WO-LEASE",
            start_date=timezone.localdate() - timedelta(days=30),
            rent_amount=Decimal("900.00"),
            status=TenancyStatus.ACTIVE,
        )
        other_request = MaintenanceRequest.objects.create(
            organization=other_org,
            tenancy=other_tenancy,
            property=other_property,
            tenant=other_tenant,
            category=MaintenanceRequestCategory.GENERAL,
            description="Other organization issue",
            status=MaintenanceRequestStatus.UNDER_REVIEW,
        )

        cross_org = self.client.post(
            "/api/v1/maintenance/work-orders/",
            {
                "maintenance_request_id": str(other_request.id),
                "title": "Cross organization work order",
            },
            format="json",
        )
        self.assertEqual(cross_org.status_code, status.HTTP_404_NOT_FOUND)

        self.request.status = MaintenanceRequestStatus.REJECTED
        self.request.save(update_fields=["status", "updated_at"])
        rejected = self.client.post(
            "/api/v1/maintenance/work-orders/",
            {
                "maintenance_request_id": str(self.request.id),
                "title": "Rejected request work order",
            },
            format="json",
        )
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)

    def test_assign_status_and_contractor_scope(self):
        create = self.client.post(
            "/api/v1/maintenance/work-orders/",
            {
                "maintenance_request_id": str(self.request.id),
                "title": "Repair kitchen pipe",
                "priority": WorkOrderPriority.HIGH,
                "scheduled_date": timezone.localdate().isoformat(),
            },
            format="json",
        )
        work_order_id = create.data["data"]["id"]

        contractor = User.objects.create_user(email="assigned-contractor@example.com")
        contractor_token, _ = Token.objects.get_or_create(user=contractor)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=contractor,
            role=MembershipRole.CONTRACTOR,
            status=MembershipStatus.ACTIVE,
        )
        contractor_client = APIClient()
        contractor_client.credentials(
            HTTP_AUTHORIZATION=f"Token {contractor_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        assignees = self.client.get("/api/v1/maintenance/work-order-assignees/")
        self.assertEqual(assignees.status_code, status.HTTP_200_OK)
        assignee_ids = {row["id"] for row in assignees.data["data"]}
        self.assertIn(str(contractor.id), assignee_ids)

        assign = self.client.post(
            f"/api/v1/maintenance/work-orders/{work_order_id}/assign/",
            {"assigned_to": str(contractor.id)},
            format="json",
        )
        self.assertEqual(assign.status_code, status.HTTP_200_OK)
        work_order = WorkOrder.objects.get(pk=work_order_id)
        self.assertEqual(work_order.assigned_to, contractor)
        self.assertIsNotNone(work_order.assigned_at)
        self.assertEqual(work_order.status, WorkOrderStatus.SCHEDULED)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, MaintenanceRequestStatus.ASSIGNED)

        contractor_list = contractor_client.get("/api/v1/maintenance/work-orders/")
        self.assertEqual(contractor_list.status_code, status.HTTP_200_OK)
        self.assertEqual(contractor_list.data["data"]["count"], 1)

        start = contractor_client.post(
            f"/api/v1/maintenance/work-orders/{work_order_id}/status/",
            {"status": "IN_PROGRESS", "notes": "Work started on the leaking pipe."},
            format="json",
        )
        self.assertEqual(start.status_code, status.HTTP_200_OK)
        work_order.refresh_from_db()
        self.assertEqual(work_order.status, WorkOrderStatus.IN_PROGRESS)
        self.assertIsNotNone(work_order.started_at)

        complete = contractor_client.post(
            f"/api/v1/maintenance/work-orders/{work_order_id}/status/",
            {"status": "COMPLETED", "notes": "Pipe fitting replaced and leak resolved."},
            format="json",
        )
        self.assertEqual(complete.status_code, status.HTTP_200_OK)
        work_order.refresh_from_db()
        self.assertEqual(work_order.status, WorkOrderStatus.COMPLETED)
        self.assertIsNotNone(work_order.completed_at)
        self.assertEqual(work_order.completion_notes, "Pipe fitting replaced and leak resolved.")
        self.assertEqual(WorkOrderUpdate.objects.filter(work_order=work_order).count(), 3)

        invalid = contractor_client.post(
            f"/api/v1/maintenance/work-orders/{work_order_id}/status/",
            {"status": "IN_PROGRESS", "notes": "Cannot move backward after completion."},
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

    def test_contractor_cannot_view_or_update_unassigned_work_order(self):
        work_order = WorkOrder.objects.create(
            organization=self.organization,
            maintenance_request=self.request,
            title="Unassigned repair",
            created_by=self.manager,
        )
        contractor = User.objects.create_user(email="other-contractor@example.com")
        contractor_token, _ = Token.objects.get_or_create(user=contractor)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=contractor,
            role=MembershipRole.CONTRACTOR,
            status=MembershipStatus.ACTIVE,
        )
        contractor_client = APIClient()
        contractor_client.credentials(
            HTTP_AUTHORIZATION=f"Token {contractor_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        detail = contractor_client.get(
            f"/api/v1/maintenance/work-orders/{work_order.id}/"
        )
        status_update = contractor_client.post(
            f"/api/v1/maintenance/work-orders/{work_order.id}/status/",
            {"status": "IN_PROGRESS", "notes": "I should not be able to start this."},
            format="json",
        )

        self.assertEqual(detail.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(status_update.status_code, status.HTTP_400_BAD_REQUEST)

    def test_work_order_assignment_by_contractor_profile_scopes_contractor_access(self):
        work_order = WorkOrder.objects.create(
            organization=self.organization,
            maintenance_request=self.request,
            title="Repair kitchen pipe",
            created_by=self.manager,
        )
        contractor_user = User.objects.create_user(
            email="profile-contractor@example.com"
        )
        contractor_token, _ = Token.objects.get_or_create(user=contractor_user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=contractor_user,
            role=MembershipRole.CONTRACTOR,
            status=MembershipStatus.ACTIVE,
        )
        contractor = Contractor.objects.create(
            organization=self.organization,
            user=contractor_user,
            name="Reliable Plumbing",
            company_name="Reliable Services",
            service_category=MaintenanceRequestCategory.PLUMBING,
        )
        contractor_client = APIClient()
        contractor_client.credentials(
            HTTP_AUTHORIZATION=f"Token {contractor_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        assignees = self.client.get("/api/v1/maintenance/work-order-assignees/")
        contractor_option = next(
            row
            for row in assignees.data["data"]
            if row["assignment_type"] == "CONTRACTOR"
        )
        self.assertEqual(contractor_option["id"], str(contractor.id))
        self.assertEqual(contractor_option["name"], contractor.name)

        assigned = self.client.post(
            f"/api/v1/maintenance/work-orders/{work_order.id}/assign/",
            {"contractor_id": str(contractor.id)},
            format="json",
        )
        self.assertEqual(assigned.status_code, status.HTTP_200_OK)
        self.assertEqual(
            assigned.data["data"]["assigned_contractor_id"],
            str(contractor.id),
        )
        self.assertEqual(
            assigned.data["data"]["assigned_contractor_name"],
            contractor.name,
        )
        work_order.refresh_from_db()
        self.assertEqual(work_order.assigned_contractor, contractor)
        self.assertEqual(work_order.assigned_to, contractor_user)
        unlink = self.client.patch(
            f"/api/v1/contractors/{contractor.id}/",
            {"user": None},
            format="json",
        )
        self.assertEqual(unlink.status_code, status.HTTP_400_BAD_REQUEST)

        contractor_list = contractor_client.get("/api/v1/maintenance/work-orders/")
        contractor_detail = contractor_client.get(
            f"/api/v1/maintenance/work-orders/{work_order.id}/"
        )
        self.assertEqual(contractor_list.status_code, status.HTTP_200_OK)
        self.assertEqual(contractor_list.data["data"]["count"], 1)
        self.assertEqual(contractor_detail.status_code, status.HTTP_200_OK)

        other_user = User.objects.create_user(email="unassigned-contractor@example.com")
        other_token, _ = Token.objects.get_or_create(user=other_user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=other_user,
            role=MembershipRole.CONTRACTOR,
            status=MembershipStatus.ACTIVE,
        )
        other_client = APIClient()
        other_client.credentials(
            HTTP_AUTHORIZATION=f"Token {other_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        other_detail = other_client.get(
            f"/api/v1/maintenance/work-orders/{work_order.id}/"
        )
        other_status = other_client.post(
            f"/api/v1/maintenance/work-orders/{work_order.id}/status/",
            {"status": "IN_PROGRESS", "notes": "Not assigned to me."},
            format="json",
        )
        self.assertEqual(other_detail.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(other_status.status_code, status.HTTP_400_BAD_REQUEST)

        start = contractor_client.post(
            f"/api/v1/maintenance/work-orders/{work_order.id}/status/",
            {"status": "IN_PROGRESS", "notes": "Repair work has started."},
            format="json",
        )
        self.assertEqual(start.status_code, status.HTTP_200_OK)

    def test_cost_entries_are_immutable_and_totals_are_grouped_by_category(self):
        work_order = WorkOrder.objects.create(
            organization=self.organization,
            maintenance_request=self.request,
            title="Repair kitchen pipe",
            created_by=self.manager,
        )
        endpoint = f"/api/v1/maintenance/work-orders/{work_order.id}/costs/"

        labour = self.client.post(
            endpoint,
            {
                "category": WorkOrderCostCategory.LABOUR,
                "description": "Plumber labour",
                "amount": "250.50",
            },
            format="json",
        )
        materials = self.client.post(
            endpoint,
            {
                "category": WorkOrderCostCategory.MATERIALS,
                "description": "Pipe and fittings",
                "amount": "89.40",
                "incurred_on": timezone.localdate().isoformat(),
            },
            format="json",
        )
        self.assertEqual(labour.status_code, status.HTTP_201_CREATED)
        self.assertEqual(materials.status_code, status.HTTP_201_CREATED)
        self.assertEqual(labour.data["data"]["currency"], self.organization.currency)
        self.assertEqual(labour.data["data"]["created_by"], self.manager.id)

        report = self.client.get(endpoint)
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        data = report.data["data"]
        self.assertEqual(data["currency"], self.organization.currency)
        self.assertEqual(data["total_amount"], Decimal("339.90"))
        totals = {row["category"]: row["amount"] for row in data["totals_by_category"]}
        self.assertEqual(totals["LABOUR"], Decimal("250.50"))
        self.assertEqual(totals["MATERIALS"], Decimal("89.40"))
        self.assertEqual(totals["OTHER"], Decimal("0.00"))
        self.assertEqual(len(data["costs"]), 2)

        update = self.client.put(
            endpoint,
            {"amount": "1.00"},
            format="json",
        )
        self.assertEqual(update.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_costs_reject_nonpositive_values_and_are_scoped_to_assigned_contractor(self):
        work_order = WorkOrder.objects.create(
            organization=self.organization,
            maintenance_request=self.request,
            title="Repair kitchen pipe",
            created_by=self.manager,
        )
        endpoint = f"/api/v1/maintenance/work-orders/{work_order.id}/costs/"
        invalid = self.client.post(
            endpoint,
            {
                "category": "OTHER",
                "description": "Invalid zero amount",
                "amount": "0.00",
            },
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(WorkOrderCost.objects.count(), 0)

        contractor = User.objects.create_user(email="cost-contractor@example.com")
        contractor_token, _ = Token.objects.get_or_create(user=contractor)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=contractor,
            role=MembershipRole.CONTRACTOR,
            status=MembershipStatus.ACTIVE,
        )
        contractor_client = APIClient()
        contractor_client.credentials(
            HTTP_AUTHORIZATION=f"Token {contractor_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        denied_get = contractor_client.get(endpoint)
        denied_post = contractor_client.post(
            endpoint,
            {
                "category": "LABOUR",
                "description": "Should not be recorded",
                "amount": "50.00",
            },
            format="json",
        )
        self.assertEqual(denied_get.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(denied_post.status_code, status.HTTP_404_NOT_FOUND)

        work_order.assigned_to = contractor
        work_order.save(update_fields=["assigned_to", "updated_at"])
        allowed = contractor_client.post(
            endpoint,
            {
                "category": "LABOUR",
                "description": "Contractor labour",
                "amount": "50.00",
            },
            format="json",
        )
        self.assertEqual(allowed.status_code, status.HTTP_201_CREATED)
        self.assertEqual(WorkOrderCost.objects.count(), 1)

    def test_work_order_photos_are_private_validated_and_included_in_property_history(self):
        private_directory = TemporaryDirectory()
        self.addCleanup(private_directory.cleanup)
        storage_settings = {
            **settings.STORAGES,
            "private": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": private_directory.name},
            },
        }
        work_order = WorkOrder.objects.create(
            organization=self.organization,
            maintenance_request=self.request,
            title="Repair kitchen pipe",
            created_by=self.manager,
        )
        endpoint = f"/api/v1/maintenance/work-orders/{work_order.id}/photos/"

        with override_settings(STORAGES=storage_settings):
            before = self.client.post(
                endpoint,
                {"phase": "BEFORE", "photo": self.create_png_upload("before.png")},
                format="multipart",
            )
            after = self.client.post(
                endpoint,
                {"phase": "AFTER", "photo": self.create_png_upload("after.png")},
                format="multipart",
            )

            self.assertEqual(before.status_code, status.HTTP_201_CREATED)
            self.assertEqual(after.status_code, status.HTTP_201_CREATED)
            self.assertEqual(WorkOrderPhoto.objects.count(), 2)
            photo = WorkOrderPhoto.objects.get(pk=before.data["data"]["id"])
            self.assertEqual(photo.original_filename, "before.png")
            with self.assertRaises(ValueError):
                _ = photo.file.url

            download = self.client.get(before.data["data"]["download_url"])
            self.assertEqual(download.status_code, status.HTTP_200_OK)
            self.assertEqual(download["Content-Type"], "image/png")
            self.assertEqual(b"".join(download.streaming_content), photo.file.open("rb").read())
            self.assertEqual(download["Cache-Control"], "private, no-store")

            invalid = self.client.post(
                endpoint,
                {
                    "phase": "BEFORE",
                    "photo": SimpleUploadedFile(
                        "fake.png",
                        b"not an image",
                        content_type="image/png",
                    ),
                },
                format="multipart",
            )
            self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(WorkOrderPhoto.objects.count(), 2)

            WorkOrderCost.objects.create(
                organization=self.organization,
                work_order=work_order,
                category=WorkOrderCostCategory.LABOUR,
                description="Plumber labour",
                amount=Decimal("125.00"),
                currency=self.organization.currency,
                created_by=self.manager,
            )
            newer_request = MaintenanceRequest.objects.create(
                organization=self.organization,
                tenancy=self.tenancy,
                property=self.property,
                tenant=self.tenant,
                category=MaintenanceRequestCategory.GENERAL,
                description="Inspect the front gate.",
                status=MaintenanceRequestStatus.SUBMITTED,
            )
            MaintenanceRequest.objects.filter(pk=self.request.id).update(
                created_at=timezone.now() - timedelta(days=1)
            )
            history = self.client.get(
                f"/api/v1/maintenance/properties/{self.property.id}/maintenance-history/"
            )
            self.assertEqual(history.status_code, status.HTTP_200_OK)
            history_entries = history.data["data"]["results"]
            self.assertEqual(history_entries[0]["id"], str(newer_request.id))
            entry = next(
                item for item in history_entries if item["id"] == str(self.request.id)
            )
            self.assertEqual(entry["work_order"]["id"], str(work_order.id))
            self.assertEqual(entry["work_order"]["total_cost"], Decimal("125.00"))
            self.assertEqual(entry["work_order"]["currency"], self.organization.currency)
            self.assertEqual(
                {item["phase"] for item in entry["work_order"]["photos"]},
                {"BEFORE", "AFTER"},
            )

    def test_work_order_photo_access_is_limited_to_assigned_contractors_and_property_scope(self):
        private_directory = TemporaryDirectory()
        self.addCleanup(private_directory.cleanup)
        storage_settings = {
            **settings.STORAGES,
            "private": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": private_directory.name},
            },
        }
        work_order = WorkOrder.objects.create(
            organization=self.organization,
            maintenance_request=self.request,
            title="Repair kitchen pipe",
            created_by=self.manager,
        )
        contractor = User.objects.create_user(email="photo-contractor@example.com")
        contractor_token, _ = Token.objects.get_or_create(user=contractor)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=contractor,
            role=MembershipRole.CONTRACTOR,
            status=MembershipStatus.ACTIVE,
        )
        contractor_client = APIClient()
        contractor_client.credentials(
            HTTP_AUTHORIZATION=f"Token {contractor_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        with override_settings(STORAGES=storage_settings):
            photo = WorkOrderPhoto.objects.create(
                organization=self.organization,
                work_order=work_order,
                phase="BEFORE",
                file=self.create_png_upload(),
                original_filename="before.png",
                uploaded_by=self.manager,
            )
            photos_endpoint = f"/api/v1/maintenance/work-orders/{work_order.id}/photos/"
            denied_list = contractor_client.get(photos_endpoint)
            self.assertEqual(denied_list.status_code, status.HTTP_404_NOT_FOUND)
            photo_url = (
                f"/api/v1/maintenance/work-orders/{work_order.id}/photos/{photo.id}/download/"
            )
            denied_download = contractor_client.get(photo_url)
            self.assertEqual(denied_download.status_code, status.HTTP_404_NOT_FOUND)

            work_order.assigned_to = contractor
            work_order.save(update_fields=["assigned_to", "updated_at"])
            allowed_list = contractor_client.get(photos_endpoint)
            self.assertEqual(allowed_list.status_code, status.HTTP_200_OK)
            self.assertEqual(len(allowed_list.data["data"]), 1)
            allowed_download = contractor_client.get(photo_url)
            self.assertEqual(allowed_download.status_code, status.HTTP_200_OK)

            other_org = Organization.objects.create(name="Other History Org")
            other_property = Property.objects.create(
                organization=other_org,
                property_reference="OTHER-HISTORY-PROP",
                property_name="Other History Home",
            )
            cross_org_history = self.client.get(
                f"/api/v1/maintenance/properties/{other_property.id}/maintenance-history/"
            )
            self.assertEqual(cross_org_history.status_code, status.HTTP_404_NOT_FOUND)

            contractor_history = contractor_client.get(
                f"/api/v1/maintenance/properties/{self.property.id}/maintenance-history/"
            )
            self.assertEqual(contractor_history.status_code, status.HTTP_403_FORBIDDEN)


class ContractorAPITests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Contractor Estate")
        self.manager = User.objects.create_user(email="contractor-manager@example.com")
        self.token, _ = Token.objects.get_or_create(user=self.manager)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.manager,
            role=MembershipRole.ESTATE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

    def test_contractor_crud_filtering_and_soft_delete(self):
        create = self.client.post(
            "/api/v1/contractors/",
            {
                "name": "  Kojo Mensah  ",
                "company_name": "  Reliable Plumbing  ",
                "service_category": MaintenanceRequestCategory.PLUMBING,
                "email": "  KOJO@EXAMPLE.COM ",
                "phone": "  0240000000 ",
            },
            format="json",
        )

        self.assertEqual(create.status_code, status.HTTP_201_CREATED)
        contractor_id = create.data["data"]["id"]
        contractor = Contractor.objects.get(pk=contractor_id)
        self.assertEqual(contractor.organization, self.organization)
        self.assertEqual(contractor.name, "Kojo Mensah")
        self.assertEqual(contractor.company_name, "Reliable Plumbing")
        self.assertEqual(contractor.email, "kojo@example.com")
        self.assertEqual(contractor.phone, "0240000000")
        self.assertEqual(contractor.status, ContractorStatus.ACTIVE)

        listing = self.client.get(
            "/api/v1/contractors/",
            {
                "status": ContractorStatus.ACTIVE,
                "service_category": MaintenanceRequestCategory.PLUMBING,
                "search": "Reliable",
            },
        )
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["data"]["count"], 1)

        detail = self.client.get(f"/api/v1/contractors/{contractor_id}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["data"]["service_category_display"], "Plumbing")

        update = self.client.patch(
            f"/api/v1/contractors/{contractor_id}/",
            {"status": ContractorStatus.INACTIVE, "phone": "  0201111111 "},
            format="json",
        )
        self.assertEqual(update.status_code, status.HTTP_200_OK)
        contractor.refresh_from_db()
        self.assertEqual(contractor.status, ContractorStatus.INACTIVE)
        self.assertEqual(contractor.phone, "0201111111")

        deleted = self.client.delete(f"/api/v1/contractors/{contractor_id}/")
        self.assertEqual(deleted.status_code, status.HTTP_200_OK)
        contractor.refresh_from_db()
        self.assertTrue(contractor.is_deleted)
        self.assertEqual(self.client.get("/api/v1/contractors/").data["data"]["count"], 0)

    def test_contractors_are_organization_scoped_and_validate_required_fields(self):
        other_organization = Organization.objects.create(name="Other Contractor Estate")
        other_contractor = Contractor.objects.create(
            organization=other_organization,
            name="Other Contractor",
            service_category=MaintenanceRequestCategory.ELECTRICAL,
        )

        listing = self.client.get("/api/v1/contractors/")
        cross_organization_detail = self.client.get(
            f"/api/v1/contractors/{other_contractor.id}/"
        )
        invalid = self.client.post(
            "/api/v1/contractors/",
            {"name": "   ", "service_category": "NOT_A_SERVICE"},
            format="json",
        )

        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["data"]["count"], 0)
        self.assertEqual(cross_organization_detail.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Contractor.objects.filter(organization=self.organization).count(), 0)

    def test_residents_and_contractors_cannot_manage_contractor_records(self):
        for role, email in (
            (MembershipRole.TENANT, "contractor-api-tenant@example.com"),
            (MembershipRole.CONTRACTOR, "contractor-api-contractor@example.com"),
        ):
            user = User.objects.create_user(email=email)
            token, _ = Token.objects.get_or_create(user=user)
            OrganizationMembership.objects.create(
                organization=self.organization,
                user=user,
                role=role,
                status=MembershipStatus.ACTIVE,
            )
            client = APIClient()
            client.credentials(
                HTTP_AUTHORIZATION=f"Token {token.key}",
                HTTP_X_ORGANIZATION_ID=str(self.organization.id),
            )
            response = client.get("/api/v1/contractors/")
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_linked_user_must_have_active_contractor_membership(self):
        contractor_user = User.objects.create_user(
            email="linked-contractor@example.com"
        )
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=contractor_user,
            role=MembershipRole.CONTRACTOR,
            status=MembershipStatus.ACTIVE,
        )
        created = self.client.post(
            "/api/v1/contractors/",
            {
                "name": "Linked Contractor",
                "service_category": MaintenanceRequestCategory.GENERAL,
                "user": str(contractor_user.id),
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(str(created.data["data"]["user"]), str(contractor_user.id))

        unrelated_user = User.objects.create_user(email="unrelated-user@example.com")
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=unrelated_user,
            role=MembershipRole.ESTATE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        rejected = self.client.post(
            "/api/v1/contractors/",
            {
                "name": "Invalidly Linked Contractor",
                "service_category": MaintenanceRequestCategory.GENERAL,
                "user": str(unrelated_user.id),
            },
            format="json",
        )
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
