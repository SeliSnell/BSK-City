from django.utils import timezone
from rest_framework import generics, permissions
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.views import APIView

from apps.organizations.models import Organization
from common.pagination import StandardResultsSetPagination
from common.permissions import get_active_membership, get_active_organization_id
from common.responses import success_response

from .models import Notification
from .notification_serializers import (
    NotificationListQuerySerializer,
    NotificationSerializer,
)


class NotificationOrganizationMixin:
    def get_notification_organization(self):
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            organization = Organization.objects.filter(
                pk=organization_id,
                is_active=True,
                is_deleted=False,
            ).first()
        else:
            membership = get_active_membership(self.request, self)
            organization = membership.organization if membership else None
        if not organization:
            raise PermissionDenied("An active organization membership is required.")
        return organization

    def get_notification_queryset(self):
        return Notification.objects.filter(
            organization=self.get_notification_organization(),
            organization__is_active=True,
            organization__is_deleted=False,
            user=self.request.user,
        )


class NotificationListView(NotificationOrganizationMixin, generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = NotificationSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        query_serializer = NotificationListQuerySerializer(
            data=self.request.query_params
        )
        query_serializer.is_valid(raise_exception=True)
        queryset = self.get_notification_queryset()
        if query_serializer.validated_data["unread_only"]:
            queryset = queryset.filter(read_at__isnull=True)
        return queryset


class NotificationUnreadCountView(NotificationOrganizationMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        unread_count = self.get_notification_queryset().filter(
            read_at__isnull=True
        ).count()
        return success_response(
            data={"unread_count": unread_count},
            message="Unread notification count retrieved successfully.",
        )


class NotificationReadView(NotificationOrganizationMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, notification_id):
        notification = self.get_notification_queryset().filter(
            pk=notification_id
        ).first()
        if not notification:
            raise NotFound("Notification not found.")

        if notification.read_at is None:
            read_at = timezone.now()
            Notification.objects.filter(
                pk=notification.pk,
                organization=notification.organization,
                user=request.user,
                read_at__isnull=True,
            ).update(read_at=read_at, updated_at=read_at)
            notification.refresh_from_db(fields=["read_at"])
        return success_response(
            data=NotificationSerializer(notification).data,
            message="Notification marked as read.",
        )
