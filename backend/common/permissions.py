import uuid
from rest_framework import permissions
from apps.organizations.roles import MembershipRole, MembershipStatus


def get_active_organization_id(request, view=None):
    """
    Resolve the active organization ID from request context.
    Evaluates in order:
    1. request.active_organization_id (if set by middleware or previous check)
    2. HTTP headers: X-Organization-ID, X-Org-ID
    3. View URL kwargs: lookup, org_id, organization_pk
    4. Query parameters: organization_id, org_id
    5. User's default active organization membership
    6. User's sole active organization membership if only one exists
    """
    if hasattr(request, "active_organization_id") and request.active_organization_id:
        return str(request.active_organization_id)

    # 1. Check HTTP headers (supports both X-Organization-ID and X-Org-ID)
    header_val = request.headers.get("X-Organization-ID") or request.headers.get("X-Org-ID")
    if header_val:
        cleaned = header_val.strip()
        request.active_organization_id = cleaned
        return cleaned

    # 2. Check view kwargs (e.g. /organizations/{lookup}/...)
    if view and hasattr(view, "kwargs") and view.kwargs:
        lookup = (
            view.kwargs.get("lookup")
            or view.kwargs.get("org_id")
            or view.kwargs.get("organization_pk")
        )
        if lookup:
            try:
                uuid.UUID(str(lookup))
                request.active_organization_id = str(lookup)
                return str(lookup)
            except (ValueError, AttributeError):
                from apps.organizations.models import Organization
                org = Organization.objects.filter(slug__iexact=lookup).only("id").first()
                if org:
                    request.active_organization_id = str(org.id)
                    return str(org.id)

    # 3. Check query parameters
    query_val = request.query_params.get("organization_id") or request.query_params.get("org_id")
    if query_val:
        cleaned = query_val.strip()
        request.active_organization_id = cleaned
        return cleaned

    # 4. Fallback to user's default active membership or sole membership
    if request.user and request.user.is_authenticated:
        default_membership = request.user.memberships.filter(
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
            is_default=True,
            organization__is_deleted=False,
            organization__is_active=True,
        ).first()
        if default_membership:
            request.active_organization_id = str(default_membership.organization_id)
            return str(default_membership.organization_id)

        active_memberships = list(request.user.memberships.filter(
            status=MembershipStatus.ACTIVE,
            is_deleted=False,
            organization__is_deleted=False,
            organization__is_active=True,
        )[:2])
        if len(active_memberships) == 1:
            request.active_organization_id = str(active_memberships[0].organization_id)
            return str(active_memberships[0].organization_id)

    return None


def get_active_membership(request, view=None):
    """
    Resolve and return the user's active OrganizationMembership instance
    for the active organization. Caches the result on the request object.
    """
    if not (request.user and request.user.is_authenticated):
        return None

    if hasattr(request, "active_membership") and request.active_membership:
        return request.active_membership

    org_id = get_active_organization_id(request, view)
    if not org_id:
        return None

    membership = request.user.memberships.filter(
        organization_id=org_id,
        status=MembershipStatus.ACTIVE,
        is_deleted=False,
        organization__is_deleted=False,
        organization__is_active=True,
    ).select_related("organization", "user").first()

    request.active_membership = membership
    if membership:
        request.active_organization = membership.organization
        request.active_organization_id = str(membership.organization_id)

    return membership


class OrganizationScopedQuerySetMixin:
    """
    Restrict a viewset queryset to the active organization membership.

    Viewsets using this mixin must provide a queryset model with an
    ``organization`` foreign key. Platform superusers retain platform-wide access.
    """

    organization_field = "organization"

    def get_organization_scoped_queryset(self, queryset):
        if self.request.user.is_superuser:
            return queryset

        membership = get_active_membership(self.request, self)
        if not membership:
            return queryset.none()

        return queryset.filter(
            **{f"{self.organization_field}_id": membership.organization_id}
        )


def has_organization_role(request, allowed_roles, view=None):
    """
    Check if the authenticated user has an active membership in the active organization
    with one of the allowed roles. Superusers always return True.
    """
    if not (request.user and request.user.is_authenticated):
        return False

    # Platform super admins bypass role checks
    if request.user.is_superuser:
        return True

    membership = get_active_membership(request, view)
    if not membership:
        return False

    if isinstance(allowed_roles, (list, tuple, set)):
        return membership.role in allowed_roles
    return membership.role == allowed_roles


# -----------------------------------------------------------------------------
# Base & Role-Based Permission Classes
# -----------------------------------------------------------------------------

class IsSuperAdmin(permissions.BasePermission):
    """Allows access only to platform super administrators."""
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)


class IsOrganizationMember(permissions.BasePermission):
    """Allows access to any active member of the active organization."""
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.user.is_superuser:
            return True
        return bool(get_active_membership(request, view))


class IsOrgAdmin(permissions.BasePermission):
    """Allows access to Organization Administrators and Platform Super Admins."""
    def has_permission(self, request, view):
        return has_organization_role(request, [MembershipRole.ORG_ADMIN], view)


