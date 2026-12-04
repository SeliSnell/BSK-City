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
from apps.properties.models import Property
from apps.tenancies.models import Tenancy, TenancyStatus
from .models import Occupant, Tenant


User = get_user_model()


class OccupantAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="Occupant Management")
        self.other_organization = Organization.objects.create(name="Other Occupant Management")
        self.property = self.create_property(
            self.organization,
            "OCC-001",
            "Occupant Test Property",
        )
        self.tenant = self.create_tenant(self.organization, "Ama", "Mensah")
        self.tenancy = self.create_tenancy(
            self.organization,
            self.property,
            self.tenant,
            "LEASE-001",
        )
        other_property = self.create_property(
            self.other_organization,
            "OTHER-001",
            "Other Property",
        )
        other_tenant = self.create_tenant(self.other_organization, "Other", "Tenant")
        self.other_tenancy = self.create_tenancy(
            self.other_organization,
            other_property,
            other_tenant,
            "OTHER-LEASE",
        )
        self.user = User.objects.create_user(email="occupant-manager@example.com")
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
    def create_tenant(organization, first_name, last_name):
        return Tenant.objects.create(
            organization=organization,
            tenant_reference=f"{first_name}-{last_name}",
            first_name=first_name,
            last_name=last_name,
        )

    @staticmethod
    def create_tenancy(organization, property_record, tenant, reference):
        return Tenancy.objects.create(
            organization=organization,
            property=property_record,
            tenant=tenant,
            agreement_reference=reference,
            start_date=date(2026, 1, 1),
            rent_amount=Decimal("1000.00"),
            currency="GHS",
            status=TenancyStatus.ACTIVE,
        )

    def create_occupant(self, **overrides):
        payload = {
            "tenancy": str(self.tenancy.id),
            "full_name": "Kofi Mensah",
            "relationship": "Spouse",
            "contact_number": "+233 24 000 0000",
            "is_primary_contact": False,
            "is_authorized_occupant": True,
            "notes": "Household member",
        }
        payload.update(overrides)
        return self.client.post("/api/v1/occupants/", payload, format="json")

    def test_create_list_update_and_soft_delete_occupant(self):
        response = self.create_occupant(is_primary_contact=True)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        occupant_id = response.data["data"]["id"]
        self.assertEqual(response.data["data"]["tenant_name"], "Ama Mensah")
        self.assertEqual(response.data["data"]["agreement_reference"], "LEASE-001")
        self.assertEqual(
            response.data["data"]["organization_id"],
            str(self.organization.id),
        )

        list_response = self.client.get(
            f"/api/v1/occupants/?tenancy={self.tenancy.id}&search=Kofi"
        )
        update_response = self.client.patch(
            f"/api/v1/occupants/{occupant_id}/",
            {"relationship": "Authorized representative", "is_authorized_occupant": False},
            format="json",
        )
        delete_response = self.client.delete(f"/api/v1/occupants/{occupant_id}/")

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            update_response.data["data"]["relationship"],
            "Authorized representative",
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            Occupant.all_objects.filter(pk=occupant_id, is_deleted=True).exists()
        )

    def test_rejects_foreign_tenancy_empty_names_and_duplicate_primary_contact(self):
        foreign_response = self.create_occupant(tenancy=str(self.other_tenancy.id))
        empty_response = self.create_occupant(full_name="  ")
        self.assertEqual(foreign_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(empty_response.status_code, status.HTTP_400_BAD_REQUEST)

        Occupant.objects.create(
            tenancy=self.tenancy,
            full_name="First Contact",
            relationship="Relative",
            is_primary_contact=True,
        )
        with self.assertRaises(ValidationError):
            Occupant.objects.create(
                tenancy=self.tenancy,
                full_name="Second Contact",
                relationship="Relative",
                is_primary_contact=True,
            )

    def test_tenants_can_have_multiple_household_members_and_contacts_are_optional(self):
        first = self.create_occupant(contact_number="", relationship="Child")
        second = self.create_occupant(
            full_name="Another Household Member",
            relationship="Child",
        )

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            Occupant.objects.filter(tenancy=self.tenancy).count(),
            2,
        )

    def test_occupants_are_scoped_by_tenancy_organization_and_role(self):
        foreign_occupant = Occupant.objects.create(
            tenancy=self.other_tenancy,
            full_name="Foreign Occupant",
            relationship="Relative",
        )
        self.assertEqual(self.client.get("/api/v1/occupants/").data["data"]["count"], 0)
        foreign_detail = self.client.get(f"/api/v1/occupants/{foreign_occupant.id}/")
        self.assertEqual(foreign_detail.status_code, status.HTTP_404_NOT_FOUND)

        self.membership.role = MembershipRole.FINANCE_OFFICER
        self.membership.save(update_fields=["role"])
        read_response = self.client.get("/api/v1/occupants/")
        write_response = self.create_occupant()
        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)
