from rest_framework import permissions, serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.views import APIView

from apps.organizations.models import Organization
from apps.organizations.roles import MembershipRole
from apps.properties.models import Estate, PropertyType
from apps.tenancies.models import TenancyStatus
from common.permissions import (
    get_active_membership,
    get_active_organization_id,
)
from common.responses import success_response

from .serializers import (
    DashboardStatsSerializer,
    OperationsDashboardStatsSerializer,
)
from .services import build_dashboard_stats, build_operations_dashboard_stats


class CanViewDashboardStats(permissions.BasePermission):
    allowed_roles = {
        MembershipRole.SUPER_ADMIN,
        MembershipRole.ORG_ADMIN,
        MembershipRole.PROPERTY_MANAGER,
        MembershipRole.FINANCE_OFFICER,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        membership = get_active_membership(request, view)
        return bool(membership and membership.role in self.allowed_roles)


class DashboardStatsView(APIView):
    permission_classes = [CanViewDashboardStats]

    def get_active_organization(self):
        if self.request.user.is_superuser:
            organization_id = get_active_organization_id(self.request, self)
            if not organization_id:
                raise PermissionDenied(
                    "Select an organization using the X-Organization-ID header."
                )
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

    def get(self, request):
        organization = self.get_active_organization()
        filter_serializer = DashboardFilterSerializer(
            data=request.query_params,
            context={"organization": organization},
        )
        filter_serializer.is_valid(raise_exception=True)
        membership = get_active_membership(request, self)
        can_view_financials = (
            request.user.is_superuser
            or (
                membership
                and membership.role
                in {
                    MembershipRole.SUPER_ADMIN,
                    MembershipRole.ORG_ADMIN,
                    MembershipRole.FINANCE_OFFICER,
                }
            )
        )
        stats = build_dashboard_stats(
            organization,
            can_view_financials=can_view_financials,
            **filter_serializer.validated_data,
        )
        data = DashboardStatsSerializer(stats).data
        return success_response(
            data=data,
            message="Dashboard statistics retrieved successfully.",
        )


class CanViewOperationsDashboard(permissions.BasePermission):
    allowed_roles = {
        MembershipRole.SUPER_ADMIN,
        MembershipRole.ORG_ADMIN,
        MembershipRole.PROPERTY_MANAGER,
        MembershipRole.ESTATE_OFFICER,
        MembershipRole.CONTRACTOR,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        membership = get_active_membership(request, view)
        return bool(membership and membership.role in self.allowed_roles)


class OperationsDashboardStatsView(APIView):
    permission_classes = [CanViewOperationsDashboard]

    def get(self, request):
        membership = get_active_membership(request, self)
        if request.user.is_superuser:
            organization_id = get_active_organization_id(request, self)
            if not organization_id:
                raise PermissionDenied(
                    "Select an organization using the X-Organization-ID header."
                )
            organization = Organization.objects.filter(
                id=organization_id,
                is_active=True,
                is_deleted=False,
            ).first()
        else:
            organization = membership.organization if membership else None

        if not organization:
            raise PermissionDenied("An active organization membership is required.")

        stats = build_operations_dashboard_stats(organization)
        data = OperationsDashboardStatsSerializer(stats).data
        return success_response(
            data=data,
            message="Operations dashboard statistics retrieved successfully.",
        )


class DashboardFilterSerializer(serializers.Serializer):
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    estate_id = serializers.UUIDField(required=False)
    property_type = serializers.ChoiceField(
        choices=PropertyType.choices,
        required=False,
    )
    tenancy_status = serializers.ChoiceField(
        choices=TenancyStatus.choices,
        required=False,
    )

    def validate(self, attrs):
        date_from = attrs.get("date_from")
        date_to = attrs.get("date_to")
        if bool(date_from) != bool(date_to):
            raise serializers.ValidationError(
                "Both date_from and date_to are required to apply a date range."
            )
        if date_from and date_to and date_from > date_to:
            raise serializers.ValidationError(
                {"date_to": "End date cannot be before start date."}
            )

        estate_id = attrs.get("estate_id")
        organization = self.context["organization"]
        if estate_id and not Estate.objects.filter(
            pk=estate_id,
            organization=organization,
            is_deleted=False,
        ).exists():
            raise serializers.ValidationError(
                {"estate_id": "Select an estate in the active organization."}
            )
        return attrs
