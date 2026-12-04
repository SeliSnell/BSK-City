import uuid
from datetime import timedelta
from django.utils import timezone
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.core import mail
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from rest_framework.authtoken.models import Token

from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus

from apps.accounts.models import ResidentNotificationPreference
from apps.accounts.models import PortalSessionToken
from apps.accounts.invitations import create_organization_invitation_token

User = get_user_model()


class CustomUserModelTests(TestCase):
    def test_create_user_successful(self):
        """Test creating a standard user with email and password."""
        email = "kwame.mensah@example.com"
        password = "SecurePassword123!"
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name="Kwame",
            last_name="Mensah",
            phone_number="+233241234567",
        )

        self.assertEqual(user.email, email)
        self.assertTrue(user.check_password(password))
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertIsInstance(user.id, uuid.UUID)
        self.assertEqual(user.full_name, "Kwame Mensah")
        self.assertEqual(user.short_name, "Kwame")
        self.assertEqual(str(user), email)

    def test_create_user_normalizes_email(self):
        """Test that email addresses are automatically normalized and lowercased."""
        email = "AMA.OSEI@EXAMPLE.COM"
        user = User.objects.create_user(email=email, password="password123")
        self.assertEqual(user.email, "ama.osei@example.com")

    def test_create_user_missing_email_raises_error(self):
        """Test creating user without email raises ValueError."""
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password="password123")

    def test_create_superuser(self):
        """Test creating a superuser has appropriate flags."""
        email = "admin@bskcity.com"
        user = User.objects.create_superuser(email=email, password="AdminPassword123!")

        self.assertEqual(user.email, email)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_email_verified)


class AuthAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="test.user@bskcity.com",
            password="InitialPassword123!",
            first_name="Kofi",
            last_name="Annan",
            phone_number="+233201234567",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)

    def test_register_user_success(self):
        """Test user registration endpoint with valid data."""
        payload = {
            "email": "new.resident@bskcity.com",
            "password": "ValidPassword123!",
            "password_confirm": "ValidPassword123!",
            "first_name": "Akua",
            "last_name": "Boateng",
            "phone_number": "+233249876543",
            "organization_name": "Akua Property Group",
        }
        response = self.client.post("/api/v1/auth/register/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("token", response.data["data"])
        self.assertEqual(response.data["data"]["user"]["email"], "new.resident@bskcity.com")
        self.assertEqual(response.data["data"]["user"]["first_name"], "Akua")
        organization = Organization.objects.get(name="Akua Property Group")
        membership = OrganizationMembership.objects.get(
            user__email="new.resident@bskcity.com",
            organization=organization,
        )
        self.assertEqual(membership.role, MembershipRole.ORG_ADMIN)
        self.assertTrue(membership.is_default)
        self.assertEqual(membership.status, MembershipStatus.ACTIVE)
        self.assertEqual(
            response.data["data"]["user"]["memberships"][0]["organization_id"],
            str(organization.id),
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {response.data['data']['token']}"
        )
        organization_response = self.client.get("/api/v1/organizations/")
        membership_response = self.client.get(
            "/api/v1/organizations/memberships/me/"
        )
        switch_response = self.client.post(
            "/api/v1/organizations/memberships/switch/",
            {"organization_id": str(organization.id)},
            format="json",
        )
        self.assertEqual(
            organization_response.data["data"]["results"][0]["id"],
            str(organization.id),
        )
        self.assertEqual(
            membership_response.data["data"][0]["role"],
            MembershipRole.ORG_ADMIN,
        )
        self.assertEqual(switch_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            switch_response.data["data"]["organization_id"],
            str(organization.id),
        )

    def test_register_duplicate_email_fails(self):
        """Test registration with existing email returns 400 error."""
        payload = {
            "email": "test.user@bskcity.com",
            "password": "AnotherPassword123!",
            "password_confirm": "AnotherPassword123!",
            "organization_name": "Unused Organization",
        }
        response = self.client.post("/api/v1/auth/register/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data["errors"])

    def test_registration_requires_organization_name_and_creates_no_partial_account(self):
        payload = {
            "email": "new.account@example.com",
            "password": "ValidPassword123!",
            "password_confirm": "ValidPassword123!",
            "first_name": "New",
            "last_name": "Account",
        }
        response = self.client.post("/api/v1/auth/register/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("organization_name", response.data["errors"])
        self.assertFalse(User.objects.filter(email="new.account@example.com").exists())

    def test_existing_account_without_workspace_can_create_one(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.post(
            "/api/v1/organizations/",
            {"name": "Existing User Workspace"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        organization = Organization.objects.get(name="Existing User Workspace")
        membership = OrganizationMembership.objects.get(
            organization=organization,
            user=self.user,
        )
        self.assertEqual(membership.role, MembershipRole.ORG_ADMIN)
        self.assertTrue(membership.is_default)
        switch_response = self.client.post(
            "/api/v1/organizations/memberships/switch/",
            {"organization_id": str(organization.id)},
            format="json",
        )
        self.assertEqual(switch_response.status_code, status.HTTP_200_OK)

    def test_login_success(self):
        """Test login with valid email and password."""
        payload = {
            "email": "test.user@bskcity.com",
            "password": "InitialPassword123!",
        }
        response = self.client.post("/api/v1/auth/login/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["token"], self.token.key)
        self.assertEqual(response.data["data"]["user"]["email"], "test.user@bskcity.com")

    def test_login_ignores_stale_django_session_cookie(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.user)

        response = client.post(
            "/api/v1/auth/login/",
            {
                "email": self.user.email,
                "password": "InitialPassword123!",
                "portal": "management",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_registration_ignores_stale_django_session_cookie(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.post(
            "/api/v1/auth/register/",
            {
                "email": "new.org.admin@example.com",
                "password": "StrongPassword456!",
                "password_confirm": "StrongPassword456!",
                "organization_name": "New Organization",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_portal_logins_create_independent_sessions(self):
        management = self.client.post(
            "/api/v1/auth/login/",
            {
                "email": self.user.email,
                "password": "InitialPassword123!",
                "portal": "management",
            },
            format="json",
        )
        operations = self.client.post(
            "/api/v1/auth/login/",
            {
                "email": self.user.email,
                "password": "InitialPassword123!",
                "portal": "operations",
            },
            format="json",
        )

        self.assertEqual(management.status_code, status.HTTP_200_OK)
        self.assertEqual(operations.status_code, status.HTTP_200_OK)
        management_key = management.data["data"]["token"]
        operations_key = operations.data["data"]["token"]
        self.assertNotEqual(management_key, operations_key)

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {operations_key}")
        logout = self.client.post("/api/v1/auth/logout/")
        self.assertEqual(logout.status_code, status.HTTP_200_OK)
        self.assertTrue(PortalSessionToken.objects.filter(key=management_key).exists())
        self.assertFalse(PortalSessionToken.objects.filter(key=operations_key).exists())

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {management_key}")
        profile = self.client.get("/api/v1/auth/me/")
        self.assertEqual(profile.status_code, status.HTTP_200_OK)

    def test_login_invalid_password(self):
        """Test login with wrong password returns 400."""
        payload = {
            "email": "test.user@bskcity.com",
            "password": "WrongPassword!",
        }
        response = self.client.post("/api/v1/auth/login/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_success(self):
        """Test authenticated logout revokes the auth token."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.post("/api/v1/auth/logout/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Token.objects.filter(user=self.user).exists())

    def test_get_current_user_profile(self):
        """Test retrieving current authenticated user profile."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get("/api/v1/auth/me/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["email"], "test.user@bskcity.com")
        self.assertEqual(response.data["data"]["first_name"], "Kofi")

    def test_update_current_user_profile(self):
        """Test updating profile fields."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        payload = {
            "first_name": "Kofi Junior",
            "phone_number": "+233509998877",
        }
        response = self.client.patch("/api/v1/auth/me/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["first_name"], "Kofi Junior")
        self.assertEqual(response.data["data"]["phone_number"], "+233509998877")

    def test_profile_update_keeps_login_email_read_only(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.patch(
            "/api/v1/auth/me/",
            {
                "email": "changed@example.com",
                "phone_number": "+233509998877",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["email"], "test.user@bskcity.com")
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "test.user@bskcity.com")
        self.assertEqual(self.user.phone_number, "+233509998877")

    def test_notification_preferences_default_to_enabled_and_persist(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get("/api/v1/auth/notification-preferences/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["data"],
            {
                "rent_due": True,
                "tenancy_expiring": True,
                "maintenance_updates": True,
                "announcements": True,
            },
        )
        self.assertTrue(
            ResidentNotificationPreference.objects.filter(user=self.user).exists()
        )

    def test_notification_preferences_update_only_current_user(self):
        other_user = User.objects.create_user(
            email="other.resident@bskcity.com",
            password="AnotherPassword123!",
        )
        other_preferences = ResidentNotificationPreference.objects.create(
            user=other_user,
            rent_due=False,
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        response = self.client.patch(
            "/api/v1/auth/notification-preferences/",
            {
                "rent_due": False,
                "announcements": False,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["data"],
            {
                "rent_due": False,
                "tenancy_expiring": True,
                "maintenance_updates": True,
                "announcements": False,
            },
        )
        other_preferences.refresh_from_db()
        self.assertFalse(other_preferences.rent_due)
        self.assertTrue(other_preferences.announcements)
        self.assertFalse(
            ResidentNotificationPreference.objects.filter(user=self.user)
            .values_list("announcements", flat=True)
            .get()
        )

    def test_notification_preferences_require_authentication(self):
        self.client.credentials()
        response = self.client.get("/api/v1/auth/notification-preferences/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_change_password_success(self):
        """Test password change rotates token and accepts new password."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        payload = {
            "old_password": "InitialPassword123!",
            "new_password": "UpdatedPassword456!",
            "new_password_confirm": "UpdatedPassword456!",
        }
        response = self.client.post("/api/v1/auth/change-password/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("token", response.data["data"])
        self.assertNotEqual(response.data["data"]["token"], self.token.key)
        self.assertFalse(Token.objects.filter(key=self.token.key).exists())
        self.assertTrue(
            Token.objects.filter(key=response.data["data"]["token"], user=self.user).exists()
        )

        # Check new password works
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("UpdatedPassword456!"))

    def test_verify_token_endpoint(self):
        """Test token verification endpoint returns validity and remaining lifetime."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get("/api/v1/auth/token/verify/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["data"]["is_valid"])
        self.assertGreater(response.data["data"]["remaining_seconds"], 0)

    def test_expired_token_is_rejected(self):
        """Test expired token is rejected by ExpiringTokenAuthentication with 401."""
        # Artificially expire the token beyond 30 days
        self.token.created = timezone.now() - timedelta(days=31)
        self.token.save()

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get("/api/v1/auth/me/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        # Token should be deleted from DB upon detecting expiration
        self.assertFalse(Token.objects.filter(key=self.token.key).exists())

    def test_password_hasher_pbkdf2(self):
        """Test that user passwords use PBKDF2 with SHA-256 secure hash."""
        self.assertTrue(self.user.password.startswith("pbkdf2_sha256$"))

    def test_password_reset_request_sends_email(self):
        """Test requesting password reset sends email with valid token link."""
        mail.outbox = []
        payload = {"email": self.user.email}
        response = self.client.post("/api/v1/auth/password-reset/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        sent_email = mail.outbox[0]
        self.assertIn(self.user.email, sent_email.to)
        self.assertIn("Reset Your Password", sent_email.subject)
        self.assertIn("reset-password?uid=", sent_email.body)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        RESIDENT_PORTAL_URL="https://resident.example.test",
    )
    def test_password_reset_link_uses_selected_configured_portal(self):
        mail.outbox = []
        response = self.client.post(
            "/api/v1/auth/password-reset/",
            {
                "email": self.user.email,
                "portal": "resident",
            },
            format="json",
            HTTP_ORIGIN="https://attacker.example",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("https://resident.example.test/reset-password", mail.outbox[0].body)
        self.assertNotIn("attacker.example", mail.outbox[0].body)

    def test_password_reset_nonexistent_email_silent(self):
        """Test requesting password reset with unknown email still returns generic 200 without sending email."""
        mail.outbox = []
        payload = {"email": "unknown.person@example.com"}
        response = self.client.post("/api/v1/auth/password-reset/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_validate_token(self):
        """Test token validation endpoint checks validity of token and uid."""
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)

        # Valid token
        response = self.client.post(
            "/api/v1/auth/password-reset/validate-token/",
            {"uid": uid, "token": token},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["data"]["is_valid"])

        # Invalid token
        bad_response = self.client.post(
            "/api/v1/auth/password-reset/validate-token/",
            {"uid": uid, "token": "invalid-token"},
            format="json",
        )
        self.assertEqual(bad_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_password_reset_confirm_success(self):
        """Test completing password reset sets new password and allows login."""
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        new_password = "BrandNewPassword2026!"

        payload = {
            "uid": uid,
            "token": token,
            "new_password": new_password,
            "new_password_confirm": new_password,
        }
        PortalSessionToken.objects.create(
            user=self.user,
            portal=PortalSessionToken.Portal.RESIDENT,
        )
        response = self.client.post("/api/v1/auth/password-reset/confirm/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify old token was invalidated
        self.assertFalse(Token.objects.filter(user=self.user).exists())
        self.assertFalse(PortalSessionToken.objects.filter(user=self.user).exists())

        # Verify user can log in with new password
        login_response = self.client.post(
            "/api/v1/auth/login/",
            {"email": self.user.email, "password": new_password},
            format="json",
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        self.assertIn("token", login_response.data["data"])


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    OPERATIONS_PORTAL_URL="https://operations.example.test",
    MANAGEMENT_PORTAL_URL="https://management.example.test",
)
class OrganizationInvitationAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = User.objects.create_user(
            email="org-admin@example.com",
            password="SecurePassword123!",
        )
        self.organization = Organization.objects.create(name="Invitation Test Org")
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.admin,
            role=MembershipRole.ORG_ADMIN,
            is_default=True,
        )
        self.token, _ = Token.objects.get_or_create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        mail.outbox = []

    def invite(self, **overrides):
        payload = {
            "email": "field.officer@example.com",
            "role": MembershipRole.ESTATE_OFFICER,
            "first_name": "Field",
            "last_name": "Officer",
        }
        payload.update(overrides)
        return self.client.post(
            f"/api/v1/organizations/{self.organization.id}/members/invite/",
            payload,
            format="json",
        )

    def test_invite_new_staff_member_and_accept_invitation(self):
        invited = self.invite()
        self.assertEqual(invited.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("https://operations.example.test/activate-account", mail.outbox[0].body)

        user = User.objects.get(email="field.officer@example.com")
        membership = OrganizationMembership.objects.get(
            organization=self.organization,
            user=user,
        )
        self.assertFalse(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(membership.status, MembershipStatus.PENDING)

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        membership_uid = urlsafe_base64_encode(force_bytes(membership.pk))
        invitation_token = create_organization_invitation_token(user, membership)
        invitation = {
            "uid": uid,
            "membership": membership_uid,
            "token": invitation_token,
        }
        validation = self.client.post(
            "/api/v1/auth/organization-invitation/validate/",
            invitation,
            format="json",
        )
        self.assertEqual(validation.status_code, status.HTTP_200_OK)
        self.assertTrue(validation.data["data"]["requires_password"])

        self.client.credentials()
        accepted = self.client.post(
            "/api/v1/auth/organization-invitation/accept/",
            {
                **invitation,
                "password": "StrongPassword456!",
                "password_confirm": "StrongPassword456!",
            },
            format="json",
        )
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        self.assertTrue(accepted.data["data"]["token"])
        self.assertEqual(
            accepted.data["data"]["user"]["memberships"][0]["role"],
            MembershipRole.ESTATE_OFFICER,
        )
        user.refresh_from_db()
        membership.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_email_verified)
        self.assertTrue(user.check_password("StrongPassword456!"))
        self.assertEqual(membership.status, MembershipStatus.ACTIVE)

    def test_finance_invitation_uses_management_portal_session(self):
        invited = self.invite(
            email="finance.officer@example.com",
            role=MembershipRole.FINANCE_OFFICER,
        )
        self.assertEqual(invited.status_code, status.HTTP_200_OK)
        self.assertIn("https://management.example.test/accept-invitation", mail.outbox[0].body)

        user = User.objects.get(email="finance.officer@example.com")
        membership = OrganizationMembership.objects.get(
            organization=self.organization,
            user=user,
        )
        invitation = {
            "uid": urlsafe_base64_encode(force_bytes(user.pk)),
            "membership": urlsafe_base64_encode(force_bytes(membership.pk)),
            "token": create_organization_invitation_token(user, membership),
        }
        accepted = APIClient().post(
            "/api/v1/auth/organization-invitation/accept/",
            {
                **invitation,
                "password": "StrongPassword456!",
                "password_confirm": "StrongPassword456!",
            },
            format="json",
        )

        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        self.assertEqual(
            accepted.data["data"]["user"]["memberships"][0]["role"],
            MembershipRole.FINANCE_OFFICER,
        )
        self.assertEqual(
            PortalSessionToken.objects.get(user=user).portal,
            PortalSessionToken.Portal.MANAGEMENT,
        )

    def test_existing_account_accepts_invitation_without_password_reset(self):
        existing = User.objects.create_user(
            email="field.officer@example.com",
            password="ExistingPassword123!",
        )
        invited = self.invite()
        self.assertEqual(invited.status_code, status.HTTP_200_OK)
        membership = OrganizationMembership.objects.get(
            organization=self.organization,
            user=existing,
        )
        invitation = {
            "uid": urlsafe_base64_encode(force_bytes(existing.pk)),
            "membership": urlsafe_base64_encode(force_bytes(membership.pk)),
            "token": create_organization_invitation_token(existing, membership),
        }

        self.client.credentials()
        accepted = self.client.post(
            "/api/v1/auth/organization-invitation/accept/",
            invitation,
            format="json",
        )

        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        existing.refresh_from_db()
        self.assertTrue(existing.check_password("ExistingPassword123!"))
        self.assertEqual(
            PortalSessionToken.objects.get(key=accepted.data["data"]["token"]).portal,
            PortalSessionToken.Portal.OPERATIONS,
        )
