import calendar
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.finances.models import PaymentMethod
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole
from apps.properties.models import PropertyOccupancyStatus, PropertyType
from apps.tenancies.models import PaymentFrequency, TenancyStatus


User = get_user_model()


class PropertyToDashboardWorkflowAPITests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="End-to-End Workflow Organization",
            currency="GHS",
        )
        self.user = User.objects.create_user(
            email="workflow.admin@example.test",
            password="test-password-for-workflow",
        )
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            is_default=True,
        )
        token, _ = Token.objects.get_or_create(user=self.user)
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.today = timezone.localdate()
        self.period_start = self.today.replace(day=1)
        last_day = calendar.monthrange(self.today.year, self.today.month)[1]
        self.period_end = date(self.today.year, self.today.month, last_day)

    def test_property_tenant_tenancy_charges_payment_and_dashboard_flow(self):
        property_response = self.client.post(
            "/api/v1/properties/",
            {
                "property_reference": "E2E-WORKFLOW-001",
                "property_name": "End-to-End Workflow Home",
                "property_type": PropertyType.HOUSE,
                "occupancy_status": PropertyOccupancyStatus.OCCUPIED,
            },
            format="json",
        )
        self.assertEqual(property_response.status_code, status.HTTP_201_CREATED)
        property_data = property_response.data["data"]

        tenant_response = self.client.post(
            "/api/v1/tenants/",
            {
                "tenant_reference": "E2E-TENANT-001",
                "first_name": "Ama",
                "last_name": "Mensah",
                "email": "ama.workflow@example.test",
                "status": "ACTIVE",
            },
            format="json",
        )
        self.assertEqual(tenant_response.status_code, status.HTTP_201_CREATED)
        tenant_data = tenant_response.data["data"]

        tenancy_response = self.client.post(
            "/api/v1/tenancies/",
            {
                "property": property_data["id"],
                "tenant": tenant_data["id"],
                "agreement_reference": "E2E-WORKFLOW-LEASE-001",
                "start_date": self.period_start.isoformat(),
                "end_date": self.period_end.isoformat(),
                "rent_amount": "1250.00",
                "currency": "GHS",
                "payment_frequency": PaymentFrequency.MONTHLY,
                "payment_due_day": 1,
                "status": TenancyStatus.DRAFT,
            },
            format="json",
        )
        self.assertEqual(tenancy_response.status_code, status.HTTP_201_CREATED)
        tenancy_id = tenancy_response.data["data"]["id"]

        for transition, expected_status in (
            ("submit", TenancyStatus.PENDING_APPROVAL),
            ("approve", TenancyStatus.PENDING_ACTIVATION),
            ("activate", TenancyStatus.ACTIVE),
        ):
            transition_response = self.client.post(
                f"/api/v1/tenancies/{tenancy_id}/{transition}/",
                format="json",
            )
            self.assertEqual(
                transition_response.status_code,
                status.HTTP_200_OK,
                transition_response.data,
            )
            self.assertEqual(
                transition_response.data["data"]["status"],
                expected_status,
            )

        charges_response = self.client.get(
            f"/api/v1/charges/?tenancy={tenancy_id}"
        )
        self.assertEqual(charges_response.status_code, status.HTTP_200_OK)
        charges = charges_response.data["data"]["results"]
        self.assertEqual(len(charges), 1)
        charge = charges[0]
        self.assertEqual(charge["charge_type"], "RENT")
        self.assertEqual(charge["amount"], "1250.00")
        self.assertEqual(charge["due_date"], self.period_start.isoformat())

        payment_response = self.client.post(
            "/api/v1/payments/",
            {
                "tenancy": tenancy_id,
                "amount": "1250.00",
                "payment_method": PaymentMethod.CASH,
                "payment_date": self.today.isoformat(),
                "transaction_reference": "E2E-WORKFLOW-TX-001",
            },
            format="json",
        )
        self.assertEqual(payment_response.status_code, status.HTTP_201_CREATED)
        payment = payment_response.data["data"]
        self.assertEqual(payment["payment_status"], "COMPLETED")
        self.assertEqual(str(payment["tenant"]), tenant_data["id"])

        allocation_response = self.client.post(
            "/api/v1/payment-allocations/",
            {
                "payment": payment["id"],
                "charge": charge["id"],
                "allocated_amount": "1250.00",
            },
            format="json",
        )
        self.assertEqual(
            allocation_response.status_code,
            status.HTTP_201_CREATED,
            allocation_response.data,
        )

        dashboard_response = self.client.get("/api/v1/reports/dashboard/")
        self.assertEqual(dashboard_response.status_code, status.HTTP_200_OK)
        dashboard = dashboard_response.data["data"]
        self.assertEqual(dashboard["total_properties"], 1)
        self.assertEqual(dashboard["occupied_properties"], 1)
        self.assertEqual(dashboard["active_tenancies"], 1)
        self.assertEqual(
            dashboard["financials_by_currency"],
            [
                {
                    "currency": "GHS",
                    "rent_billed": "1250.00",
                    "payments_received": "1250.00",
                    "outstanding_balance": "0.00",
                }
            ],
        )
