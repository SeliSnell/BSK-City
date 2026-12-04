from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.test.utils import override_settings
from rest_framework import status
from rest_framework.test import APIClient

from apps.organizations.management.commands.seed_test_accounts import (
    PASSWORD_FILE_NAME,
    TEST_ACCOUNTS,
)
from apps.organizations.models import Organization, OrganizationMembership
from apps.tenants.models import Tenant


User = get_user_model()


class SeedTestAccountsCommandTests(TestCase):
    def test_creates_role_accounts_with_local_shared_password_and_supports_rotation(self):
        with TemporaryDirectory() as directory:
            with override_settings(DEBUG=True, BASE_DIR=Path(directory)):
                call_command("seed_demo_data", stdout=StringIO())
                output = StringIO()
                call_command("seed_test_accounts", stdout=output)
                password_file = Path(directory) / PASSWORD_FILE_NAME
                initial_credentials = password_file.read_text(encoding="utf-8")
                password = self.read_password(initial_credentials)

                self.assertEqual(User.objects.count(), len(TEST_ACCOUNTS))
                self.assertEqual(
                    OrganizationMembership.objects.count(),
                    len(TEST_ACCOUNTS),
                )
                self.assertNotIn(password, output.getvalue())

                for account in TEST_ACCOUNTS:
                    user = User.objects.get(email=account["email"])
                    membership = OrganizationMembership.objects.get(user=user)
                    self.assertTrue(user.check_password(password))
                    self.assertTrue(user.is_email_verified)
                    self.assertEqual(membership.role, account["role"])
                    self.assertEqual(membership.status, "ACTIVE")

                platform_admin = User.objects.get(
                    email="platform.admin@bskcity-demo.example.test"
                )
                self.assertTrue(platform_admin.is_superuser)
                self.assertTrue(platform_admin.is_staff)
                tenant_user = User.objects.get(
                    email="tenant@bskcity-demo.example.test"
                )
                tenant = Tenant.objects.get(
                    organization__slug="bsk-city-demo",
                    tenant_reference="BSK-TEN-001",
                )
                self.assertEqual(tenant.user_id, tenant_user.id)

                login_response = APIClient().post(
                    "/api/v1/auth/login/",
                    {
                        "email": "finance.officer@bskcity-demo.example.test",
                        "password": password,
                    },
                    format="json",
                )
                self.assertEqual(login_response.status_code, status.HTTP_200_OK)

                call_command("seed_test_accounts", stdout=StringIO())
                self.assertEqual(
                    self.read_password(password_file.read_text(encoding="utf-8")),
                    password,
                )
                self.assertEqual(User.objects.count(), len(TEST_ACCOUNTS))

                call_command(
                    "seed_test_accounts",
                    "--rotate-password",
                    stdout=StringIO(),
                )
                rotated_password = self.read_password(
                    password_file.read_text(encoding="utf-8")
                )
                self.assertNotEqual(rotated_password, password)
                for account in TEST_ACCOUNTS:
                    user = User.objects.get(email=account["email"])
                    self.assertTrue(user.check_password(rotated_password))

    def test_refuses_to_create_test_accounts_without_debug(self):
        with self.assertRaisesMessage(
            CommandError,
            "Test accounts can only be seeded when DEBUG is enabled.",
        ):
            call_command("seed_test_accounts", stdout=StringIO())

        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Organization.objects.count(), 0)

    @staticmethod
    def read_password(contents):
        for line in contents.splitlines():
            if line.startswith("Shared password: `") and line.endswith("`"):
                return line.removeprefix("Shared password: `").removesuffix("`")
        raise AssertionError("The local credentials file is missing its shared password.")
