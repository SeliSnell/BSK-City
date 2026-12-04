from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.accounts.models import ResidentNotificationPreference
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.properties.models import Building, Estate, Property
from apps.tenancies.models import Tenancy, TenancyStatus
from apps.tenants.models import Tenant

from .models import (
    Announcement,
    AnnouncementAudienceType,
    Notification,
    NotificationCategory,
    AnnouncementStatus,
    AnnouncementType,
)
from .notification_service import create_notification
from .serializers import AnnouncementSerializer
from .tasks import publish_scheduled_announcements
from apps.finances.models import Charge, ChargeType
from apps.finances.tasks import notify_due_rent_charges


User = get_user_model()


class AnnouncementManagementAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="Communications Estate")
        self.user = User.objects.create_user(email="announcement-admin@example.com")
        token, _ = Token.objects.get_or_create(user=self.user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        self.estate = Estate.objects.create(
            organization=self.organization,
            name="Harbour View",
            reference_code="HV-001",
        )
        self.building = Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="A",
        )
        self.property = Property.objects.create(
            organization=self.organization,
            estate=self.estate,
            building=self.building,
            property_reference="HV-A-001",
            property_name="Apartment 1",
        )
        self.resident_user = User.objects.create_user(email="resident@example.com")
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            user=self.resident_user,
            tenant_reference="TENANT-COMMS-001",
            first_name="Ama",
            last_name="Mensah",
        )
        today = timezone.localdate()
        self.tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=self.property,
            tenant=self.tenant,
            agreement_reference="LEASE-COMMS-001",
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=180),
            rent_amount=Decimal("1000.00"),
            status=TenancyStatus.ACTIVE,
        )

    def create_announcement(self, **overrides):
        payload = {
            "title": "Water service update",
            "body": "Water service will be interrupted tomorrow morning.",
            "announcement_type": AnnouncementType.WATER,
            "audience_type": AnnouncementAudienceType.ALL_RESIDENTS,
        }
        payload.update(overrides)
        return self.client.post(
            "/api/v1/communications/announcements/",
            payload,
            format="json",
        )

    def test_create_and_list_organization_scoped_announcement_draft(self):
        create_response = self.create_announcement()
        list_response = self.client.get("/api/v1/communications/announcements/")

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            create_response.data["data"]["organization_id"],
            str(self.organization.id),
        )
        self.assertEqual(
            create_response.data["data"]["status"],
            AnnouncementStatus.DRAFT,
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)

    def test_audiences_accept_only_active_targets_in_the_organization(self):
        target_queryset = AnnouncementSerializer(
            context={"active_organization": self.organization}
        ).fields["tenant_ids"].child_relation.queryset
        self.assertIn(self.tenant, target_queryset)

        cases = [
            (
                AnnouncementAudienceType.SELECTED_TENANTS,
                {"tenant_ids": [str(self.tenant.id)]},
            ),
            (
                AnnouncementAudienceType.ESTATE,
                {"estate_id": str(self.estate.id)},
            ),
            (
                AnnouncementAudienceType.BUILDING,
                {"building_id": str(self.building.id)},
            ),
            (
                AnnouncementAudienceType.PROPERTY,
                {"property_id": str(self.property.id)},
            ),
        ]

        for audience_type, target in cases:
            response = self.create_announcement(
                title=f"{audience_type.title()} notice",
                audience_type=audience_type,
                **target,
            )
            self.assertEqual(
                response.status_code,
                status.HTTP_201_CREATED,
                f"{audience_type}: {response.data}",
            )
            self.assertEqual(response.data["data"]["audience_type"], audience_type)

        selected_response = self.client.get(
            "/api/v1/communications/announcements/?page=1&page_size=10"
        )
        selected = next(
            item
            for item in selected_response.data["data"]["results"]
            if item["audience_type"] == AnnouncementAudienceType.SELECTED_TENANTS
        )
        self.assertEqual(selected["tenant_ids"], [self.tenant.id])
        self.assertEqual(
            selected["targeted_tenants"],
            [{"id": str(self.tenant.id), "name": "Ama Mensah"}],
        )

        other_organization = Organization.objects.create(name="Other Estate")
        other_estate = Estate.objects.create(
            organization=other_organization,
            name="Other Community",
            reference_code="OTHER-001",
        )
        cross_organization_response = self.create_announcement(
            audience_type=AnnouncementAudienceType.ESTATE,
            estate_id=str(other_estate.id),
        )
        missing_target_response = self.create_announcement(
            audience_type=AnnouncementAudienceType.BUILDING,
        )
        self.assertEqual(
            cross_organization_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            missing_target_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_publish_now_and_schedule_then_publish_due_announcement(self):
        immediate = self.create_announcement(title="Immediate notice")
        immediate_id = immediate.data["data"]["id"]
        published_response = self.client.post(
            f"/api/v1/communications/announcements/{immediate_id}/publish/",
            {},
            format="json",
        )

        future_time = timezone.now() + timedelta(minutes=5)
        scheduled = self.create_announcement(title="Scheduled notice")
        scheduled_id = scheduled.data["data"]["id"]
        scheduled_response = self.client.post(
            f"/api/v1/communications/announcements/{scheduled_id}/publish/",
            {"scheduled_at": future_time.isoformat()},
            format="json",
        )
        invalid_schedule = self.client.post(
            f"/api/v1/communications/announcements/{scheduled_id}/publish/",
            {"scheduled_at": (timezone.now() - timedelta(minutes=1)).isoformat()},
            format="json",
        )

        self.assertEqual(published_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            published_response.data["data"]["status"],
            AnnouncementStatus.PUBLISHED,
        )
        self.assertIsNotNone(published_response.data["data"]["published_at"])
        self.assertEqual(
            Notification.objects.filter(
                user=self.resident_user,
                category=NotificationCategory.ANNOUNCEMENTS,
            ).count(),
            1,
        )
        self.assertEqual(scheduled_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            scheduled_response.data["data"]["status"],
            AnnouncementStatus.SCHEDULED,
        )
        self.assertIsNone(scheduled_response.data["data"]["published_at"])
        self.assertEqual(invalid_schedule.status_code, status.HTTP_400_BAD_REQUEST)

        Announcement.objects.filter(pk=scheduled_id).update(
            scheduled_at=timezone.now() - timedelta(minutes=1)
        )
        task_result = publish_scheduled_announcements.run()
        scheduled_announcement = Announcement.objects.get(pk=scheduled_id)
        self.assertEqual(task_result, {"published_count": 1})
        self.assertEqual(scheduled_announcement.status, AnnouncementStatus.PUBLISHED)
        self.assertIsNotNone(scheduled_announcement.published_at)
        self.assertEqual(
            Notification.objects.filter(
                user=self.resident_user,
                category=NotificationCategory.ANNOUNCEMENTS,
            ).count(),
            2,
        )
        self.assertEqual(
            publish_scheduled_announcements.run(),
            {"published_count": 0},
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.resident_user,
                category=NotificationCategory.ANNOUNCEMENTS,
            ).count(),
            2,
        )

    def test_selected_tenant_announcement_only_notifies_targeted_residents(self):
        other_user = User.objects.create_user(email="untargeted-resident@example.com")
        other_tenant = Tenant.objects.create(
            organization=self.organization,
            user=other_user,
            tenant_reference="TENANT-COMMS-002",
            first_name="Kojo",
            last_name="Asare",
        )
        today = timezone.localdate()
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="HV-A-002",
            property_name="Apartment 2",
        )
        Tenancy.objects.create(
            organization=self.organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="LEASE-COMMS-002",
            start_date=today - timedelta(days=10),
            end_date=today + timedelta(days=100),
            rent_amount=Decimal("900.00"),
            status=TenancyStatus.ACTIVE,
        )
        announcement = self.create_announcement(
            audience_type=AnnouncementAudienceType.SELECTED_TENANTS,
            tenant_ids=[str(self.tenant.id)],
        )
        announcement_id = announcement.data["data"]["id"]

        response = self.client.post(
            f"/api/v1/communications/announcements/{announcement_id}/publish/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            Notification.objects.filter(
                user=self.resident_user,
                category=NotificationCategory.ANNOUNCEMENTS,
            ).count(),
            1,
        )
        self.assertFalse(
            Notification.objects.filter(user=other_user).exists()
        )

    def test_only_announcement_management_roles_can_manage_org_announcements(self):
        announcement = self.create_announcement()
        other_organization = Organization.objects.create(name="Another Organization")
        other_announcement = Announcement.objects.create(
            organization=other_organization,
            title="Private notice",
            body="Only for the other organization.",
        )

        resident_token, _ = Token.objects.get_or_create(user=self.resident_user)
        resident_client = APIClient()
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.resident_user,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        resident_client.credentials(
            HTTP_AUTHORIZATION=f"Token {resident_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        list_response = resident_client.get("/api/v1/communications/announcements/")
        cross_organization_response = self.client.get(
            f"/api/v1/communications/announcements/{other_announcement.id}/"
        )
        self.assertEqual(announcement.status_code, status.HTTP_201_CREATED)
        self.assertEqual(list_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            cross_organization_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )


class ResidentAnnouncementFeedTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Resident Communications")
        self.resident_user = User.objects.create_user(email="resident-feed@example.com")
        self.token, _ = Token.objects.get_or_create(user=self.resident_user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.resident_user,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        self.tenant = Tenant.objects.create(
            organization=self.organization,
            user=self.resident_user,
            tenant_reference="RESIDENT-FEED-001",
            first_name="Ama",
            last_name="Mensah",
        )
        today = timezone.localdate()
        self.estate = Estate.objects.create(
            organization=self.organization,
            name="Resident Estate",
            reference_code="RES-FEED-EST",
        )
        self.building = Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="RES-A",
        )
        self.property = Property.objects.create(
            organization=self.organization,
            estate=self.estate,
            building=self.building,
            property_reference="RES-FEED-PROP",
            property_name="Resident Home",
        )
        self.tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=self.property,
            tenant=self.tenant,
            agreement_reference="RES-FEED-LEASE",
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=180),
            rent_amount=Decimal("1000.00"),
            status=TenancyStatus.ACTIVE,
        )

    def create_announcement(self, audience_type, **targets):
        announcement = Announcement.objects.create(
            organization=targets.pop("organization", self.organization),
            title=f"{audience_type.title()} resident notice",
            body="A notice for residents.",
            audience_type=audience_type,
            status=targets.pop("status", AnnouncementStatus.PUBLISHED),
            published_at=targets.pop("published_at", timezone.now()),
            **targets,
        )
        return announcement

    def test_feed_includes_only_published_announcements_for_current_resident_audience(self):
        announcements = [
            self.create_announcement(AnnouncementAudienceType.ALL_RESIDENTS),
            self.create_announcement(
                AnnouncementAudienceType.ESTATE,
                estate=self.estate,
            ),
            self.create_announcement(
                AnnouncementAudienceType.BUILDING,
                building=self.building,
            ),
            self.create_announcement(
                AnnouncementAudienceType.PROPERTY,
                property=self.property,
            ),
        ]
        selected = self.create_announcement(AnnouncementAudienceType.SELECTED_TENANTS)
        selected.target_tenants.add(self.tenant)

        another_property = Property.objects.create(
            organization=self.organization,
            property_reference="RES-FEED-OTHER-PROP",
            property_name="Another Home",
        )
        self.create_announcement(
            AnnouncementAudienceType.PROPERTY,
            property=another_property,
        )
        self.create_announcement(
            AnnouncementAudienceType.ALL_RESIDENTS,
            status=AnnouncementStatus.DRAFT,
            published_at=None,
        )
        self.create_announcement(
            AnnouncementAudienceType.ALL_RESIDENTS,
            status=AnnouncementStatus.SCHEDULED,
            published_at=None,
            scheduled_at=timezone.now() + timedelta(days=1),
        )
        other_organization = Organization.objects.create(name="Other Resident Org")
        self.create_announcement(
            AnnouncementAudienceType.ALL_RESIDENTS,
            organization=other_organization,
        )

        response = self.client.get("/api/v1/resident/announcements/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["data"]["results"]
        self.assertEqual(
            {item["id"] for item in results},
            {str(item.id) for item in announcements + [selected]},
        )
        self.assertTrue(all(not item["is_read"] for item in results))
        self.assertEqual(response.data["data"]["count"], 5)

    def test_mark_read_is_idempotent_and_private_to_resident_user(self):
        announcement = self.create_announcement(AnnouncementAudienceType.ALL_RESIDENTS)
        read_url = f"/api/v1/resident/announcements/{announcement.id}/read/"
        dashboard_before_read = self.client.get("/api/v1/resident/dashboard/")

        first_response = self.client.post(read_url, {}, format="json")
        second_response = self.client.post(read_url, {}, format="json")
        list_response = self.client.get("/api/v1/resident/announcements/")

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            first_response.data["data"]["read_at"],
            second_response.data["data"]["read_at"],
        )
        self.assertEqual(list_response.data["data"]["results"][0]["is_read"], True)
        self.assertIsNotNone(list_response.data["data"]["results"][0]["read_at"])
        dashboard_after_read = self.client.get("/api/v1/resident/dashboard/")
        self.assertEqual(
            dashboard_before_read.data["data"]["announcement_count"],
            1,
        )
        self.assertEqual(
            dashboard_after_read.data["data"]["announcement_count"],
            0,
        )

        other_user = User.objects.create_user(email="other-resident-feed@example.com")
        other_token, _ = Token.objects.get_or_create(user=other_user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=other_user,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        other_tenant = Tenant.objects.create(
            organization=self.organization,
            user=other_user,
            tenant_reference="RESIDENT-FEED-002",
            first_name="Kojo",
            last_name="Asare",
        )
        today = timezone.localdate()
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="RES-FEED-OTHER-LEASE",
            property_name="Other Resident Home",
        )
        Tenancy.objects.create(
            organization=self.organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="RES-FEED-OTHER-LEASE",
            start_date=today - timedelta(days=10),
            end_date=today + timedelta(days=100),
            rent_amount=Decimal("900.00"),
            status=TenancyStatus.ACTIVE,
        )
        other_client = APIClient()
        other_client.credentials(
            HTTP_AUTHORIZATION=f"Token {other_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        other_response = other_client.get("/api/v1/resident/announcements/")

        self.assertEqual(other_response.status_code, status.HTTP_200_OK)
        other_result = other_response.data["data"]["results"][0]
        self.assertEqual(other_result["id"], str(announcement.id))
        self.assertFalse(other_result["is_read"])

    def test_read_endpoint_rejects_non_visible_announcement_and_management_role(self):
        unpublished = self.create_announcement(
            AnnouncementAudienceType.ALL_RESIDENTS,
            status=AnnouncementStatus.DRAFT,
            published_at=None,
        )
        response = self.client.post(
            f"/api/v1/resident/announcements/{unpublished.id}/read/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        manager_user = User.objects.create_user(email="communications-manager@example.com")
        manager_token, _ = Token.objects.get_or_create(user=manager_user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=manager_user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        manager_client = APIClient()
        manager_client.credentials(
            HTTP_AUTHORIZATION=f"Token {manager_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        manager_response = manager_client.get("/api/v1/resident/announcements/")
        self.assertEqual(manager_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_due_rent_task_notifies_once_per_outstanding_charge(self):
        Charge.objects.create(
            organization=self.organization,
            tenancy=self.tenancy,
            charge_type=ChargeType.RENT,
            description="Monthly rent",
            amount=Decimal("1000.00"),
            currency="GHS",
            due_date=timezone.localdate(),
            billing_period_start=timezone.localdate().replace(day=1),
            billing_period_end=timezone.localdate(),
        )

        first_run = notify_due_rent_charges.run()
        second_run = notify_due_rent_charges.run()

        notifications = Notification.objects.filter(
            user=self.resident_user,
            category=NotificationCategory.RENT_DUE,
        )
        self.assertEqual(first_run, {"processed_count": 1})
        self.assertEqual(second_run, {"processed_count": 1})
        self.assertEqual(notifications.count(), 1)
        self.assertEqual(
            notifications.get().dedupe_key,
            f"rent-due:{Charge.objects.get(tenancy=self.tenancy).id}",
        )


class NotificationAPITests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Notification Organization")
        self.user = User.objects.create_user(email="notification-user@example.com")
        self.token, _ = Token.objects.get_or_create(user=self.user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

    def make_notification(self, **overrides):
        values = {
            "organization": self.organization,
            "user": self.user,
            "category": NotificationCategory.RENT_DUE,
            "title": "Rent payment due",
            "message": "Your rent payment is due soon.",
            "action_url": "/payments",
        }
        values.update(overrides)
        return Notification.objects.create(**values)

    def test_api_lists_only_current_users_organization_and_unread_notifications(self):
        unread_first = self.make_notification()
        unread_second = self.make_notification(
            category=NotificationCategory.ANNOUNCEMENTS
        )
        read_notification = self.make_notification(
            category=NotificationCategory.MAINTENANCE_UPDATES,
            read_at=timezone.now(),
        )

        other_user = User.objects.create_user(email="another-notification-user@example.com")
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=other_user,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        other_user_notification = self.make_notification(user=other_user)
        other_organization = Organization.objects.create(
            name="Other Notification Organization"
        )
        other_org_notification = self.make_notification(organization=other_organization)

        list_response = self.client.get("/api/v1/notifications/?page=1&page_size=10")
        unread_response = self.client.get(
            "/api/v1/notifications/?unread_only=true&page=1&page_size=10"
        )
        count_response = self.client.get("/api/v1/notifications/unread-count/")

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        listed_ids = {
            item["id"] for item in list_response.data["data"]["results"]
        }
        self.assertEqual(
            listed_ids,
            {
                str(unread_first.id),
                str(unread_second.id),
                str(read_notification.id),
            },
            "Only the requesting user's notifications in their active organization should appear.",
        )
        self.assertEqual(list_response.data["data"]["count"], 3)
        self.assertEqual(unread_response.data["data"]["count"], 2)
        self.assertEqual(count_response.data["data"]["unread_count"], 2)
        self.assertEqual(
            unread_response.data["data"]["results"][0]["category"],
            NotificationCategory.ANNOUNCEMENTS,
        )

    def test_mark_read_is_idempotent_and_notification_is_not_visible_to_other_users(self):
        notification = self.make_notification()
        read_path = f"/api/v1/notifications/{notification.id}/read/"

        first_response = self.client.post(read_path, {}, format="json")
        second_response = self.client.post(read_path, {}, format="json")
        count_response = self.client.get("/api/v1/notifications/unread-count/")

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertTrue(first_response.data["data"]["is_read"])
        self.assertEqual(
            first_response.data["data"]["read_at"],
            second_response.data["data"]["read_at"],
        )
        self.assertEqual(count_response.data["data"]["unread_count"], 0)

        other_user = User.objects.create_user(email="private-notification-user@example.com")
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
        hidden_response = other_client.post(read_path, {}, format="json")
        self.assertEqual(hidden_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_notification_creation_obeys_category_preferences(self):
        ResidentNotificationPreference.objects.create(
            user=self.user,
            rent_due=False,
        )

        disabled_notification = create_notification(
            organization=self.organization,
            user=self.user,
            category=NotificationCategory.RENT_DUE,
            title="Rent due",
            message="This notification is disabled by preference.",
        )
        enabled_notification = create_notification(
            organization=self.organization,
            user=self.user,
            category=NotificationCategory.ANNOUNCEMENTS,
            title="Community notice",
            message="A new community notice is available.",
            action_url="/announcements",
        )

        self.assertIsNone(disabled_notification)
        self.assertIsNotNone(enabled_notification)
        self.assertEqual(
            Notification.objects.filter(user=self.user).count(),
            1,
        )
        with self.assertRaises(ValueError):
            create_notification(
                organization=self.organization,
                user=self.user,
                category="unknown",
                title="Invalid",
                message="Invalid category.",
            )
