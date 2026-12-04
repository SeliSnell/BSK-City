from django.db import models


class MembershipRole(models.TextChoices):
    """
    The 8 standard roles defined across the BSK City Property Management Platform:
    1. SUPER_ADMIN - Platform Super Administrator
    2. ORG_ADMIN - Organization Owner / Administrator
    3. PROPERTY_MANAGER - Property Manager
    4. FINANCE_OFFICER - Finance Officer
    5. ESTATE_OFFICER - Estate Officer
    6. CONTRACTOR - Maintenance Technician / Contractor
    7. PROPERTY_OWNER - Property Owner
    8. TENANT - Tenant / Resident
    """
    SUPER_ADMIN = "SUPER_ADMIN", "Platform Super Administrator"
    ORG_ADMIN = "ORG_ADMIN", "Organization Administrator"
    PROPERTY_MANAGER = "PROPERTY_MANAGER", "Property Manager"
    FINANCE_OFFICER = "FINANCE_OFFICER", "Finance Officer"
    ESTATE_OFFICER = "ESTATE_OFFICER", "Estate Officer"
    CONTRACTOR = "CONTRACTOR", "Maintenance Contractor"
    PROPERTY_OWNER = "PROPERTY_OWNER", "Property Owner"
    TENANT = "TENANT", "Tenant / Resident"


class MembershipStatus(models.TextChoices):
    """Standing of a user's membership within an organization."""
    PENDING = "PENDING", "Pending Invitation"
    ACTIVE = "ACTIVE", "Active"
    SUSPENDED = "SUSPENDED", "Suspended"
    REVOKED = "REVOKED", "Revoked"


PORTAL_MANAGEMENT = "management"
PORTAL_OPERATIONS = "operations"
PORTAL_RESIDENT = "resident"
PORTAL_OWNER = "owner"
PORTAL_PLATFORM = "platform"

# Port mappings matching ARCHITECTURE.md
PORTAL_PORTS = {
    PORTAL_MANAGEMENT: 5173,
    PORTAL_OPERATIONS: 5174,
    PORTAL_RESIDENT: 5175,
    PORTAL_OWNER: 5173,  # Owner portal is part of management or dedicated view
}

# Role to primary target portal and authorized portals
ROLE_PORTAL_MAPPINGS = {
    MembershipRole.SUPER_ADMIN: {
        "primary_portal": PORTAL_MANAGEMENT,
        "authorized_portals": [PORTAL_MANAGEMENT, PORTAL_OPERATIONS, PORTAL_RESIDENT, PORTAL_OWNER, PORTAL_PLATFORM],
    },
    MembershipRole.ORG_ADMIN: {
        "primary_portal": PORTAL_MANAGEMENT,
        "authorized_portals": [PORTAL_MANAGEMENT, PORTAL_OPERATIONS, PORTAL_OWNER],
    },
    MembershipRole.PROPERTY_MANAGER: {
        "primary_portal": PORTAL_MANAGEMENT,
        "authorized_portals": [PORTAL_MANAGEMENT],
    },
    MembershipRole.FINANCE_OFFICER: {
        "primary_portal": PORTAL_MANAGEMENT,
        "authorized_portals": [PORTAL_MANAGEMENT],
    },
    MembershipRole.ESTATE_OFFICER: {
        "primary_portal": PORTAL_OPERATIONS,
        "authorized_portals": [PORTAL_OPERATIONS],
    },
    MembershipRole.CONTRACTOR: {
        "primary_portal": PORTAL_OPERATIONS,
        "authorized_portals": [PORTAL_OPERATIONS],
    },
    MembershipRole.PROPERTY_OWNER: {
        "primary_portal": PORTAL_OWNER,
        "authorized_portals": [PORTAL_OWNER],
    },
    MembershipRole.TENANT: {
        "primary_portal": PORTAL_RESIDENT,
        "authorized_portals": [PORTAL_RESIDENT],
    },
}

