from django.db import transaction
from django.utils import timezone

from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.views import APIView

from apps.organizations.models import Organization
from apps.organizations.roles import MembershipRole
from common.pagination import StandardResultsSetPagination
from common.permissions import get_active_membership, get_active_organization_id
from common.responses import success_response

from .models import Announcement, AnnouncementRead, AnnouncementStatus
from .announcement_notifications import notify_announcement_recipients
from .resident import get_resident_announcement_queryset
from .serializers import (
    AnnouncementSerializer,
    PublishAnnouncementSerializer,
    ResidentAnnouncementSerializer,
)


class CanManageAnnouncements(permissions.BasePermission):
    allowed_roles = {
        MembershipRole.ORG_ADMIN,
        MembershipRole.PROPERTY_MANAGER,
        MembershipRole.ESTATE_OFFICER,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        membership = get_active_membership(request, view)
        return bool(membership and membership.role in self.allowed_roles)


class AnnouncementViewSet(viewsets.ModelViewSet):
    queryset = Announcement.objects.all()
    serializer_class = AnnouncementSerializer
    permission_classes = [CanManageAnnouncements]
    pagination_class = StandardResultsSetPagination

    def get_active_organization(self):
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            organization = Organization.objects.filter(
                id=organization_id,
                is_active=True,
                is_deleted=False,
            ).first()
        else:
            membership = get_active_membership(self.request, self)
            organization = membership.organization if membership else None
        if not organization:
            raise PermissionDenied("An active organization membership is required.")
        return organization

    def get_queryset(self):
        organization = self.get_active_organization()
        return Announcement.objects.filter(
            organization=organization,
            organization__is_active=True,
            organization__is_deleted=False,
            is_deleted=False,
        ).select_related(
            "organization",
            "estate",
            "building",
            "property",
            "created_by",
        ).prefetch_related("target_tenants")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["active_organization"] = self.get_active_organization()
        return context

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                self.get_serializer(page, many=True).data
            )
        return success_response(
            data=self.get_serializer(queryset, many=True).data,
            message="Announcements retrieved successfully.",
        )

    def retrieve(self, request, *args, **kwargs):
        announcement = self.get_object()
        return success_response(
            data=self.get_serializer(announcement).data,
            message="Announcement retrieved successfully.",
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        announcement = serializer.save(
            organization=self.get_active_organization(),
            created_by=request.user,
        )
        return success_response(
            data=self.get_serializer(announcement).data,
            message="Announcement draft created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        announcement = self.get_object()
        if announcement.status == AnnouncementStatus.PUBLISHED:
            raise ValidationError("Published announcements cannot be edited.")
        serializer = self.get_serializer(
            announcement,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        announcement = serializer.save()
        return success_response(
            data=self.get_serializer(announcement).data,
            message="Announcement updated successfully.",
        )

    def destroy(self, request, *args, **kwargs):
        announcement = self.get_object()
        announcement.delete()
        return success_response(message="Announcement deleted successfully.")

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        serializer = PublishAnnouncementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        requested_time = serializer.validated_data.get("scheduled_at")
        selected_announcement = self.get_object()

        with transaction.atomic():
            announcement = (
                Announcement.objects.filter(
                    organization=self.get_active_organization(),
                    is_deleted=False,
                )
                .select_for_update()
                .get(pk=selected_announcement.pk)
            )
            if announcement.status == AnnouncementStatus.PUBLISHED:
                raise ValidationError("This announcement has already been published.")

            if requested_time:
                announcement.status = AnnouncementStatus.SCHEDULED
                announcement.scheduled_at = requested_time
                announcement.published_at = None
                message = "Announcement scheduled successfully."
            else:
                announcement.status = AnnouncementStatus.PUBLISHED
                announcement.scheduled_at = None
                announcement.published_at = timezone.now()
                message = "Announcement published successfully."
            announcement.save(
                update_fields=[
                    "status",
                    "scheduled_at",
                    "published_at",
                    "updated_at",
                ]
            )
            if not requested_time:
                notify_announcement_recipients(announcement)

        return success_response(
            data=self.get_serializer(announcement).data,
            message=message,
        )


class IsTenantResident(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        membership = get_active_membership(request, view)
        return bool(membership and membership.role == MembershipRole.TENANT)


class ResidentAnnouncementListView(ListAPIView):
    permission_classes = [IsTenantResident]
    serializer_class = ResidentAnnouncementSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        membership = get_active_membership(self.request, self)
        return get_resident_announcement_queryset(
            self.request.user,
            membership.organization,
        )


class ResidentAnnouncementReadView(APIView):
    permission_classes = [IsTenantResident]

    def post(self, request, announcement_id):
        membership = get_active_membership(request, self)
        announcement = get_resident_announcement_queryset(
            request.user,
            membership.organization,
        ).filter(pk=announcement_id).first()
        if not announcement:
            raise NotFound("Announcement not found.")

        announcement_read, _ = AnnouncementRead.objects.get_or_create(
            announcement=announcement,
            user=request.user,
        )
        return success_response(
            data={
                "announcement_id": str(announcement.id),
                "is_read": True,
                "read_at": announcement_read.read_at,
            },
            message="Announcement marked as read.",
        )