class IsPropertyManager(permissions.BasePermission):
    """Allows access to Property Managers, Org Admins, and Platform Super Admins."""
    def has_permission(self, request, view):
        return has_organization_role(
            request,
            [MembershipRole.ORG_ADMIN, MembershipRole.PROPERTY_MANAGER],
            view,
        )


class IsFinanceOfficer(permissions.BasePermission):
    """Allows access to Finance Officers, Org Admins, and Platform Super Admins."""
    def has_permission(self, request, view):
        return has_organization_role(
            request,
            [MembershipRole.ORG_ADMIN, MembershipRole.FINANCE_OFFICER],
            view,
        )


class IsEstateOfficer(permissions.BasePermission):
    """Allows access to Estate Officers, Org Admins, and Platform Super Admins."""
    def has_permission(self, request, view):
        return has_organization_role(
            request,
            [MembershipRole.ORG_ADMIN, MembershipRole.ESTATE_OFFICER],
            view,
        )


class IsContractor(permissions.BasePermission):
    """Allows access to Maintenance Contractors and Platform Super Admins."""
    def has_permission(self, request, view):
        return has_organization_role(request, [MembershipRole.CONTRACTOR], view)


class IsPropertyOwner(permissions.BasePermission):
    """Allows access to Property Owners and Platform Super Admins."""
    def has_permission(self, request, view):
        return has_organization_role(request, [MembershipRole.PROPERTY_OWNER], view)


class IsTenant(permissions.BasePermission):
    """Allows access to Tenants / Residents and Platform Super Admins."""
    def has_permission(self, request, view):
        return has_organization_role(request, [MembershipRole.TENANT], view)


# -----------------------------------------------------------------------------
# Portal Permission Classes
# -----------------------------------------------------------------------------

class CanAccessManagementPortal(permissions.BasePermission):
    """
    Permits access to the Management Portal (Port 5173).
    Authorized roles: Super Admin, Org Admin, Property Manager, Finance Officer.
    """
    def has_permission(self, request, view):
        return has_organization_role(
            request,
            [
                MembershipRole.SUPER_ADMIN,
                MembershipRole.ORG_ADMIN,
                MembershipRole.PROPERTY_MANAGER,
                MembershipRole.FINANCE_OFFICER,
            ],
            view,
        )


class CanAccessOperationsPortal(permissions.BasePermission):
    """
    Permits access to the Operations Portal (Port 5174).
    Authorized roles: Super Admin, Org Admin, Estate Officer, Contractor.
    """
    def has_permission(self, request, view):
        return has_organization_role(
            request,
            [
                MembershipRole.SUPER_ADMIN,
                MembershipRole.ORG_ADMIN,
                MembershipRole.ESTATE_OFFICER,
                MembershipRole.CONTRACTOR,
            ],
            view,
        )


class CanAccessResidentPortal(permissions.BasePermission):
    """
    Permits access to the Resident Portal (Port 5175).
    Authorized roles: Super Admin, Tenant.
    """
    def has_permission(self, request, view):
        return has_organization_role(
            request,
            [MembershipRole.SUPER_ADMIN, MembershipRole.TENANT],
            view,
        )


class CanAccessOwnerPortal(permissions.BasePermission):
    """
    Permits access to the Owner Portal.
    Authorized roles: Super Admin, Property Owner.
    """
    def has_permission(self, request, view):
        return has_organization_role(
            request,
            [MembershipRole.SUPER_ADMIN, MembershipRole.PROPERTY_OWNER],
            view,
        )


# -----------------------------------------------------------------------------
# Dynamic Role Permission Factory & Object-Level Helpers
# -----------------------------------------------------------------------------

def require_roles(*roles):
    """
    Factory function returning a DRF BasePermission class for the specified roles.
    Example usage:
        permission_classes = [require_roles(MembershipRole.ORG_ADMIN, MembershipRole.FINANCE_OFFICER)]
    """
    class RolePermission(permissions.BasePermission):
        allowed_roles = list(roles)

        def has_permission(self, request, view):
            return has_organization_role(request, self.allowed_roles, view)

    role_names = "_".join(str(r) for r in roles)
    RolePermission.__name__ = f"RequireRoles_{role_names}"
    return RolePermission


class IsOrgAdminOrReadOnly(permissions.BasePermission):
    """
    Allows read-only access (GET, HEAD, OPTIONS) to any active organization member,
    but restricts write operations (POST, PUT, PATCH, DELETE) to Org Admins and Super Admins.
    """
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.user.is_superuser:
            return True
        if request.method in permissions.SAFE_METHODS:
            return has_organization_role(request, list(MembershipRole.values), view)
        return has_organization_role(request, [MembershipRole.ORG_ADMIN], view)

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
        if request.method in permissions.SAFE_METHODS:
            return True
        return has_organization_role(request, [MembershipRole.ORG_ADMIN], view)
