from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.test.utils import override_settings
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.finances.models import Charge, Payment
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole
from apps.properties.models import Building, Estate, Property, PropertyUnit
from apps.tenancies.models import Tenancy
from apps.tenants.models import Tenant


User = get_user_model()


@override_settings(DEBUG=True)
class SeededOrganizationIsolationAPITests(TestCase):
    def setUp(self):
        call_command("seed_demo_data")
        self.organization_a = Organization.objects.get(slug="bsk-city-demo")
        self.organization_b = Organization.objects.get(
            slug="adom-property-services-demo"
        )
        user = User.objects.create_user(
            email="isolation.admin@example.test",
            password="test-password-for-isolation",
        )
        OrganizationMembership.objects.create(
            organization=self.organization_a,
            user=user,
            role=MembershipRole.ORG_ADMIN,
            is_default=True,
        )
        token, _ = Token.objects.get_or_create(user=user)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.resources = self.get_resource_cases()

    def test_core_resource_lists_contain_only_the_active_organization_records(self):
        for resource in self.resources:
            with self.subTest(resource=resource["name"]):
                response = self.client.get(resource["list_url"])

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                returned_ids = {
                    item["id"] for item in response.data["data"]["results"]
                }
                organization_a_ids = {
                    str(record_id) for record_id in resource["organization_a_ids"]
                }
                self.assertSetEqual(returned_ids, organization_a_ids)

    def test_core_resource_details_from_another_organization_return_not_found(self):
        for resource in self.resources:
            with self.subTest(resource=resource["name"]):
                response = self.client.get(
                    resource["detail_url"].format(resource["organization_b_id"])
                )

                self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_requesting_an_unjoined_organization_context_is_forbidden(self):
        for resource in self.resources:
            with self.subTest(resource=resource["name"]):
                response = self.client.get(
                    resource["list_url"],
                    HTTP_X_ORGANIZATION_ID=str(self.organization_b.id),
                )

                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def get_resource_cases(self):
        organization_a = self.organization_a
        organization_b = self.organization_b
        return [
            self.resource_case(
                "estates",
                "/api/v1/estates/",
                "/api/v1/estates/{}/",
                Estate.objects.filter(organization=organization_a),
                Estate.objects.get(
                    organization=organization_b,
                    reference_code="ADOM-DEMO-EST",
                ),
            ),
            self.resource_case(
                "buildings",
                "/api/v1/buildings/",
                "/api/v1/buildings/{}/",
                Building.objects.filter(estate__organization=organization_a),
                Building.objects.get(
                    estate__organization=organization_b,
                    building_code="ADOM-A",
                ),
            ),
            self.resource_case(
                "properties",
                "/api/v1/properties/",
                "/api/v1/properties/{}/",
                Property.objects.filter(organization=organization_a),
                Property.objects.get(
                    organization=organization_b,
                    property_reference="ADOM-DEMO-APT",
                ),
            ),
            self.resource_case(
                "units",
                "/api/v1/units/",
                "/api/v1/units/{}/",
                PropertyUnit.objects.filter(property__organization=organization_a),
                PropertyUnit.objects.get(
                    property__organization=organization_b,
                    unit_reference="PALM-1A",
                ),
            ),
            self.resource_case(
                "tenants",
                "/api/v1/tenants/",
                "/api/v1/tenants/{}/",
                Tenant.objects.filter(organization=organization_a),
                Tenant.objects.get(
                    organization=organization_b,
                    tenant_reference="ADOM-TEN-001",
                ),
            ),
            self.resource_case(
                "tenancies",
                "/api/v1/tenancies/",
                "/api/v1/tenancies/{}/",
                Tenancy.objects.filter(organization=organization_a),
                Tenancy.objects.get(
                    organization=organization_b,
                    agreement_reference="ADOM-LEASE-PALM1A",
                ),
            ),
            self.resource_case(
                "charges",
                "/api/v1/charges/",
                "/api/v1/charges/{}/",
                Charge.objects.filter(organization=organization_a),
                Charge.objects.filter(organization=organization_b).first(),
            ),
            self.resource_case(
                "payments",
                "/api/v1/payments/",
                "/api/v1/payments/{}/",
                Payment.objects.filter(organization=organization_a),
                Payment.objects.filter(organization=organization_b).first(),
            ),
        ]

    @staticmethod
    def resource_case(name, list_url, detail_url, organization_a_records, other_record):
        return {
            "name": name,
            "list_url": list_url,
            "detail_url": detail_url,
            "organization_a_ids": organization_a_records.values_list("id", flat=True),
            "organization_b_id": other_record.id,
        }