ROLE_METADATA = [
    {
        "code": MembershipRole.SUPER_ADMIN,
        "name": "Platform Super Administrator",
        "portal": "Platform / All",
        "primary_port": 5173,
        "description": "Manage the platform, create and manage organizations, manage platform-wide settings.",
        "permissions": {
            "can_manage_organization": True,
            "can_manage_members": True,
            "can_manage_properties": True,
            "can_manage_finances": True,
            "can_manage_operations": True,
            "can_view_reports": True,
        },
    },
    {
        "code": MembershipRole.ORG_ADMIN,
        "name": "Organization Administrator",
        "portal": "Management Portal",
        "primary_port": 5173,
        "description": "Manage organization, invite users, assign roles, manage estates, properties, finances, and reports.",
        "permissions": {
            "can_manage_organization": True,
            "can_manage_members": True,
            "can_manage_properties": True,
            "can_manage_finances": True,
            "can_manage_operations": True,
            "can_view_reports": True,
        },
    },
    {
        "code": MembershipRole.PROPERTY_MANAGER,
        "name": "Property Manager",
        "portal": "Management Portal",
        "primary_port": 5173,
        "description": "Manage assigned estates and properties, tenancy records, tenant applications, and maintenance.",
        "permissions": {
            "can_manage_organization": False,
            "can_manage_members": False,
            "can_manage_properties": True,
            "can_manage_finances": False,
            "can_manage_operations": True,
            "can_view_reports": True,
        },
    },
    {
        "code": MembershipRole.FINANCE_OFFICER,
        "name": "Finance Officer",
        "portal": "Management Portal",
        "primary_port": 5173,
        "description": "View financial records, record payments, allocate payments, issue receipts, and generate financial reports.",
        "permissions": {
            "can_manage_organization": False,
            "can_manage_members": False,
            "can_manage_properties": False,
            "can_manage_finances": True,
            "can_manage_operations": False,
            "can_view_reports": True,
        },
    },
    {
        "code": MembershipRole.ESTATE_OFFICER,
        "name": "Estate Officer",
        "portal": "Operations Portal",
        "primary_port": 5174,
        "description": "Manage assigned operational activities, conduct inspections, handle maintenance requests, and publish announcements.",
        "permissions": {
            "can_manage_organization": False,
            "can_manage_members": False,
            "can_manage_properties": False,
            "can_manage_finances": False,
            "can_manage_operations": True,
            "can_view_reports": False,
        },
    },
    {
        "code": MembershipRole.CONTRACTOR,
        "name": "Maintenance Contractor",
        "portal": "Operations Portal",
        "primary_port": 5174,
        "description": "View assigned work orders, update maintenance status, upload photos, and record materials and labour.",
        "permissions": {
            "can_manage_organization": False,
            "can_manage_members": False,
            "can_manage_properties": False,
            "can_manage_finances": False,
            "can_manage_operations": False,
            "can_view_reports": False,
        },
    },
    {
        "code": MembershipRole.PROPERTY_OWNER,
        "name": "Property Owner",
        "portal": "Owner Portal",
        "primary_port": 5173,
        "description": "View owned properties, authorized financial summaries, property performance, and reports.",
        "permissions": {
            "can_manage_organization": False,
            "can_manage_members": False,
            "can_manage_properties": False,
            "can_manage_finances": False,
            "can_manage_operations": False,
            "can_view_reports": False,
        },
    },
    {
        "code": MembershipRole.TENANT,
        "name": "Tenant / Resident",
        "portal": "Resident Portal",
        "primary_port": 5175,
        "description": "View active tenancy, rent obligations, payments, download receipts, and submit maintenance requests.",
        "permissions": {
            "can_manage_organization": False,
            "can_manage_members": False,
            "can_manage_properties": False,
            "can_manage_finances": False,
            "can_manage_operations": False,
            "can_view_reports": False,
        },
    },
]


def get_role_portal_info(role):
    """Return primary portal, authorized portals, and port for a given role."""
    mapping = ROLE_PORTAL_MAPPINGS.get(role, {
        "primary_portal": PORTAL_MANAGEMENT,
        "authorized_portals": [PORTAL_MANAGEMENT],
    })
    return {
        "primary_portal": mapping["primary_portal"],
        "authorized_portals": mapping["authorized_portals"],
        "port": PORTAL_PORTS.get(mapping["primary_portal"], 5173),
    }

