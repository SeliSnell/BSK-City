from datetime import date
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.properties.models import Property, PropertyUnit
from .models import PropertyOwner, PropertyOwnerType, PropertyOwnership
from .models import (
    PropertyManagementAssignment,
    PropertyManagementFeeType,
    PropertyManagementStatus,
)


User = get_user_model()


class PropertyOwnerModelTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Property Manager Ltd")

    def test_create_owner_normalizes_contact_and_name(self):
        owner = PropertyOwner.objects.create(
            managing_organization=self.organization,
            owner_type=PropertyOwnerType.INDIVIDUAL,
            full_name_or_company_name="  Ama Mensah  ",
            email="  AMA@EXAMPLE.COM ",
            phone=" +233 24 000 0000 ",
            address="  Accra, Ghana ",
            identification_reference="  GHA-123456 ",
        )

        self.assertEqual(owner.full_name_or_company_name, "Ama Mensah")
        self.assertEqual(owner.email, "ama@example.com")
        self.assertEqual(owner.phone, "+233 24 000 0000")
        self.assertEqual(owner.address, "Accra, Ghana")
        self.assertEqual(owner.identification_reference, "GHA-123456")

    def test_owner_can_be_individual_or_company_and_organization_is_optional(self):
        individual = PropertyOwner.objects.create(
            managing_organization=self.organization,
            full_name_or_company_name="Ama Mensah",
        )
        company = PropertyOwner.objects.create(
            managing_organization=self.organization,
            organization=self.organization,
            owner_type=PropertyOwnerType.COMPANY,
            full_name_or_company_name="Property Manager Ltd",
        )

        self.assertIsNone(individual.organization)
        self.assertEqual(company.organization, self.organization)
        self.assertEqual(company.owner_type, PropertyOwnerType.COMPANY)

    def test_owner_rejects_blank_name_and_inactive_organizations(self):
        with self.assertRaises(ValidationError):
            PropertyOwner.objects.create(
                managing_organization=self.organization,
                full_name_or_company_name="  ",
            )

        inactive_organization = Organization.objects.create(
            name="Inactive Organization",
            is_active=False,
        )
        with self.assertRaises(ValidationError):
            PropertyOwner.objects.create(
                managing_organization=inactive_organization,
                full_name_or_company_name="Invalid Scope",
            )
        with self.assertRaises(ValidationError):
            PropertyOwner.objects.create(
                managing_organization=self.organization,
                organization=inactive_organization,
                owner_type=PropertyOwnerType.COMPANY,
                full_name_or_company_name="Inactive Company",
            )


class PropertyOwnerAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="BSK City Management")
        self.other_organization = Organization.objects.create(name="Other Management Company")
        self.other_company = Organization.objects.create(name="Property Owner Company")
        self.user = User.objects.create_user(
            email="owner-manager@example.com",
            password="Secure-test-password-2026",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)
        self.membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

    def create_owner(self, **overrides):
        payload = {
            "owner_type": PropertyOwnerType.INDIVIDUAL,
            "full_name_or_company_name": "Ama Mensah",
            "email": "ama@example.com",
            "phone": "+233 24 000 0000",
            "address": "Accra, Ghana",
            "identification_reference": "GHA-123456",
            "notes": "Primary contact",
        }
        payload.update(overrides)
        return self.client.post("/api/v1/owners/", payload, format="json")

    def test_create_list_retrieve_update_and_soft_delete_owner(self):
        create_response = self.create_owner(
            owner_type=PropertyOwnerType.COMPANY,
            organization=str(self.organization.id),
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        owner_data = create_response.data["data"]
        owner_id = owner_data["id"]
        self.assertEqual(
            owner_data["managing_organization_id"],
            str(self.organization.id),
        )
        self.assertEqual(str(owner_data["organization"]), str(self.organization.id))
        self.assertEqual(owner_data["identification_reference"], "GHA-123456")

        list_response = self.client.get("/api/v1/owners/?owner_type=COMPANY&search=Ama")
        detail_response = self.client.get(f"/api/v1/owners/{owner_id}/")
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            detail_response.data["data"]["full_name_or_company_name"],
            "Ama Mensah",
        )

        update_response = self.client.patch(
            f"/api/v1/owners/{owner_id}/",
            {
                "full_name_or_company_name": "Ama Mensah Holdings",
                "identification_reference": "GHA-654321",
            },
            format="json",
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            update_response.data["data"]["identification_reference"],
            "GHA-654321",
        )

        delete_response = self.client.delete(f"/api/v1/owners/{owner_id}/")
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(PropertyOwner.objects.filter(pk=owner_id).exists())
        self.assertTrue(
            PropertyOwner.all_objects.filter(pk=owner_id, is_deleted=True).exists()
        )

    def test_owner_records_are_isolated_by_managing_organization(self):
        other_owner = PropertyOwner.objects.create(
            managing_organization=self.other_organization,
            full_name_or_company_name="Other Organization Owner",
            identification_reference="PRIVATE-OTHER-ID",
        )

        list_response = self.client.get("/api/v1/owners/")
        detail_response = self.client.get(f"/api/v1/owners/{other_owner.id}/")
        update_response = self.client.patch(
            f"/api/v1/owners/{other_owner.id}/",
            {"full_name_or_company_name": "Modified"},
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 0)
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_cannot_assign_other_organization_or_change_managing_scope(self):
        response = self.create_owner(
            managing_organization=str(self.other_organization.id),
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data["data"]["managing_organization_id"],
            str(self.organization.id),
        )

        response = self.create_owner(
            full_name_or_company_name="Cross Organization Company",
            organization=str(self.other_company.id),
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("organization", response.data["errors"])

    def test_finance_and_estate_officer_cannot_read_sensitive_id_reference(self):
        create_response = self.create_owner()
        owner_id = create_response.data["data"]["id"]
        self.membership.role = MembershipRole.FINANCE_OFFICER
        self.membership.save(update_fields=["role"])

        list_response = self.client.get("/api/v1/owners/")
        detail_response = self.client.get(f"/api/v1/owners/{owner_id}/")
        write_response = self.create_owner(full_name_or_company_name="Finance Cannot Create")

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertNotIn(
            "identification_reference",
            list_response.data["data"]["results"][0],
        )
        self.assertNotIn(
            "identification_reference",
            detail_response.data["data"],
        )
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)

        self.membership.role = MembershipRole.ESTATE_OFFICER
        self.membership.save(update_fields=["role"])
        estate_response = self.client.get(f"/api/v1/owners/{owner_id}/")
        self.assertNotIn(
            "identification_reference",
            estate_response.data["data"],
        )

    def test_owner_create_requires_authentication_and_active_membership(self):
        self.client.credentials()
        response = self.client.get("/api/v1/owners/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.other_organization.id),
        )
        response = self.client.get("/api/v1/owners/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_soft_deleted_owner_is_hidden_and_name_is_required(self):
        owner = PropertyOwner.objects.create(
            managing_organization=self.organization,
            full_name_or_company_name="Deleted Owner",
        )
        owner.delete()

        detail_response = self.client.get(f"/api/v1/owners/{owner.id}/")
        create_response = self.create_owner(full_name_or_company_name="  ")

        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(create_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("full_name_or_company_name", create_response.data["errors"])


class PropertyOwnershipModelTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Ownership Management")
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="OWN-001",
            property_name="Ownership Test Property",
        )

    def create_owner(self, name):
        return PropertyOwner.objects.create(
            managing_organization=self.organization,
            full_name_or_company_name=name,
        )

    def create_ownership(self, owner, start, end=None, percentage=None):
        return PropertyOwnership.objects.create(
            property=self.property,
            owner=owner,
            ownership_start_date=date.fromisoformat(start),
            ownership_end_date=date.fromisoformat(end) if end else None,
            ownership_percentage=percentage,
        )

    def test_supports_joint_owners_and_rejects_overlapping_share_over_100(self):
        first_owner = self.create_owner("First Owner")
        second_owner = self.create_owner("Second Owner")
        third_owner = self.create_owner("Third Owner")

        self.create_ownership(first_owner, "2025-01-01", percentage=60)
        self.create_ownership(second_owner, "2025-01-01", percentage=40)

        with self.assertRaises(ValidationError):
            self.create_ownership(third_owner, "2025-01-01", percentage=Decimal("0.01"))

    def test_percentage_checks_overlapping_dates_without_summing_disjoint_periods(self):
        first_owner = self.create_owner("First Owner")
        second_owner = self.create_owner("Second Owner")
        third_owner = self.create_owner("Third Owner")

        self.create_ownership(
            first_owner,
            "2025-01-01",
            "2025-06-30",
            percentage=70,
        )
        self.create_ownership(
            second_owner,
            "2025-07-01",
            "2025-12-31",
            percentage=70,
        )
        ownership = self.create_ownership(
            third_owner,
            "2025-01-01",
            "2025-12-31",
            percentage=20,
        )

        self.assertEqual(ownership.ownership_percentage, Decimal("20.00"))

    def test_rejects_invalid_dates_duplicate_active_owner_and_unit_mismatch(self):
        owner = self.create_owner("Property Owner")
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="OWN-002",
            property_name="Other Property",
        )
        unit = PropertyUnit.objects.create(
            property=other_property,
            unit_reference="UNIT-001",
            unit_name="Other Property Unit",
        )

        with self.assertRaises(ValidationError):
            self.create_ownership(owner, "2025-02-01", "2025-01-01")
        self.create_ownership(owner, "2025-01-01")
        with self.assertRaises(ValidationError):
            self.create_ownership(owner, "2025-01-01")
        with self.assertRaises(ValidationError):
            PropertyOwnership.objects.create(
                property=self.property,
                property_unit=unit,
                owner=self.create_owner("Unit Owner"),
                ownership_start_date=date(2025, 1, 1),
            )


class PropertyOwnershipAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="Ownership Management")
        self.other_organization = Organization.objects.create(name="Other Management")
        self.property = self.create_property(
            self.organization,
            "OWN-001",
            "Ownership Test Property",
        )
        self.other_property = self.create_property(
            self.other_organization,
            "OTHER-001",
            "Other Organization Property",
        )
        self.owner = self.create_owner(self.organization, "Ama Mensah")
        self.other_owner = self.create_owner(
            self.other_organization,
            "Other Organization Owner",
        )
        self.unit = PropertyUnit.objects.create(
            property=self.property,
            unit_reference="UNIT-001",
            unit_name="Ownership Test Unit",
        )
        self.other_unit = PropertyUnit.objects.create(
            property=self.other_property,
            unit_reference="UNIT-001",
            unit_name="Other Organization Unit",
        )
        self.user = User.objects.create_user(email="ownership-manager@example.com")
        self.token, _ = Token.objects.get_or_create(user=self.user)
        self.membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

    @staticmethod
    def create_property(organization, reference, name):
        return Property.objects.create(
            organization=organization,
            property_reference=reference,
            property_name=name,
        )

    @staticmethod
    def create_owner(organization, name):
        return PropertyOwner.objects.create(
            managing_organization=organization,
            full_name_or_company_name=name,
        )

    def create_ownership(self, owner, **overrides):
        payload = {
            "property": str(self.property.id),
            "owner": str(owner.id),
            "ownership_start_date": "2025-01-01",
            "ownership_percentage": "50.00",
        }
        payload.update(overrides)
        return self.client.post(
            "/api/v1/owners/ownerships/",
            payload,
            format="json",
        )

    def test_create_joint_ownership_and_list_property_ownership(self):
        first_response = self.create_ownership(self.owner, is_primary_owner=True)
        second_owner = self.create_owner(self.organization, "Kofi Mensah")
        second_response = self.create_ownership(second_owner)

        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            first_response.data["data"]["property_reference"],
            "OWN-001",
        )
        self.assertEqual(first_response.data["data"]["owner_name"], "Ama Mensah")

        list_response = self.client.get(
            f"/api/v1/owners/ownerships/?property={self.property.id}"
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 2)

    def test_update_ownership_and_reject_duplicate_owner_target(self):
        create_response = self.create_ownership(self.owner)
        ownership_id = create_response.data["data"]["id"]

        duplicate_response = self.create_ownership(self.owner)
        update_response = self.client.patch(
            f"/api/v1/owners/ownerships/{ownership_id}/",
            {"ownership_percentage": "75.00", "is_primary_owner": True},
            format="json",
        )

        self.assertEqual(duplicate_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("owner", duplicate_response.data["errors"])
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            update_response.data["data"]["ownership_percentage"],
            "75.00",
        )
        self.assertTrue(update_response.data["data"]["is_primary_owner"])

    def test_rejects_invalid_percentage_dates_cross_organization_and_unit_mismatch(self):
        percentage_response = self.create_ownership(
            self.owner,
            ownership_percentage="100.01",
        )
        date_response = self.create_ownership(
            self.owner,
            ownership_end_date="2024-12-31",
        )
        foreign_property_response = self.create_ownership(
            self.other_owner,
            property=str(self.other_property.id),
        )
        mismatched_unit_response = self.create_ownership(
            self.owner,
            property_unit=str(self.other_unit.id),
        )

        self.assertEqual(percentage_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(date_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(foreign_property_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(mismatched_unit_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_ownership_records_are_org_scoped_and_soft_deleted(self):
        response = self.create_ownership(self.owner)
        ownership_id = response.data["data"]["id"]
        foreign_ownership = PropertyOwnership.objects.create(
            property=self.other_property,
            owner=self.other_owner,
            ownership_start_date=date(2025, 1, 1),
            ownership_percentage=100,
        )

        list_response = self.client.get("/api/v1/owners/ownerships/")
        foreign_response = self.client.get(
            f"/api/v1/owners/ownerships/{foreign_ownership.id}/"
        )
        delete_response = self.client.delete(
            f"/api/v1/owners/ownerships/{ownership_id}/"
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)
        self.assertEqual(foreign_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            PropertyOwnership.all_objects.filter(
                pk=ownership_id,
                is_deleted=True,
            ).exists()
        )

    def test_only_admins_and_property_managers_can_write_ownerships(self):
        self.membership.role = MembershipRole.FINANCE_OFFICER
        self.membership.save(update_fields=["role"])

        read_response = self.client.get("/api/v1/owners/ownerships/")
        write_response = self.create_ownership(self.owner)

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)


class PropertyManagementAssignmentModelTests(TestCase):
    def setUp(self):
        self.managing_organization = Organization.objects.create(
            name="Management Company"
        )
        self.property_organization = Organization.objects.create(
            name="Property Owner Organization"
        )
        self.property = Property.objects.create(
            organization=self.property_organization,
            property_reference="MANAGED-001",
            property_name="Externally Managed Property",
        )

    def create_assignment(self, **overrides):
        values = {
            "property": self.property,
            "managing_organization": self.managing_organization,
            "management_start_date": date(2025, 1, 1),
            "management_fee_type": PropertyManagementFeeType.PERCENTAGE,
            "management_fee_value": Decimal("10.00"),
        }
        values.update(overrides)
        return PropertyManagementAssignment.objects.create(**values)

    def test_management_can_be_assigned_by_an_organization_other_than_property_org(self):
        assignment = self.create_assignment()

        self.assertEqual(assignment.managing_organization, self.managing_organization)
        self.assertEqual(assignment.property.organization, self.property_organization)

    def test_rejects_invalid_dates_fees_and_unit_property_mismatch(self):
        other_property = Property.objects.create(
            organization=self.property_organization,
            property_reference="MANAGED-002",
            property_name="Another Property",
        )
        unit = PropertyUnit.objects.create(
            property=other_property,
            unit_reference="UNIT-001",
            unit_name="Another Property Unit",
        )

        with self.assertRaises(ValidationError):
            self.create_assignment(
                management_start_date=date(2025, 2, 1),
                management_end_date=date(2025, 1, 1),
            )
        with self.assertRaises(ValidationError):
            self.create_assignment(management_fee_value=Decimal("100.01"))
        with self.assertRaises(ValidationError):
            self.create_assignment(management_fee_value=Decimal("-1.00"))
        with self.assertRaises(ValidationError):
            self.create_assignment(
                property_unit=unit,
            )
        with self.assertRaises(ValidationError):
            self.create_assignment(management_fee_type="INVALID")

    def test_fixed_amount_fees_and_unit_assignments_are_supported(self):
        unit = PropertyUnit.objects.create(
            property=self.property,
            unit_reference="UNIT-001",
            unit_name="Managed Unit",
        )

        assignment = self.create_assignment(
            property_unit=unit,
            management_fee_type=PropertyManagementFeeType.FIXED_AMOUNT,
            management_fee_value=Decimal("2500.00"),
        )

        self.assertEqual(assignment.property_unit, unit)
        self.assertEqual(assignment.management_fee_type, PropertyManagementFeeType.FIXED_AMOUNT)


class PropertyManagementAssignmentAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.managing_organization = Organization.objects.create(
            name="Management Company"
        )
        self.other_managing_organization = Organization.objects.create(
            name="Other Management Company"
        )
        self.property_organization = Organization.objects.create(
            name="Property Owner Organization"
        )
        self.property = self.create_property(
            self.property_organization,
            "MANAGED-001",
            "Externally Managed Property",
        )
        self.other_property = self.create_property(
            self.other_managing_organization,
            "OTHER-001",
            "Other Company's Property",
        )
        self.unit = PropertyUnit.objects.create(
            property=self.property,
            unit_reference="UNIT-001",
            unit_name="Managed Unit",
        )
        self.other_unit = PropertyUnit.objects.create(
            property=self.other_property,
            unit_reference="UNIT-001",
            unit_name="Other Managed Unit",
        )
        self.user = User.objects.create_user(email="assignment-manager@example.com")
        self.token, _ = Token.objects.get_or_create(user=self.user)
        self.membership = OrganizationMembership.objects.create(
            organization=self.managing_organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.managing_organization.id),
        )

    @staticmethod
    def create_property(organization, reference, name):
        return Property.objects.create(
            organization=organization,
            property_reference=reference,
            property_name=name,
        )

    def create_assignment(self, **overrides):
        payload = {
            "property": str(self.property.id),
            "management_start_date": "2025-01-01",
            "management_fee_type": PropertyManagementFeeType.PERCENTAGE,
            "management_fee_value": "10.00",
        }
        payload.update(overrides)
        return self.client.post(
            "/api/v1/owners/management-assignments/",
            payload,
            format="json",
        )

    def test_create_and_list_assignment_for_property_in_another_organization(self):
        create_response = self.create_assignment(property_unit=str(self.unit.id))

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        assignment = create_response.data["data"]
        self.assertEqual(
            assignment["organization_id"],
            str(self.managing_organization.id),
        )
        self.assertEqual(
            assignment["property_organization_id"],
            str(self.property_organization.id),
        )
        self.assertEqual(assignment["property_unit_name"], "Managed Unit")

        list_response = self.client.get(
            f"/api/v1/owners/management-assignments/?property={self.property.id}"
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)

    def test_rejects_invalid_fee_dates_and_unit_mismatch(self):
        percentage_response = self.create_assignment(management_fee_value="100.01")
        date_response = self.create_assignment(management_end_date="2024-12-31")
        unit_response = self.create_assignment(property_unit=str(self.other_unit.id))

        self.assertEqual(percentage_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(date_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(unit_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_soft_delete_and_management_organization_isolation(self):
        create_response = self.create_assignment()
        assignment_id = create_response.data["data"]["id"]
        foreign_assignment = PropertyManagementAssignment.objects.create(
            property=self.other_property,
            managing_organization=self.other_managing_organization,
            management_start_date=date(2025, 1, 1),
            management_fee_type=PropertyManagementFeeType.FIXED_AMOUNT,
            management_fee_value=Decimal("100.00"),
        )

        foreign_response = self.client.get(
            f"/api/v1/owners/management-assignments/{foreign_assignment.id}/"
        )
        update_response = self.client.patch(
            f"/api/v1/owners/management-assignments/{assignment_id}/",
            {"status": PropertyManagementStatus.INACTIVE},
            format="json",
        )
        delete_response = self.client.delete(
            f"/api/v1/owners/management-assignments/{assignment_id}/"
        )

        self.assertEqual(foreign_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            update_response.data["data"]["status"],
            PropertyManagementStatus.INACTIVE,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            PropertyManagementAssignment.all_objects.filter(
                pk=assignment_id,
                is_deleted=True,
            ).exists()
        )

    def test_only_admins_and_property_managers_can_write_assignments(self):
        self.membership.role = MembershipRole.ESTATE_OFFICER
        self.membership.save(update_fields=["role"])

        read_response = self.client.get("/api/v1/owners/management-assignments/")
        write_response = self.create_assignment()

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)
