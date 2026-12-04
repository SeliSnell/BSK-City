import uuid
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from .models import (
    Organization,
    OrganizationMembership,
    MembershipRole,
    MembershipStatus,
    OrganizationType,
    SubscriptionStatus,
)

User = get_user_model()


class OrganizationModelTests(TestCase):
    def test_create_organization_defaults(self):
        """Test creating an organization with minimum required fields and check defaults."""
        org = Organization.objects.create(name="BSK City Holdings")

        self.assertEqual(org.name, "BSK City Holdings")
        self.assertEqual(org.slug, "bsk-city-holdings")
        self.assertEqual(org.organization_type, OrganizationType.PROPERTY_DEVELOPER)
        self.assertEqual(org.country, "Ghana")
        self.assertEqual(org.currency, "GHS")
        self.assertEqual(org.timezone, "Africa/Accra")
        self.assertEqual(org.subscription_status, SubscriptionStatus.ACTIVE)
        self.assertTrue(org.is_active)
        self.assertFalse(org.is_deleted)
        self.assertIsNone(org.deleted_at)
        self.assertIsInstance(org.id, uuid.UUID)
        self.assertEqual(str(org), "BSK City Holdings")

    def test_auto_slug_generation(self):
        """Test auto-slug generation from organization name."""
        org = Organization.objects.create(name="East Legon Properties Ltd")
        self.assertEqual(org.slug, "east-legon-properties-ltd")

    def test_auto_slug_collision_resolution(self):
        """Test that duplicate names generate unique slugs with incremental suffix."""
        org1 = Organization.objects.create(name="Cantonments Real Estate")
        org2 = Organization.objects.create(name="Cantonments Real Estate")
        org3 = Organization.objects.create(name="Cantonments Real Estate")

        self.assertEqual(org1.slug, "cantonments-real-estate")
        self.assertEqual(org2.slug, "cantonments-real-estate-1")
        self.assertEqual(org3.slug, "cantonments-real-estate-2")

    def test_explicit_slug_preserved(self):
        """Test that explicitly provided slug is kept."""
        org = Organization.objects.create(name="BSK City Development", slug="bsk-city")
        self.assertEqual(org.slug, "bsk-city")

    def test_soft_delete_and_restore(self):
        """Test soft-deletion hides record from standard manager and restore brings it back."""
        org = Organization.objects.create(name="Airport Hills Management")
        org_id = org.id

        # Perform soft delete
        org.delete()

        # Should not appear in standard queryset
        self.assertFalse(Organization.objects.filter(id=org_id).exists())

        # Should appear in all_objects manager marked as deleted
        deleted_org = Organization.all_objects.get(id=org_id)
        self.assertTrue(deleted_org.is_deleted)
        self.assertIsNotNone(deleted_org.deleted_at)

        # Restore
        deleted_org.restore()
        self.assertTrue(Organization.objects.filter(id=org_id).exists())
        restored = Organization.objects.get(id=org_id)
        self.assertFalse(restored.is_deleted)
        self.assertIsNone(restored.deleted_at)

    def test_currency_normalization(self):
        """Test that currency code is stripped and uppercased."""
        org = Organization.objects.create(name="Tema Logistics Park", currency="ghs ")
        self.assertEqual(org.currency, "GHS")


class OrganizationAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="manager@bskcity.com",
            password="SecurePassword123!",
            first_name="Kwame",
            last_name="Asante",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)

        self.superuser = User.objects.create_superuser(
            email="admin@bskcity.com",
            password="AdminPassword123!",
        )
        self.admin_token, _ = Token.objects.get_or_create(user=self.superuser)

        self.org1 = Organization.objects.create(
            name="BSK City Development",
            slug="bsk-city",
            organization_type=OrganizationType.PROPERTY_DEVELOPER,
            email="info@bskcity.com",
            phone="+233241112233",
            address="Airport Residential Area, Accra",
            currency="GHS",
            timezone="Africa/Accra",
        )
        self.org2 = Organization.objects.create(
            name="Premier Facility Management",
            slug="premier-fac-mgmt",
            organization_type=OrganizationType.PROPERTY_MANAGEMENT_COMPANY,
            email="contact@premierfm.com",
            phone="+233202223344",
            currency="USD",
            timezone="Africa/Accra",
        )

        # Grant self.user ORG_ADMIN membership in both organizations
        OrganizationMembership.objects.create(
            organization=self.org1,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            is_default=True,
        )
        OrganizationMembership.objects.create(
            organization=self.org2,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
        )

    def test_list_organizations_unauthenticated(self):
        """Test unauthenticated user cannot access organizations endpoint."""
        response = self.client.get("/api/v1/organizations/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_organizations_authenticated(self):
        """Test authenticated user can list organizations in standard envelope."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get("/api/v1/organizations/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Records retrieved successfully")
        self.assertIn("results", response.data["data"])
        self.assertGreaterEqual(response.data["data"]["count"], 2)

    def test_create_organization_success(self):
        """Test creating an organization via API returns 201 with standard envelope."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        payload = {
            "name": "Osu Ridge Properties",
            "organization_type": "PROPERTY_MANAGEMENT_COMPANY",
            "email": "ops@osuridge.com",
            "phone": "+233273334455",
            "address": "Ring Road Central, Osu, Accra",
            "country": "Ghana",
            "currency": "GHS",
            "timezone": "Africa/Accra",
        }
        response = self.client.post("/api/v1/organizations/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["message"], "Organization created successfully.")
        self.assertEqual(response.data["data"]["name"], "Osu Ridge Properties")
        self.assertEqual(response.data["data"]["slug"], "osu-ridge-properties")
        self.assertEqual(response.data["data"]["currency"], "GHS")
        self.assertIsNotNone(response.data["data"]["id"])

    def test_create_organization_missing_name_fails(self):
        """Test creating organization with missing name returns 400."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        payload = {
            "name": "",
            "currency": "GHS",
        }
        response = self.client.post("/api/v1/organizations/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data["errors"])

    def test_create_organization_invalid_timezone_fails(self):
        """Test invalid timezone returns 400 validation error."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        payload = {
            "name": "Labone Estates",
            "timezone": "Invalid/Timezone_Name",
        }
        response = self.client.post("/api/v1/organizations/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("timezone", response.data["errors"])

    def test_create_organization_invalid_currency_fails(self):
        """Test invalid currency code returns 400 validation error."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        payload = {
            "name": "Cantonments Heights",
            "currency": "GHSCEDI123",
        }
        response = self.client.post("/api/v1/organizations/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("currency", response.data["errors"])

    def test_retrieve_organization_by_uuid(self):
        """Test retrieving organization by UUID returns 200."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get(f"/api/v1/organizations/{self.org1.id}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Organization retrieved successfully.")
        self.assertEqual(response.data["data"]["id"], str(self.org1.id))
        self.assertEqual(response.data["data"]["name"], "BSK City Development")

    def test_retrieve_organization_by_slug(self):
        """Test retrieving organization by slug returns 200."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get(f"/api/v1/organizations/{self.org1.slug}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["slug"], "bsk-city")
        self.assertEqual(response.data["data"]["name"], "BSK City Development")

    def test_retrieve_nonexistent_returns_404(self):
        """Test retrieving non-existent organization returns 404 with error envelope."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get("/api/v1/organizations/non-existent-slug-xyz/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIsNone(response.data["data"])

    def test_update_organization_full(self):
        """Test PUT full update on organization."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        payload = {
            "name": "BSK City International Development",
            "slug": "bsk-city-intl",
            "organization_type": "PROPERTY_DEVELOPER",
            "email": "management@bskcity.com",
            "phone": "+233249998877",
            "address": "BSK Tower, Airport City, Accra",
            "country": "Ghana",
            "currency": "GHS",
            "timezone": "Africa/Accra",
            "subscription_status": "ACTIVE",
            "is_active": True,
        }
        response = self.client.put(f"/api/v1/organizations/{self.org1.id}/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Organization updated successfully.")
        self.assertEqual(response.data["data"]["name"], "BSK City International Development")
        self.assertEqual(response.data["data"]["slug"], "bsk-city-intl")

    def test_update_organization_partial(self):
        """Test PATCH partial update on organization."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        payload = {
            "phone": "+233501239876",
            "currency": "EUR",
        }
        response = self.client.patch(f"/api/v1/organizations/{self.org1.slug}/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["phone"], "+233501239876")
        self.assertEqual(response.data["data"]["currency"], "EUR")

    def test_delete_organization_soft_deletes(self):
        """Test DELETE soft deletes the organization."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.delete(f"/api/v1/organizations/{self.org2.id}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Organization deleted successfully.")

        # Confirm soft-deleted from active list
        self.assertFalse(Organization.objects.filter(id=self.org2.id).exists())
        self.assertTrue(Organization.all_objects.filter(id=self.org2.id, is_deleted=True).exists())

    def test_filter_organizations_by_type(self):
        """Test filtering organizations by organization_type."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get(
            "/api/v1/organizations/?organization_type=PROPERTY_MANAGEMENT_COMPANY"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["data"]["results"]
        self.assertTrue(all(r["organization_type"] == "PROPERTY_MANAGEMENT_COMPANY" for r in results))

    def test_search_organizations(self):
        """Test searching organizations by name."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get("/api/v1/organizations/?search=Premier")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["data"]["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Premier Facility Management")


class OrganizationMembershipModelTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="BSK City Development")
        self.user = User.objects.create_user(
            email="kofi.mensah@example.com",
            password="SecurePassword123!",
            first_name="Kofi",
            last_name="Mensah",
        )

    def test_create_membership_defaults(self):
        """Test creating a membership with defaults."""
        membership = OrganizationMembership.objects.create(
            organization=self.org,
            user=self.user,
        )

        self.assertEqual(membership.organization, self.org)
        self.assertEqual(membership.user, self.user)
        self.assertEqual(membership.role, MembershipRole.ORG_ADMIN)
        self.assertEqual(membership.status, MembershipStatus.ACTIVE)
        self.assertFalse(membership.is_default)
        self.assertFalse(membership.is_deleted)
        self.assertIsNotNone(membership.joined_at)
        self.assertIsInstance(membership.id, uuid.UUID)

    def test_roles_and_status_assignment(self):
        """Test assigning specific role and status."""
        membership = OrganizationMembership.objects.create(
            organization=self.org,
            user=self.user,
            role=MembershipRole.PROPERTY_MANAGER,
            status=MembershipStatus.PENDING,
        )
        self.assertEqual(membership.role, MembershipRole.PROPERTY_MANAGER)
        self.assertEqual(membership.status, MembershipStatus.PENDING)

    def test_unique_active_membership_constraint(self):
        """Test that duplicate active membership for same user & org raises IntegrityError."""
        OrganizationMembership.objects.create(
            organization=self.org,
            user=self.user,
        )
        with self.assertRaises(IntegrityError):
            OrganizationMembership.objects.create(
                organization=self.org,
                user=self.user,
            )

    def test_multiple_org_memberships_for_single_user(self):
        """Test a user can belong to multiple distinct organizations."""
        org2 = Organization.objects.create(name="Tema Logistics")
        m1 = OrganizationMembership.objects.create(
            organization=self.org,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
        )
        m2 = OrganizationMembership.objects.create(
            organization=org2,
            user=self.user,
            role=MembershipRole.PROPERTY_MANAGER,
        )

        self.assertEqual(self.user.memberships.count(), 2)
        self.assertIn(m1, self.user.memberships.all())
        self.assertIn(m2, self.user.memberships.all())

    def test_is_default_single_per_user(self):
        """Test setting is_default=True on a second membership unsets the first."""
        org2 = Organization.objects.create(name="Spintex Warehouse Hub")
        m1 = OrganizationMembership.objects.create(
            organization=self.org,
            user=self.user,
            is_default=True,
        )
        self.assertTrue(m1.is_default)

        # Create second membership with is_default=True
        m2 = OrganizationMembership.objects.create(
            organization=org2,
            user=self.user,
            is_default=True,
        )

        m1.refresh_from_db()
        m2.refresh_from_db()

        self.assertFalse(m1.is_default)
        self.assertTrue(m2.is_default)

    def test_is_active_member_property(self):
        """Test is_active_member property with active, suspended, and soft-deleted states."""
        membership = OrganizationMembership.objects.create(
            organization=self.org,
            user=self.user,
            status=MembershipStatus.ACTIVE,
        )
        self.assertTrue(membership.is_active_member)

        # Suspended
        membership.status = MembershipStatus.SUSPENDED
        membership.save()
        self.assertFalse(membership.is_active_member)

        # Restored to active
        membership.status = MembershipStatus.ACTIVE
        membership.save()
        self.assertTrue(membership.is_active_member)

        # Soft deleted
        membership.delete()
        self.assertFalse(membership.is_active_member)

    def test_str_representation(self):
        """Test string representation of membership."""
        membership = OrganizationMembership.objects.create(
            organization=self.org,
            user=self.user,
            role=MembershipRole.PROPERTY_MANAGER,
        )
        self.assertEqual(
            str(membership),
            f"kofi.mensah@example.com - BSK City Development (Property Manager)",
        )


class OrganizationMembershipAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.org = Organization.objects.create(
            name="BSK City Development",
            slug="bsk-city",
        )
        self.admin_user = User.objects.create_user(
            email="orgadmin@bskcity.com",
            password="AdminPassword123!",
            first_name="Admin",
            last_name="BSK",
        )
        self.admin_token, _ = Token.objects.get_or_create(user=self.admin_user)
        self.admin_membership = OrganizationMembership.objects.create(
            organization=self.org,
            user=self.admin_user,
            role=MembershipRole.ORG_ADMIN,
            is_default=True,
        )

        self.test_user = User.objects.create_user(
            email="manager.kwame@bskcity.com",
            password="Password123!",
            first_name="Kwame",
            last_name="Boateng",
        )
        self.test_token, _ = Token.objects.get_or_create(user=self.test_user)

    def test_list_org_members_api(self):
        """Test GET /api/v1/organizations/{lookup}/members/ returns members list."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        response = self.client.get(f"/api/v1/organizations/{self.org.slug}/members/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Organization members retrieved successfully.")
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["user_email"], "orgadmin@bskcity.com")
        self.assertEqual(response.data["data"][0]["role"], MembershipRole.ORG_ADMIN)

    def test_add_org_member_via_email(self):
        """Test POST /api/v1/organizations/{lookup}/members/ adds member by email."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        payload = {
            "email": "manager.kwame@bskcity.com",
            "role": "PROPERTY_MANAGER",
            "status": "ACTIVE",
            "is_default": False,
        }
        response = self.client.post(
            f"/api/v1/organizations/{self.org.slug}/members/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["message"], "Member added to organization successfully.")
        self.assertEqual(response.data["data"]["user_email"], "manager.kwame@bskcity.com")
        self.assertEqual(response.data["data"]["role"], "PROPERTY_MANAGER")
        self.assertEqual(response.data["data"]["status"], "ACTIVE")

    def test_add_org_member_via_user_id(self):
        """Test POST /api/v1/organizations/{lookup}/members/ adds member by user_id."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        payload = {
            "user_id": str(self.test_user.id),
            "role": "FINANCE_OFFICER",
        }
        response = self.client.post(
            f"/api/v1/organizations/{self.org.id}/members/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["user_email"], "manager.kwame@bskcity.com")
        self.assertEqual(response.data["data"]["role"], "FINANCE_OFFICER")

    def test_add_org_member_duplicate_fails(self):
        """Test adding user who is already a member returns 400 validation error."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        payload = {
            "email": "orgadmin@bskcity.com",
            "role": "PROPERTY_MANAGER",
        }
        response = self.client.post(
            f"/api/v1/organizations/{self.org.slug}/members/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data["errors"])

    def test_add_org_member_nonexistent_email_fails(self):
        """Test adding unregistered email returns 400."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        payload = {
            "email": "unregistered.person@example.com",
            "role": "PROPERTY_MANAGER",
        }
        response = self.client.post(
            f"/api/v1/organizations/{self.org.slug}/members/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data["errors"])

    def test_get_membership_detail(self):
        """Test GET /api/v1/organizations/memberships/{id}/ returns membership detail."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        response = self.client.get(
            f"/api/v1/organizations/memberships/{self.admin_membership.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["id"], str(self.admin_membership.id))
        self.assertEqual(response.data["data"]["user_email"], "orgadmin@bskcity.com")

    def test_update_membership_role_and_status(self):
        """Test PATCH /api/v1/organizations/memberships/{id}/ updates role and status."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        payload = {
            "role": "ESTATE_OFFICER",
            "status": "SUSPENDED",
        }
        response = self.client.patch(
            f"/api/v1/organizations/memberships/{self.admin_membership.id}/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["role"], "ESTATE_OFFICER")
        self.assertEqual(response.data["data"]["status"], "SUSPENDED")

    def test_delete_membership_soft_deletes(self):
        """Test DELETE /api/v1/organizations/memberships/{id}/ soft deletes membership."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        response = self.client.delete(
            f"/api/v1/organizations/memberships/{self.admin_membership.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Membership removed successfully.")

        self.assertFalse(
            OrganizationMembership.objects.filter(id=self.admin_membership.id).exists()
        )
        self.assertTrue(
            OrganizationMembership.all_objects.filter(
                id=self.admin_membership.id, is_deleted=True
            ).exists()
        )

    def test_current_user_memberships_me_endpoint(self):
        """Test GET /api/v1/organizations/memberships/me/ returns current user's active memberships."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        response = self.client.get("/api/v1/organizations/memberships/me/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["message"], "Current user memberships retrieved successfully."
        )
        self.assertEqual(len(response.data["data"]), 1)
        self.assertEqual(response.data["data"][0]["organization_name"], "BSK City Development")

    def test_user_profile_contains_memberships(self):
        """Test GET /api/v1/auth/me/ includes user's active organization memberships."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        response = self.client.get("/api/v1/auth/me/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("memberships", response.data["data"])
        self.assertEqual(len(response.data["data"]["memberships"]), 1)
        self.assertEqual(
            response.data["data"]["memberships"][0]["organization_name"],
            "BSK City Development",
        )
        self.assertEqual(
            response.data["data"]["memberships"][0]["role"],
            MembershipRole.ORG_ADMIN,
        )


class RoleAndPermissionSystemTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.org = Organization.objects.create(
            name="BSK City Development",
            slug="bsk-city",
        )
        self.org2 = Organization.objects.create(
            name="Second Real Estate Ltd",
            slug="second-real-estate",
        )

        # Users for different roles
        self.admin_user = User.objects.create_user(
            email="admin@bskcity.com", password="Password123!", first_name="Org", last_name="Admin"
        )
        self.manager_user = User.objects.create_user(
            email="manager@bskcity.com", password="Password123!", first_name="Property", last_name="Manager"
        )
        self.finance_user = User.objects.create_user(
            email="finance@bskcity.com", password="Password123!", first_name="Finance", last_name="Officer"
        )
        self.estate_user = User.objects.create_user(
            email="estate@bskcity.com", password="Password123!", first_name="Estate", last_name="Officer"
        )
        self.contractor_user = User.objects.create_user(
            email="contractor@bskcity.com", password="Password123!", first_name="Contractor", last_name="Tech"
        )
        self.owner_user = User.objects.create_user(
            email="owner@bskcity.com", password="Password123!", first_name="Property", last_name="Owner"
        )
        self.tenant_user = User.objects.create_user(
            email="tenant@bskcity.com", password="Password123!", first_name="Resident", last_name="Tenant"
        )
        self.superuser = User.objects.create_superuser(
            email="superuser@bskcity.com", password="SuperPassword123!"
        )

        # Create memberships in self.org
        OrganizationMembership.objects.create(
            organization=self.org, user=self.admin_user, role=MembershipRole.ORG_ADMIN, is_default=True
        )
        OrganizationMembership.objects.create(
            organization=self.org, user=self.manager_user, role=MembershipRole.PROPERTY_MANAGER, is_default=True
        )
        OrganizationMembership.objects.create(
            organization=self.org, user=self.finance_user, role=MembershipRole.FINANCE_OFFICER, is_default=True
        )
        OrganizationMembership.objects.create(
            organization=self.org, user=self.estate_user, role=MembershipRole.ESTATE_OFFICER, is_default=True
        )
        OrganizationMembership.objects.create(
            organization=self.org, user=self.contractor_user, role=MembershipRole.CONTRACTOR, is_default=True
        )
        OrganizationMembership.objects.create(
            organization=self.org, user=self.owner_user, role=MembershipRole.PROPERTY_OWNER, is_default=True
        )
        OrganizationMembership.objects.create(
            organization=self.org, user=self.tenant_user, role=MembershipRole.TENANT, is_default=True
        )

        # Generate tokens
        self.admin_token, _ = Token.objects.get_or_create(user=self.admin_user)
        self.manager_token, _ = Token.objects.get_or_create(user=self.manager_user)
        self.tenant_token, _ = Token.objects.get_or_create(user=self.tenant_user)

    def test_all_8_roles_defined_in_metadata(self):
        """Verify all 8 platform roles exist with expected structure."""
        from apps.organizations.roles import ROLE_METADATA, MembershipRole
        codes = [item["code"] for item in ROLE_METADATA]
        expected_roles = [
            MembershipRole.SUPER_ADMIN,
            MembershipRole.ORG_ADMIN,
            MembershipRole.PROPERTY_MANAGER,
            MembershipRole.FINANCE_OFFICER,
            MembershipRole.ESTATE_OFFICER,
            MembershipRole.CONTRACTOR,
            MembershipRole.PROPERTY_OWNER,
            MembershipRole.TENANT,
        ]
        self.assertEqual(len(codes), 8)
        for role in expected_roles:
            self.assertIn(role, codes)

    def test_roles_api_endpoint(self):
        """Test GET /api/v1/organizations/roles/ returns all 8 roles."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        response = self.client.get("/api/v1/organizations/roles/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Platform roles retrieved successfully.")
        self.assertEqual(len(response.data["data"]), 8)

    def test_role_portal_info_mappings(self):
        """Test get_role_portal_info correctly routes roles to their respective portals."""
        from apps.organizations.roles import (
            get_role_portal_info,
            PORTAL_MANAGEMENT,
            PORTAL_OPERATIONS,
            PORTAL_RESIDENT,
            PORTAL_OWNER,
        )
        # Management Portal (Port 5173)
        admin_info = get_role_portal_info(MembershipRole.ORG_ADMIN)
        self.assertEqual(admin_info["primary_portal"], PORTAL_MANAGEMENT)
        self.assertEqual(admin_info["port"], 5173)

        manager_info = get_role_portal_info(MembershipRole.PROPERTY_MANAGER)
        self.assertEqual(manager_info["primary_portal"], PORTAL_MANAGEMENT)
        self.assertEqual(manager_info["port"], 5173)

        finance_info = get_role_portal_info(MembershipRole.FINANCE_OFFICER)
        self.assertEqual(finance_info["primary_portal"], PORTAL_MANAGEMENT)
        self.assertEqual(finance_info["port"], 5173)

        # Operations Portal (Port 5174)
        estate_info = get_role_portal_info(MembershipRole.ESTATE_OFFICER)
        self.assertEqual(estate_info["primary_portal"], PORTAL_OPERATIONS)
        self.assertEqual(estate_info["port"], 5174)

        contractor_info = get_role_portal_info(MembershipRole.CONTRACTOR)
        self.assertEqual(contractor_info["primary_portal"], PORTAL_OPERATIONS)
        self.assertEqual(contractor_info["port"], 5174)

        # Resident Portal (Port 5175)
        tenant_info = get_role_portal_info(MembershipRole.TENANT)
        self.assertEqual(tenant_info["primary_portal"], PORTAL_RESIDENT)
        self.assertEqual(tenant_info["port"], 5175)

        # Owner Portal
        owner_info = get_role_portal_info(MembershipRole.PROPERTY_OWNER)
        self.assertEqual(owner_info["primary_portal"], PORTAL_OWNER)

    def test_permission_classes_direct_evaluation(self):
        """Test permission classes directly against requests for each role."""
        from rest_framework.test import APIRequestFactory
        from common.permissions import (
            IsSuperAdmin,
            IsOrganizationMember,
            IsOrgAdmin,
            IsPropertyManager,
            IsFinanceOfficer,
            IsEstateOfficer,
            IsContractor,
            IsPropertyOwner,
            IsTenant,
            CanAccessManagementPortal,
            CanAccessOperationsPortal,
            CanAccessResidentPortal,
            CanAccessOwnerPortal,
            require_roles,
        )
        factory = APIRequestFactory()

        def create_req(user):
            req = factory.get(f"/api/v1/organizations/{self.org.id}/")
            req.user = user
            req.headers = {"X-Organization-ID": str(self.org.id)}
            return req

        # Superadmin
        self.assertTrue(IsSuperAdmin().has_permission(create_req(self.superuser), None))
        self.assertFalse(IsSuperAdmin().has_permission(create_req(self.admin_user), None))

        # Organization Member
        self.assertTrue(IsOrganizationMember().has_permission(create_req(self.admin_user), None))
        self.assertTrue(IsOrganizationMember().has_permission(create_req(self.tenant_user), None))

        # Org Admin
        self.assertTrue(IsOrgAdmin().has_permission(create_req(self.admin_user), None))
        self.assertTrue(IsOrgAdmin().has_permission(create_req(self.superuser), None))
        self.assertFalse(IsOrgAdmin().has_permission(create_req(self.manager_user), None))
        self.assertFalse(IsOrgAdmin().has_permission(create_req(self.tenant_user), None))

        # Property Manager
        self.assertTrue(IsPropertyManager().has_permission(create_req(self.admin_user), None))
        self.assertTrue(IsPropertyManager().has_permission(create_req(self.manager_user), None))
        self.assertFalse(IsPropertyManager().has_permission(create_req(self.finance_user), None))
        self.assertFalse(IsPropertyManager().has_permission(create_req(self.tenant_user), None))

        # Finance Officer
        self.assertTrue(IsFinanceOfficer().has_permission(create_req(self.admin_user), None))
        self.assertTrue(IsFinanceOfficer().has_permission(create_req(self.finance_user), None))
        self.assertFalse(IsFinanceOfficer().has_permission(create_req(self.estate_user), None))

        # Estate Officer
        self.assertTrue(IsEstateOfficer().has_permission(create_req(self.estate_user), None))
        self.assertFalse(IsEstateOfficer().has_permission(create_req(self.tenant_user), None))

        # Contractor
        self.assertTrue(IsContractor().has_permission(create_req(self.contractor_user), None))
        self.assertFalse(IsContractor().has_permission(create_req(self.tenant_user), None))

        # Property Owner
        self.assertTrue(IsPropertyOwner().has_permission(create_req(self.owner_user), None))
        self.assertFalse(IsPropertyOwner().has_permission(create_req(self.tenant_user), None))

        # Tenant
        self.assertTrue(IsTenant().has_permission(create_req(self.tenant_user), None))
        self.assertFalse(IsTenant().has_permission(create_req(self.manager_user), None))

        # Portal permissions
        # Management Portal (Admin, Property Manager, Finance Officer)
        self.assertTrue(CanAccessManagementPortal().has_permission(create_req(self.admin_user), None))
        self.assertTrue(CanAccessManagementPortal().has_permission(create_req(self.manager_user), None))
        self.assertTrue(CanAccessManagementPortal().has_permission(create_req(self.finance_user), None))
        self.assertFalse(CanAccessManagementPortal().has_permission(create_req(self.tenant_user), None))
        self.assertFalse(CanAccessManagementPortal().has_permission(create_req(self.contractor_user), None))

        # Operations Portal (Admin, Estate Officer, Contractor)
        self.assertTrue(CanAccessOperationsPortal().has_permission(create_req(self.estate_user), None))
        self.assertTrue(CanAccessOperationsPortal().has_permission(create_req(self.contractor_user), None))
        self.assertFalse(CanAccessOperationsPortal().has_permission(create_req(self.tenant_user), None))

        # Resident Portal (Tenant)
        self.assertTrue(CanAccessResidentPortal().has_permission(create_req(self.tenant_user), None))
        self.assertFalse(CanAccessResidentPortal().has_permission(create_req(self.manager_user), None))

        # Dynamic require_roles factory
        custom_perm = require_roles(MembershipRole.FINANCE_OFFICER, MembershipRole.ESTATE_OFFICER)()
        self.assertTrue(custom_perm.has_permission(create_req(self.finance_user), None))
        self.assertTrue(custom_perm.has_permission(create_req(self.estate_user), None))
        self.assertFalse(custom_perm.has_permission(create_req(self.tenant_user), None))

    def test_header_active_organization_identification(self):
        """Test active organization can be passed via X-Organization-ID or X-Org-ID headers."""
        from rest_framework.test import APIRequestFactory
        from common.permissions import get_active_organization_id, get_active_membership

        factory = APIRequestFactory()

        # X-Organization-ID
        req1 = factory.get("/api/v1/health/")
        req1.user = self.admin_user
        req1.headers = {"X-Organization-ID": str(self.org.id)}
        self.assertEqual(get_active_organization_id(req1), str(self.org.id))
        self.assertIsNotNone(get_active_membership(req1))

        # X-Org-ID
        req2 = factory.get("/api/v1/health/")
        req2.user = self.admin_user
        req2.headers = {"X-Org-ID": str(self.org.id)}
        self.assertEqual(get_active_organization_id(req2), str(self.org.id))

    def test_non_admin_cannot_add_member_to_organization(self):
        """Test non-admin (e.g. Property Manager or Tenant) gets 403 trying to add a member."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.manager_token.key}")
        new_user = User.objects.create_user(email="newguy@example.com", password="Password123!")

        payload = {
            "email": "newguy@example.com",
            "role": "ESTATE_OFFICER",
        }
        response = self.client.post(
            f"/api/v1/organizations/{self.org.slug}/members/",
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data["message"],
            "You do not have permission to add members to this organization.",
        )

    def test_non_admin_cannot_delete_organization(self):
        """Test non-admin gets 403 trying to delete an organization."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.manager_token.key}")
        response = self.client.delete(f"/api/v1/organizations/{self.org.slug}/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data["message"],
            "You do not have permission to delete this organization.",
        )

    def test_creator_automatically_assigned_org_admin(self):
        """Test creating an organization via API automatically grants creator ORG_ADMIN role."""
        creator = User.objects.create_user(
            email="developer.ama@example.com", password="Password123!"
        )
        creator_token, _ = Token.objects.get_or_create(user=creator)

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {creator_token.key}")
        payload = {
            "name": "Ama Heights Development",
            "currency": "GHS",
        }
        response = self.client.post("/api/v1/organizations/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        new_org_id = response.data["data"]["id"]

        # Check membership
        membership = OrganizationMembership.objects.filter(
            organization_id=new_org_id,
            user=creator,
        ).first()
        self.assertIsNotNone(membership)
        self.assertEqual(membership.role, MembershipRole.ORG_ADMIN)
        self.assertTrue(membership.is_default)


class OrganizationIsolationAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="member@example.com",
            password="test-password-123",
        )
        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="test-password-123",
        )
        self.superuser = User.objects.create_superuser(
            email="root@example.com",
            password="test-password-123",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)
        self.superuser_token, _ = Token.objects.get_or_create(user=self.superuser)

        self.org1 = Organization.objects.create(name="Member Organization")
        self.org2 = Organization.objects.create(name="Second Member Organization")
        self.org3 = Organization.objects.create(name="Unrelated Organization")

        self.org1_membership = OrganizationMembership.objects.create(
            organization=self.org1,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            is_default=True,
        )
        self.org2_membership = OrganizationMembership.objects.create(
            organization=self.org2,
            user=self.user,
            role=MembershipRole.PROPERTY_MANAGER,
        )
        self.unrelated_membership = OrganizationMembership.objects.create(
            organization=self.org3,
            user=self.other_user,
            role=MembershipRole.ORG_ADMIN,
        )

    def test_organization_list_only_includes_active_memberships(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        response = self.client.get("/api/v1/organizations/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item["id"] for item in response.data["data"]["results"]}
        self.assertEqual(returned_ids, {str(self.org1.id), str(self.org2.id)})

    def test_organization_detail_cannot_be_accessed_by_spoofing_context(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.org3.id),
        )

        response = self.client.get(f"/api/v1/organizations/{self.org3.id}/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_membership_list_is_scoped_to_active_organization(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.org1.id),
        )

        response = self.client.get("/api/v1/organizations/memberships/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        memberships = response.data["data"]["results"]
        self.assertTrue(memberships)
        self.assertTrue(
            all(item["organization_id"] == str(self.org1.id) for item in memberships)
        )

    def test_membership_list_fails_closed_for_unjoined_organization(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.org3.id),
        )

        response = self.client.get("/api/v1/organizations/memberships/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["count"], 0)
        self.assertEqual(response.data["data"]["results"], [])

    def test_membership_detail_cannot_cross_organization_boundary(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.org1.id),
        )

        response = self.client.get(
            f"/api/v1/organizations/memberships/{self.unrelated_membership.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_me_memberships_still_lists_own_memberships_across_organizations(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        response = self.client.get("/api/v1/organizations/memberships/me/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item["id"] for item in response.data["data"]}
        self.assertEqual(
            returned_ids,
            {str(self.org1_membership.id), str(self.org2_membership.id)},
        )

    def test_platform_superuser_retains_cross_organization_access(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.superuser_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.org3.id),
        )

        organization_response = self.client.get(
            f"/api/v1/organizations/{self.org3.id}/"
        )
        membership_response = self.client.get(
            f"/api/v1/organizations/memberships/{self.unrelated_membership.id}/"
        )

        self.assertEqual(organization_response.status_code, status.HTTP_200_OK)
        self.assertEqual(membership_response.status_code, status.HTTP_200_OK)

    def test_switch_organization_returns_selected_active_context(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        response = self.client.post(
            "/api/v1/organizations/memberships/switch/",
            {"organization_id": str(self.org2.id)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["organization_id"], str(self.org2.id))
        self.assertEqual(response.data["data"]["organization"]["id"], str(self.org2.id))
        self.assertEqual(
            response.data["data"]["membership"]["role"],
            MembershipRole.PROPERTY_MANAGER,
        )

        response = self.client.get(
            "/api/v1/organizations/memberships/",
            HTTP_X_ORGANIZATION_ID=response.data["data"]["organization_id"],
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            all(
                item["organization_id"] == str(self.org2.id)
                for item in response.data["data"]["results"]
            )
        )

    def test_switch_organization_rejects_non_member(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        response = self.client.post(
            "/api/v1/organizations/memberships/switch/",
            {"organization_id": str(self.org3.id)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data["message"], "You do not have access to this organization.")

    def test_switch_organization_rejects_inactive_membership(self):
        self.org2_membership.status = MembershipStatus.SUSPENDED
        self.org2_membership.save()
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        response = self.client.post(
            "/api/v1/organizations/memberships/switch/",
            {"organization_id": str(self.org2.id)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_switch_organization_rejects_invalid_id(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        response = self.client.post(
            "/api/v1/organizations/memberships/switch/",
            {"organization_id": "not-a-uuid"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("organization_id", response.data["errors"])

    def test_platform_superuser_can_switch_to_active_organization(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.superuser_token.key}")

        response = self.client.post(
            "/api/v1/organizations/memberships/switch/",
            {"organization_id": str(self.org3.id)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["organization_id"], str(self.org3.id))
        self.assertIsNone(response.data["data"]["membership"])
