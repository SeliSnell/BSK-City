from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.finances.models import (
    Charge,
    ChargeType,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentStatus,
)
from apps.finances.services import reverse_payment
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.properties.models import (
    Estate,
    Property,
    PropertyOccupancyStatus,
    PropertyUnit,
)
from apps.tenancies.models import PaymentFrequency, Tenancy, TenancyStatus
from apps.tenants.models import Tenant
from apps.maintenance.models import (
    MaintenanceRequest,
    MaintenanceRequestCategory,
    MaintenanceRequestStatus,
)


User = get_user_model()


class DashboardStatsAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.today = timezone.localdate()
        self.organization = Organization.objects.create(
            name="Dashboard Organization",
            currency="GHS",
        )
        self.finance_user = User.objects.create_user(
            email="dashboard.finance@example.com",
            password="Secure-test-password-2026",
        )
        self.finance_token, _ = Token.objects.get_or_create(user=self.finance_user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.finance_user,
            role=MembershipRole.FINANCE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.finance_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        self.estate = Estate.objects.create(
            organization=self.organization,
            name="Dashboard Estate",
            reference_code="DASH-ESTATE",
        )
        self.occupied_property = self.create_property(
            "DASH-PROP-1",
            occupancy_status=PropertyOccupancyStatus.OCCUPIED,
        )
        self.vacant_property = self.create_property(
            "DASH-PROP-2",
            occupancy_status=PropertyOccupancyStatus.VACANT,
        )
        self.not_applicable_property = self.create_property(
            "DASH-PROP-3",
            occupancy_status=PropertyOccupancyStatus.NOT_APPLICABLE,
        )
        PropertyUnit.objects.create(
            property=self.occupied_property,
            unit_reference="DASH-UNIT-1",
            unit_name="Occupied Unit",
            occupancy_status=PropertyOccupancyStatus.OCCUPIED,
        )
        PropertyUnit.objects.create(
            property=self.occupied_property,
            unit_reference="DASH-UNIT-2",
            unit_name="Vacant Unit",
            occupancy_status=PropertyOccupancyStatus.VACANT,
        )

        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="DASH-TENANT",
            first_name="Ama",
            last_name="Mensah",
        )
        self.tenancy = self.create_tenancy(
            property_record=self.occupied_property,
            agreement_reference="DASH-LEASE-1",
            end_date=self.today + timedelta(days=30),
        )
        self.long_tenancy = self.create_tenancy(
            property_record=self.vacant_property,
            agreement_reference="DASH-LEASE-2",
            end_date=self.today + timedelta(days=31),
        )
        self.open_tenancy = self.create_tenancy(
            property_record=self.not_applicable_property,
            agreement_reference="DASH-LEASE-3",
            end_date=None,
        )

    def create_property(self, reference, **overrides):
        values = {
            "organization": self.organization,
            "estate": self.estate,
            "property_reference": reference,
            "property_name": reference,
        }
        values.update(overrides)
        return Property.objects.create(**values)

    def create_tenancy(
        self,
        *,
        property_record,
        agreement_reference,
        end_date,
        currency="GHS",
    ):
        return Tenancy.objects.create(
            organization=self.organization,
            property=property_record,
            tenant=self.tenant,
            agreement_reference=agreement_reference,
            start_date=self.today - timedelta(days=90),
            end_date=end_date,
            rent_amount=Decimal("1000.00"),
            currency=currency,
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=1,
            status=TenancyStatus.ACTIVE,
        )

    def create_charge(
        self,
        tenancy,
        *,
        amount,
        charge_type=ChargeType.RENT,
        due_date=None,
        period_start=None,
        period_end=None,
    ):
        if due_date is None:
            due_date = self.today
        if charge_type == ChargeType.RENT:
            period_start = period_start or self.today.replace(day=1)
            period_end = period_end or self.today
        return Charge.objects.create(
            organization=self.organization,
            tenancy=tenancy,
            charge_type=charge_type,
            amount=amount,
            due_date=due_date,
            billing_period_start=period_start,
            billing_period_end=period_end,
        )

    def create_payment(self, *, amount, tenancy, payment_date=None):
        return Payment.objects.create(
            organization=self.organization,
            tenant=tenancy.tenant,
            tenancy=tenancy,
            amount=amount,
            currency=tenancy.currency,
            payment_method=PaymentMethod.CASH,
            payment_date=payment_date or self.today,
            payment_status=PaymentStatus.COMPLETED,
        )

    def test_dashboard_returns_organization_scoped_property_tenancy_and_finance_stats(self):
        rent_charge = self.create_charge(
            self.tenancy,
            amount=Decimal("1000.00"),
        )
        self.create_charge(
            self.tenancy,
            amount=Decimal("400.00"),
            due_date=self.today.replace(day=1) - timedelta(days=1),
            period_start=self.today.replace(day=1) - timedelta(days=31),
            period_end=self.today.replace(day=1) - timedelta(days=1),
        )
        self.create_charge(
            self.tenancy,
            amount=Decimal("500.00"),
            charge_type=ChargeType.DEPOSIT,
        )
        payment = self.create_payment(
            amount=Decimal("300.00"),
            tenancy=self.tenancy,
        )
        PaymentAllocation.objects.create(
            organization=self.organization,
            payment=payment,
            charge=rent_charge,
            allocated_amount=Decimal("200.00"),
        )

        other_organization = Organization.objects.create(name="Other Dashboard Org")
        other_property = Property.objects.create(
            organization=other_organization,
            property_reference="OTHER-PROP",
            property_name="Other Property",
        )
        other_tenant = Tenant.objects.create(
            organization=other_organization,
            tenant_reference="OTHER-TENANT",
            first_name="Kofi",
            last_name="Boateng",
        )
        Tenancy.objects.create(
            organization=other_organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="OTHER-LEASE",
            start_date=self.today - timedelta(days=30),
            rent_amount=Decimal("1000.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=1,
            status=TenancyStatus.ACTIVE,
        )

        response = self.client.get("/api/v1/reports/dashboard/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["total_estates"], 1)
        self.assertEqual(data["total_properties"], 3)
        self.assertEqual(data["occupied_properties"], 1)
        self.assertEqual(data["vacant_properties"], 1)
        self.assertEqual(data["total_units"], 2)
        self.assertEqual(data["occupied_units"], 1)
        self.assertEqual(data["vacant_units"], 1)
        self.assertEqual(data["active_tenancies"], 3)
        self.assertEqual(data["expiring_tenancies"], 1)
        self.assertEqual(data["tenancy_expiry_window_days"], 30)
        self.assertTrue(data["financial_metrics_available"])
        self.assertEqual(data["financial_period_start"], self.today.replace(day=1).isoformat())
        self.assertEqual(data["financial_period_end"], self.today.isoformat())
        self.assertEqual(
            data["financials_by_currency"],
            [
                {
                    "currency": "GHS",
                    "rent_billed": "1000.00",
                    "payments_received": "300.00",
                    "outstanding_balance": "1700.00",
                }
            ],
        )
        self.assertFalse(data["maintenance_tracking_available"])
        self.assertIsNone(data["open_maintenance_requests"])
        self.assertIsNone(data["completed_maintenance_requests"])

    def test_reversed_payments_do_not_increase_payments_received_or_reduce_outstanding(self):
        charge = self.create_charge(self.tenancy, amount=Decimal("500.00"))
        payment = self.create_payment(
            amount=Decimal("100.00"),
            tenancy=self.tenancy,
        )
        PaymentAllocation.objects.create(
            organization=self.organization,
            payment=payment,
            charge=charge,
            allocated_amount=Decimal("100.00"),
        )
        reverse_payment(
            organization_id=self.organization.id,
            payment_id=payment.id,
            reason="Duplicate entry",
            reversed_by=self.finance_user,
        )

        response = self.client.get("/api/v1/reports/dashboard/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        finance = response.data["data"]["financials_by_currency"][0]
        self.assertEqual(finance["payments_received"], "0.00")
        self.assertEqual(finance["outstanding_balance"], "500.00")

    def test_financial_totals_remain_separated_by_currency(self):
        usd_property = self.create_property("DASH-USD-PROP")
        usd_tenancy = self.create_tenancy(
            property_record=usd_property,
            agreement_reference="DASH-USD-LEASE",
            end_date=self.today + timedelta(days=60),
            currency="USD",
        )
        self.create_charge(usd_tenancy, amount=Decimal("750.00"))

        response = self.client.get("/api/v1/reports/dashboard/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        finances = {
            row["currency"]: row
            for row in response.data["data"]["financials_by_currency"]
        }
        self.assertEqual(finances["GHS"]["rent_billed"], "0.00")
        self.assertEqual(finances["USD"]["rent_billed"], "750.00")
        self.assertEqual(finances["USD"]["payments_received"], "0.00")
        self.assertEqual(finances["USD"]["outstanding_balance"], "750.00")

    def test_dashboard_filters_scope_metrics_and_finances(self):
        filtered_estate = Estate.objects.create(
            organization=self.organization,
            name="Filtered Estate",
            reference_code="DASH-FILTERED",
        )
        filtered_property = self.create_property(
            "DASH-FILTERED-PROP",
            estate=filtered_estate,
            property_type="APARTMENT",
        )
        filtered_tenancy = self.create_tenancy(
            property_record=filtered_property,
            agreement_reference="DASH-FILTERED-LEASE",
            end_date=self.today + timedelta(days=10),
        )
        filtered_tenancy.status = TenancyStatus.DRAFT
        filtered_tenancy.save(update_fields=["status"])
        self.create_charge(
            filtered_tenancy,
            amount=Decimal("900.00"),
            due_date=self.today,
        )
        self.create_payment(
            amount=Decimal("250.00"),
            tenancy=filtered_tenancy,
            payment_date=self.today,
        )

        response = self.client.get(
            "/api/v1/reports/dashboard/",
            {
                "estate_id": filtered_estate.id,
                "property_type": "APARTMENT",
                "tenancy_status": "DRAFT",
                "date_from": self.today.isoformat(),
                "date_to": self.today.isoformat(),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["total_estates"], 1)
        self.assertEqual(data["total_properties"], 1)
        self.assertEqual(data["active_tenancies"], 0)
        self.assertEqual(data["matching_tenancies"], 1)
        self.assertEqual(data["expiring_tenancies"], 0)
        self.assertEqual(data["financial_period_start"], self.today.isoformat())
        self.assertEqual(data["financial_period_end"], self.today.isoformat())
        self.assertEqual(
            data["financials_by_currency"],
            [
                {
                    "currency": "GHS",
                    "rent_billed": "900.00",
                    "payments_received": "250.00",
                    "outstanding_balance": "900.00",
                }
            ],
        )

    def test_dashboard_rejects_invalid_filter_combinations(self):
        response = self.client.get(
            "/api/v1/reports/dashboard/",
            {
                "date_from": self.today.isoformat(),
                "estate_id": self.estate.id,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_finance_metrics_are_hidden_from_property_managers(self):
        manager = User.objects.create_user(
            email="dashboard.manager@example.com",
            password="Secure-test-password-2026",
        )
        manager_token, _ = Token.objects.get_or_create(user=manager)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=manager,
            role=MembershipRole.PROPERTY_MANAGER,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {manager_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        response = self.client.get("/api/v1/reports/dashboard/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["data"]["financial_metrics_available"])
        self.assertIsNone(response.data["data"]["financials_by_currency"])

    def test_users_without_dashboard_role_are_denied(self):
        tenant_user = User.objects.create_user(
            email="dashboard.tenant@example.com",
            password="Secure-test-password-2026",
        )
        tenant_token, _ = Token.objects.get_or_create(user=tenant_user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=tenant_user,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {tenant_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        response = self.client.get("/api/v1/reports/dashboard/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class OperationsDashboardStatsAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.today = timezone.localdate()
        self.organization = Organization.objects.create(
            name="Operations Dashboard Organization",
            currency="GHS",
        )
        self.user = User.objects.create_user(
            email="operations.dashboard@example.com",
            password="Secure-test-password-2026",
        )
        token, _ = Token.objects.get_or_create(user=self.user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ESTATE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="OPS-DASH-PROP",
            property_name="Operations Home",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="OPS-DASH-TENANT",
            first_name="Ama",
            last_name="Mensah",
        )
        self.tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=self.property,
            tenant=self.tenant,
            agreement_reference="OPS-DASH-LEASE",
            start_date=self.today - timedelta(days=30),
            end_date=self.today + timedelta(days=180),
            rent_amount=Decimal("1200.00"),
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=1,
            status=TenancyStatus.ACTIVE,
        )

    def create_request(self, status_value, description):
        return MaintenanceRequest.objects.create(
            organization=self.organization,
            tenancy=self.tenancy,
            property=self.property,
            tenant=self.tenancy.tenant,
            category=MaintenanceRequestCategory.GENERAL,
            description=description,
            status=status_value,
        )

    def test_operations_dashboard_returns_live_maintenance_counts(self):
        open_request = self.create_request(
            MaintenanceRequestStatus.SUBMITTED,
            "Water tank inspection is required.",
        )
        open_request.created_at = timezone.now() - timedelta(days=8)
        open_request.save(update_fields=["created_at"])
        self.create_request(
            MaintenanceRequestStatus.IN_PROGRESS,
            "The gate motor is being repaired.",
        )
        self.create_request(
            MaintenanceRequestStatus.COMPLETED,
            "The hallway light was replaced.",
        )

        response = self.client.get("/api/v1/reports/operations-dashboard/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["open_maintenance_requests"], 2)
        self.assertEqual(data["urgent_maintenance_requests"], 1)
        self.assertEqual(data["submitted_maintenance_requests"], 1)
        self.assertEqual(data["in_progress_maintenance_requests"], 1)
        self.assertEqual(data["completed_maintenance_requests"], 1)
        self.assertEqual(len(data["recent_maintenance_requests"]), 2)
        self.assertIsNone(data["upcoming_inspections"])
        self.assertEqual(data["overdue_work_orders"], 0)
        self.assertIsNone(data["contractor_activity"])

    def test_operations_dashboard_is_organization_scoped_and_role_gated(self):
        other_org = Organization.objects.create(name="Other Operations Dashboard Org")
        other_property = Property.objects.create(
            organization=other_org,
            property_reference="OTHER-OPS-PROP",
            property_name="Other Operations Home",
        )
        other_tenant = Tenant.objects.create(
            organization=other_org,
            tenant_reference="OTHER-OPS-TENANT",
            first_name="Kofi",
            last_name="Asare",
        )
        other_tenancy = Tenancy.objects.create(
            organization=other_org,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="OTHER-OPS-LEASE",
            start_date=self.today - timedelta(days=30),
            rent_amount=Decimal("800.00"),
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=1,
            status=TenancyStatus.ACTIVE,
        )
        MaintenanceRequest.objects.create(
            organization=other_org,
            tenancy=other_tenancy,
            property=other_property,
            tenant=other_tenant,
            category=MaintenanceRequestCategory.PLUMBING,
            description="Other organization leak",
            status=MaintenanceRequestStatus.SUBMITTED,
        )

        response = self.client.get("/api/v1/reports/operations-dashboard/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["open_maintenance_requests"], 0)

        tenant = User.objects.create_user(
            email="operations-dashboard-tenant@example.com",
            password="Secure-test-password-2026",
        )
        tenant_token, _ = Token.objects.get_or_create(user=tenant)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=tenant,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {tenant_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        denied = self.client.get("/api/v1/reports/operations-dashboard/")
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
