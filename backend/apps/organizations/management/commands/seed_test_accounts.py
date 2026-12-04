import re
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.tenants.models import Tenant


User = get_user_model()
BSK_ORGANIZATION_SLUG = "bsk-city-demo"
ADOM_ORGANIZATION_SLUG = "adom-property-services-demo"
PASSWORD_FILE_NAME = "TEST-ACCOUNTS.local.md"
PASSWORD_LINE_PATTERN = re.compile(r"^Shared password: `([^`]+)`$", re.MULTILINE)

TEST_ACCOUNTS = (
    {
        "role": MembershipRole.SUPER_ADMIN,
        "email": "platform.admin@bskcity-demo.example.test",
        "first_name": "Platform",
        "last_name": "Administrator",
        "organization_slug": BSK_ORGANIZATION_SLUG,
        "is_superuser": True,
    },
    {
        "role": MembershipRole.ORG_ADMIN,
        "email": "admin@bskcity-demo.example.test",
        "first_name": "BSK",
        "last_name": "Administrator",
        "organization_slug": BSK_ORGANIZATION_SLUG,
    },
    {
        "role": MembershipRole.ORG_ADMIN,
        "email": "admin@adom-property-services-demo.example.test",
        "first_name": "Adom",
        "last_name": "Administrator",
        "organization_slug": ADOM_ORGANIZATION_SLUG,
    },
    {
        "role": MembershipRole.PROPERTY_MANAGER,
        "email": "property.manager@bskcity-demo.example.test",
        "first_name": "Property",
        "last_name": "Manager",
        "organization_slug": BSK_ORGANIZATION_SLUG,
    },
    {
        "role": MembershipRole.FINANCE_OFFICER,
        "email": "finance.officer@bskcity-demo.example.test",
        "first_name": "Finance",
        "last_name": "Officer",
        "organization_slug": BSK_ORGANIZATION_SLUG,
    },
    {
        "role": MembershipRole.ESTATE_OFFICER,
        "email": "estate.officer@bskcity-demo.example.test",
        "first_name": "Estate",
        "last_name": "Officer",
        "organization_slug": BSK_ORGANIZATION_SLUG,
    },
    {
        "role": MembershipRole.CONTRACTOR,
        "email": "contractor@bskcity-demo.example.test",
        "first_name": "Demo",
        "last_name": "Contractor",
        "organization_slug": BSK_ORGANIZATION_SLUG,
    },
    {
        "role": MembershipRole.PROPERTY_OWNER,
        "email": "property.owner@bskcity-demo.example.test",
        "first_name": "Demo",
        "last_name": "Owner",
        "organization_slug": BSK_ORGANIZATION_SLUG,
    },
    {
        "role": MembershipRole.TENANT,
        "email": "tenant@bskcity-demo.example.test",
        "first_name": "Ama",
        "last_name": "Owusu",
        "organization_slug": BSK_ORGANIZATION_SLUG,
        "tenant_reference": "BSK-TEN-001",
    },
)


class Command(BaseCommand):
    help = "Create development-only login accounts for the demo organization roles."

    def add_arguments(self, parser):
        parser.add_argument(
            "--rotate-password",
            action="store_true",
            help="Generate a new shared password for every demo login.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Test accounts can only be seeded when DEBUG is enabled.")

        organizations = {
            organization.slug: organization
            for organization in Organization.objects.filter(
                slug__in={account["organization_slug"] for account in TEST_ACCOUNTS},
                is_active=True,
                is_deleted=False,
            )
        }
        missing_organizations = {
            account["organization_slug"] for account in TEST_ACCOUNTS
        } - organizations.keys()
        if missing_organizations:
            missing = ", ".join(sorted(missing_organizations))
            raise CommandError(
                f"Demo organizations are missing: {missing}. "
                "Run `python manage.py seed_demo_data` first."
            )

        password_file = Path(settings.BASE_DIR) / PASSWORD_FILE_NAME
        password = self.get_password(
            password_file,
            rotate=options["rotate_password"],
        )
        created_users = 0
        created_memberships = 0

        for account in TEST_ACCOUNTS:
            user, created = self.get_or_create_user(account, password)
            created_users += int(created)
            organization = organizations[account["organization_slug"]]
            membership, created = OrganizationMembership.objects.get_or_create(
                organization=organization,
                user=user,
                defaults={
                    "role": account["role"],
                    "status": MembershipStatus.ACTIVE,
                    "is_default": True,
                },
            )
            created_memberships += int(created)
            if not created:
                membership.role = account["role"]
                membership.status = MembershipStatus.ACTIVE
                membership.is_default = True
                membership.save(update_fields=["role", "status", "is_default"])

            tenant_reference = account.get("tenant_reference")
            if tenant_reference:
                tenant = Tenant.objects.get(
                    organization=organization,
                    tenant_reference=tenant_reference,
                )
                if tenant.user_id != user.id:
                    tenant.user = user
                    tenant.save(update_fields=["user"])

        password_file.write_text(
            self.build_credentials_document(password),
            encoding="utf-8",
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Ready: {len(TEST_ACCOUNTS)} test accounts "
                f"({created_users} users and {created_memberships} memberships created)."
            )
        )
        self.stdout.write(
            f"Login emails and the shared password are saved locally in "
            f"backend/{PASSWORD_FILE_NAME}."
        )

    @staticmethod
    def get_or_create_user(account, password):
        user = User.objects.filter(email__iexact=account["email"]).first()
        if user is None:
            if account.get("is_superuser"):
                user = User.objects.create_superuser(
                    email=account["email"],
                    password=password,
                    first_name=account["first_name"],
                    last_name=account["last_name"],
                    is_email_verified=True,
                )
            else:
                user = User.objects.create_user(
                    email=account["email"],
                    password=password,
                    first_name=account["first_name"],
                    last_name=account["last_name"],
                    is_email_verified=True,
                )
            return user, True

        user.first_name = account["first_name"]
        user.last_name = account["last_name"]
        user.is_active = True
        user.is_email_verified = True
        user.is_superuser = bool(account.get("is_superuser"))
        user.is_staff = bool(account.get("is_superuser"))
        user.set_password(password)
        user.save(
            update_fields=[
                "first_name",
                "last_name",
                "is_active",
                "is_email_verified",
                "is_superuser",
                "is_staff",
                "password",
            ]
        )
        return user, False

    @staticmethod
    def get_password(password_file, *, rotate):
        if password_file.exists() and not rotate:
            match = PASSWORD_LINE_PATTERN.search(
                password_file.read_text(encoding="utf-8")
            )
            if not match:
                raise CommandError(
                    f"{password_file} exists but has no valid shared-password entry. "
                    "Move it aside or rerun with --rotate-password."
                )
            return match.group(1)
        return secrets.token_urlsafe(24)

    @staticmethod
    def build_credentials_document(password):
        account_lines = [
            f"| {account['role'].replace('_', ' ').title()} "
            f"| `{account['email']}` "
            f"| {account['organization_slug']} |"
            for account in TEST_ACCOUNTS
        ]
        return "\n".join(
            [
                "# Local development test credentials",
                "",
                "> Development-only accounts. Never use these credentials in production.",
                "",
                f"Shared password: `{password}`",
                "",
                "| Role | Login email | Organization |",
                "|---|---|---|",
                *account_lines,
                "",
                "Run `python manage.py seed_test_accounts --rotate-password` to generate "
                "a replacement shared password.",
                "",
            ]
        )
