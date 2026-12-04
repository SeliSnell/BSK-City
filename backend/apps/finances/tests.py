from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from apps.properties.models import Property
from apps.tenancies.models import PaymentFrequency, Tenancy, TenancyStatus
from apps.tenants.models import Tenant
from .models import (
    Charge,
    ChargeType,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentReceipt,
    PaymentReversal,
    PaymentStatus,
)
from .services import (
    RentScheduleGenerationError,
    generate_rent_schedule,
    reverse_payment,
)
from .tasks import generate_active_rent_schedules
from .receipt_service import issue_payment_receipt


User = get_user_model()


class ChargeModelTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Charge Organization")
        self.property = Property.objects.create(
            organization=self.organization,
            property_reference="CHG-001",
            property_name="Charge Test Property",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="CHG-TENANT-001",
            first_name="Ama",
            last_name="Mensah",
        )
        self.tenancy = self.create_tenancy()

    def create_tenancy(self, **overrides):
        values = {
            "organization": self.organization,
            "property": self.property,
            "tenant": self.tenant,
            "agreement_reference": "CHG-LEASE-001",
            "start_date": date(2026, 1, 1),
            "end_date": date(2026, 12, 31),
            "rent_amount": Decimal("2500.00"),
            "currency": "ghs",
            "payment_frequency": PaymentFrequency.MONTHLY,
            "payment_due_day": 5,
            "status": TenancyStatus.ACTIVE,
        }
        values.update(overrides)
        return Tenancy.objects.create(**values)

    def create_charge(self, **overrides):
        values = {
            "organization": self.organization,
            "tenancy": self.tenancy,
            "charge_type": ChargeType.RENT,
            "amount": Decimal("2500.00"),
            "due_date": date(2026, 2, 5),
            "billing_period_start": date(2026, 2, 1),
            "billing_period_end": date(2026, 2, 28),
        }
        values.update(overrides)
        return Charge.objects.create(**values)

    def test_charge_uses_tenancy_currency_and_supports_non_rent_obligations(self):
        rent = self.create_charge()
        deposit = self.create_charge(
            charge_type=ChargeType.DEPOSIT,
            amount=Decimal("5000.00"),
            due_date=date(2026, 1, 1),
            billing_period_start=None,
            billing_period_end=None,
        )

        self.assertEqual(rent.currency, "GHS")
        self.assertEqual(deposit.currency, "GHS")
        self.assertEqual(deposit.charge_type, ChargeType.DEPOSIT)

    def test_rejects_invalid_amount_period_and_duplicate_rent_period(self):
        with self.assertRaises(ValidationError):
            self.create_charge(amount=Decimal("0"))
        with self.assertRaises(ValidationError):
            self.create_charge(billing_period_end=date(2026, 1, 31))
        with self.assertRaises(ValidationError):
            self.create_charge(billing_period_end=date(2026, 1, 31), billing_period_start=date(2026, 2, 1))

        self.create_charge()
        with self.assertRaises(ValidationError):
            self.create_charge()

    def test_rejects_charge_linked_to_a_different_organization(self):
        other_organization = Organization.objects.create(name="Other Charge Organization")
        other_property = Property.objects.create(
            organization=other_organization,
            property_reference="CHG-OTHER-001",
            property_name="Other Charge Property",
        )
        other_tenant = Tenant.objects.create(
            organization=other_organization,
            tenant_reference="CHG-OTHER-TENANT",
            first_name="Kofi",
            last_name="Boateng",
        )
        other_tenancy = self.create_tenancy(
            organization=other_organization,
            property=other_property,
            tenant=other_tenant,
            agreement_reference="CHG-OTHER-LEASE",
        )

        with self.assertRaises(ValidationError):
            self.create_charge(tenancy=other_tenancy)


class ChargeAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="BSK Charge Management")
        self.other_organization = Organization.objects.create(name="Other Charge Management")
        self.user = User.objects.create_user(
            email="finance@example.com",
            password="Secure-test-password-2026",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)
        self.membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.FINANCE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.tenancy = self.create_tenancy(
            self.organization,
            "API-LEASE-001",
            "API-TENANT-001",
        )

    @staticmethod
    def create_tenancy(organization, agreement_reference, tenant_reference):
        property_record = Property.objects.create(
            organization=organization,
            property_reference=f"PROP-{agreement_reference}",
            property_name="API Charge Property",
        )
        tenant = Tenant.objects.create(
            organization=organization,
            tenant_reference=tenant_reference,
            first_name="Ama",
            last_name="Mensah",
        )
        return Tenancy.objects.create(
            organization=organization,
            property=property_record,
            tenant=tenant,
            agreement_reference=agreement_reference,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            status=TenancyStatus.ACTIVE,
        )

    def rent_payload(self, **overrides):
        payload = {
            "tenancy": str(self.tenancy.id),
            "charge_type": ChargeType.RENT,
            "amount": "2500.00",
            "due_date": "2026-02-05",
            "billing_period_start": "2026-02-01",
            "billing_period_end": "2026-02-28",
        }
        payload.update(overrides)
        return payload

    def test_finance_officer_can_create_filter_update_and_soft_delete_charge(self):
        create_response = self.client.post(
            "/api/v1/charges/",
            self.rent_payload(),
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        data = create_response.data["data"]
        charge_id = data["id"]
        self.assertEqual(data["currency"], "GHS")
        self.assertEqual(data["tenancy_reference"], "API-LEASE-001")
        self.assertEqual(data["tenant_reference"], "API-TENANT-001")

        list_response = self.client.get("/api/v1/charges/?charge_type=RENT")
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)

        update_response = self.client.patch(
            f"/api/v1/charges/{charge_id}/",
            {"amount": "2600.00"},
            format="json",
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["data"]["amount"], "2600.00")

        delete_response = self.client.delete(f"/api/v1/charges/{charge_id}/")
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(Charge.objects.filter(pk=charge_id).exists())
        self.assertTrue(Charge.all_objects.filter(pk=charge_id, is_deleted=True).exists())

    def test_api_rejects_duplicate_rent_periods_and_invalid_billing_period(self):
        first_response = self.client.post(
            "/api/v1/charges/",
            self.rent_payload(),
            format="json",
        )
        duplicate_response = self.client.post(
            "/api/v1/charges/",
            self.rent_payload(),
            format="json",
        )
        invalid_period_response = self.client.post(
            "/api/v1/charges/",
            self.rent_payload(billing_period_end="2026-01-31"),
            format="json",
        )

        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("billing_period_start", duplicate_response.data["errors"])
        self.assertEqual(invalid_period_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("billing_period_end", invalid_period_response.data["errors"])

    def test_charge_data_is_organization_scoped_and_finance_role_gated(self):
        other_tenancy = self.create_tenancy(
            self.other_organization,
            "OTHER-LEASE-001",
            "OTHER-TENANT-001",
        )
        other_charge = Charge.objects.create(
            organization=self.other_organization,
            tenancy=other_tenancy,
            charge_type=ChargeType.DEPOSIT,
            amount=Decimal("1000.00"),
            due_date=date(2026, 1, 1),
        )
        response = self.client.get("/api/v1/charges/")
        other_detail = self.client.get(f"/api/v1/charges/{other_charge.id}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["count"], 0)
        self.assertEqual(other_detail.status_code, status.HTTP_404_NOT_FOUND)

        self.membership.role = MembershipRole.PROPERTY_MANAGER
        self.membership.save(update_fields=["role"])
        denied_list = self.client.get("/api/v1/charges/")
        denied_create = self.client.post(
            "/api/v1/charges/",
            self.rent_payload(),
            format="json",
        )
        self.assertEqual(denied_list.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(denied_create.status_code, status.HTTP_403_FORBIDDEN)

    def test_tenancy_activation_generates_rent_charges(self):
        self.membership.role = MembershipRole.ORG_ADMIN
        self.membership.save(update_fields=["role"])
        self.tenancy.status = TenancyStatus.PENDING_ACTIVATION
        self.tenancy.save(update_fields=["status"])

        response = self.client.post(
            f"/api/v1/tenancies/{self.tenancy.id}/activate/",
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        charges = Charge.objects.filter(tenancy=self.tenancy, charge_type=ChargeType.RENT)
        self.assertEqual(charges.count(), 12)
        self.assertEqual(
            charges.order_by("billing_period_start").first().billing_period_start,
            date(2026, 1, 1),
        )


class RentScheduleTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Rent Schedule Organization")
        self.tenancy = self.create_tenancy(
            "SCHEDULE-001",
            PaymentFrequency.MONTHLY,
            date(2026, 1, 31),
            date(2026, 3, 30),
        )

    def create_tenancy(self, reference, frequency, start_date, end_date):
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference=f"PROP-{reference}",
            property_name=f"Property {reference}",
        )
        tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference=f"TENANT-{reference}",
            first_name="Ama",
            last_name="Mensah",
        )
        return Tenancy.objects.create(
            organization=self.organization,
            property=property_record,
            tenant=tenant,
            agreement_reference=reference,
            start_date=start_date,
            end_date=end_date,
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=frequency,
            payment_due_day=5,
            status=TenancyStatus.ACTIVE,
        )

    def test_monthly_periods_follow_tenancy_anchor_and_generation_is_idempotent(self):
        first_result = generate_rent_schedule(self.tenancy)
        second_result = generate_rent_schedule(self.tenancy)
        charges = list(
            Charge.objects.filter(tenancy=self.tenancy).order_by("billing_period_start")
        )

        self.assertEqual(first_result.created_count, 2)
        self.assertEqual(first_result.existing_count, 0)
        self.assertEqual(second_result.created_count, 0)
        self.assertEqual(second_result.existing_count, 2)
        self.assertEqual(
            [
                (charge.billing_period_start, charge.billing_period_end)
                for charge in charges
            ],
            [
                (date(2026, 1, 31), date(2026, 2, 27)),
                (date(2026, 2, 28), date(2026, 3, 30)),
            ],
        )
        self.assertTrue(all(charge.amount == Decimal("2500.00") for charge in charges))
        self.assertEqual(charges[0].due_date, date(2026, 1, 31))
        self.assertEqual(charges[1].due_date, date(2026, 2, 28))

    def test_supported_frequencies_create_complete_and_truncated_periods(self):
        cases = [
            (
                "DAILY",
                PaymentFrequency.DAILY,
                date(2026, 1, 1),
                date(2026, 1, 3),
                [
                    (date(2026, 1, 1), date(2026, 1, 1)),
                    (date(2026, 1, 2), date(2026, 1, 2)),
                    (date(2026, 1, 3), date(2026, 1, 3)),
                ],
            ),
            (
                "WEEKLY",
                PaymentFrequency.WEEKLY,
                date(2026, 1, 1),
                date(2026, 1, 14),
                [
                    (date(2026, 1, 1), date(2026, 1, 7)),
                    (date(2026, 1, 8), date(2026, 1, 14)),
                ],
            ),
            (
                "QUARTERLY",
                PaymentFrequency.QUARTERLY,
                date(2026, 1, 1),
                date(2026, 7, 31),
                [
                    (date(2026, 1, 1), date(2026, 3, 31)),
                    (date(2026, 4, 1), date(2026, 6, 30)),
                    (date(2026, 7, 1), date(2026, 7, 31)),
                ],
            ),
            (
                "HALF-YEARLY",
                PaymentFrequency.HALF_YEARLY,
                date(2026, 1, 1),
                date(2026, 12, 31),
                [
                    (date(2026, 1, 1), date(2026, 6, 30)),
                    (date(2026, 7, 1), date(2026, 12, 31)),
                ],
            ),
            (
                "YEARLY",
                PaymentFrequency.YEARLY,
                date(2026, 1, 1),
                date(2026, 12, 31),
                [(date(2026, 1, 1), date(2026, 12, 31))],
            ),
        ]

        for reference, frequency, start_date, end_date, expected_periods in cases:
            with self.subTest(frequency=frequency):
                tenancy = self.create_tenancy(
                    f"SCHEDULE-{reference}",
                    frequency,
                    start_date,
                    end_date,
                )
                generate_rent_schedule(tenancy)
                actual_periods = list(
                    Charge.objects.filter(tenancy=tenancy)
                    .order_by("billing_period_start")
                    .values_list("billing_period_start", "billing_period_end")
                )
                self.assertEqual(actual_periods, expected_periods)

    def test_open_ended_schedule_is_generated_twelve_months_ahead(self):
        self.tenancy.end_date = None
        self.tenancy.save(update_fields=["end_date"])

        with patch("apps.finances.services.timezone.localdate", return_value=date(2026, 1, 15)):
            result = generate_rent_schedule(self.tenancy)

        self.assertEqual(result.through_date, date(2027, 1, 31))
        self.assertEqual(result.created_count, 13)

    def test_custom_frequency_returns_clear_error_without_partial_charges(self):
        self.tenancy.payment_frequency = PaymentFrequency.CUSTOM
        self.tenancy.save(update_fields=["payment_frequency"])

        with self.assertRaises(RentScheduleGenerationError) as raised:
            generate_rent_schedule(self.tenancy)

        self.assertIn("payment_frequency", raised.exception.errors)
        self.assertFalse(Charge.objects.filter(tenancy=self.tenancy).exists())

    def test_daily_task_fills_schedules_idempotently_and_reports_unsupported_terms(self):
        self.tenancy.status = TenancyStatus.EXPIRED
        self.tenancy.save(update_fields=["status"])
        open_ended = self.create_tenancy(
            "SCHEDULE-OPEN",
            PaymentFrequency.MONTHLY,
            date(2026, 1, 1),
            None,
        )
        custom = self.create_tenancy(
            "SCHEDULE-CUSTOM",
            PaymentFrequency.CUSTOM,
            date(2026, 1, 1),
            None,
        )

        with patch("apps.finances.services.timezone.localdate", return_value=date(2026, 1, 15)):
            first_run = generate_active_rent_schedules.run()
            second_run = generate_active_rent_schedules.run()

        self.assertEqual(first_run["processed_count"], 1)
        self.assertEqual(first_run["created_count"], 13)
        self.assertEqual(first_run["errors"][0]["tenancy_id"], str(custom.id))
        self.assertEqual(second_run["created_count"], 0)
        self.assertEqual(Charge.objects.filter(tenancy=open_ended).count(), 13)


class PaymentModelTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Payment Organization")
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference="PAY-MODEL-001",
            property_name="Payment Test Property",
        )
        self.tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="PAY-MODEL-TENANT",
            first_name="Ama",
            last_name="Mensah",
        )
        self.tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=property_record,
            tenant=self.tenant,
            agreement_reference="PAY-MODEL-LEASE",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("2500.00"),
            currency="ghs",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            status=TenancyStatus.ACTIVE,
        )

    def create_payment(self, **overrides):
        values = {
            "organization": self.organization,
            "tenant": self.tenant,
            "tenancy": self.tenancy,
            "amount": Decimal("500.00"),
            "payment_method": PaymentMethod.MOBILE_MONEY,
            "payment_date": date(2026, 2, 5),
            "transaction_reference": "  MOMO-REF-001  ",
        }
        values.update(overrides)
        return Payment.objects.create(**values)

    def test_payment_generates_reference_inherits_currency_and_defaults_completed(self):
        payment = self.create_payment()

        self.assertTrue(payment.payment_reference.startswith("PAY-"))
        self.assertEqual(payment.currency, "GHS")
        self.assertEqual(payment.transaction_reference, "MOMO-REF-001")
        self.assertEqual(payment.payment_status, PaymentStatus.COMPLETED)

    def test_reversed_status_requires_an_audit_record(self):
        with self.assertRaises(ValidationError):
            self.create_payment(
                payment_status=PaymentStatus.REVERSED,
                transaction_reference="",
            )

    def test_rejects_nonpositive_amount_wrong_tenant_and_duplicate_external_reference(self):
        with self.assertRaises(ValidationError):
            self.create_payment(amount=Decimal("0"))

        another_tenant = Tenant.objects.create(
            organization=self.organization,
            tenant_reference="PAY-MODEL-OTHER-TENANT",
            first_name="Kofi",
            last_name="Boateng",
        )
        with self.assertRaises(ValidationError):
            self.create_payment(tenant=another_tenant)

        self.create_payment()
        with self.assertRaises(ValidationError):
            self.create_payment()


class PaymentAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="BSK Payment Management")
        self.other_organization = Organization.objects.create(name="Other Payment Management")
        self.user = User.objects.create_user(
            email="payment-finance@example.com",
            password="Secure-test-password-2026",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)
        self.membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.FINANCE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.tenancy = self.create_tenancy(
            self.organization,
            "PAY-API-LEASE-001",
            "PAY-API-TENANT-001",
        )

    @staticmethod
    def create_tenancy(organization, agreement_reference, tenant_reference):
        property_record = Property.objects.create(
            organization=organization,
            property_reference=f"PROP-{agreement_reference}",
            property_name="API Payment Property",
        )
        tenant = Tenant.objects.create(
            organization=organization,
            tenant_reference=tenant_reference,
            first_name="Ama",
            last_name="Mensah",
        )
        return Tenancy.objects.create(
            organization=organization,
            property=property_record,
            tenant=tenant,
            agreement_reference=agreement_reference,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            status=TenancyStatus.ACTIVE,
        )

    def payment_payload(self, **overrides):
        payload = {
            "tenancy": str(self.tenancy.id),
            "amount": "500.00",
            "payment_method": PaymentMethod.MOBILE_MONEY,
            "payment_date": "2026-02-05",
            "transaction_reference": "MOMO-API-001",
            "notes": "Received from tenant",
        }
        payload.update(overrides)
        return payload

    def test_finance_officer_can_record_and_view_immutable_payment(self):
        create_response = self.client.post(
            "/api/v1/payments/",
            self.payment_payload(
                payment_reference="UNTRUSTED-REFERENCE",
                payment_status=PaymentStatus.REVERSED,
                currency="USD",
                recorded_by=str(self.user.id),
            ),
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        data = create_response.data["data"]
        payment_id = data["id"]
        payment = Payment.objects.get(pk=payment_id)
        self.assertNotEqual(data["payment_reference"], "UNTRUSTED-REFERENCE")
        self.assertTrue(data["payment_reference"].startswith("PAY-"))
        self.assertEqual(data["payment_status"], PaymentStatus.COMPLETED)
        self.assertEqual(data["currency"], "GHS")
        self.assertEqual(data["tenant_reference"], "PAY-API-TENANT-001")
        self.assertEqual(data["recorded_by_email"], self.user.email)

        list_response = self.client.get(
            "/api/v1/payments/?payment_method=MOBILE_MONEY&search=MOMO-API-001"
        )
        detail_response = self.client.get(f"/api/v1/payments/{payment_id}/")
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            detail_response.data["data"]["payment_reference"],
            data["payment_reference"],
        )

        update_response = self.client.patch(
            f"/api/v1/payments/{payment_id}/",
            {"amount": "900.00"},
            format="json",
        )
        delete_response = self.client.delete(f"/api/v1/payments/{payment_id}/")
        self.assertEqual(update_response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(delete_response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(Payment.objects.get(pk=payment_id).amount, Decimal("500.00"))

    def test_payment_api_rejects_invalid_and_duplicate_transactions(self):
        invalid_amount = self.client.post(
            "/api/v1/payments/",
            self.payment_payload(amount="0"),
            format="json",
        )
        first = self.client.post(
            "/api/v1/payments/",
            self.payment_payload(),
            format="json",
        )
        duplicate = self.client.post(
            "/api/v1/payments/",
            self.payment_payload(),
            format="json",
        )
        invalid_method = self.client.post(
            "/api/v1/payments/",
            self.payment_payload(payment_method="ONLINE_CARD"),
            format="json",
        )

        self.assertEqual(invalid_amount.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("amount", invalid_amount.data["errors"])
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("transaction_reference", duplicate.data["errors"])
        self.assertEqual(invalid_method.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("payment_method", invalid_method.data["errors"])

    def test_completed_payment_can_be_reversed_once_with_immutable_audit(self):
        created = self.client.post(
            "/api/v1/payments/",
            self.payment_payload(),
            format="json",
        )
        payment_id = created.data["data"]["id"]

        blank_reason = self.client.post(
            f"/api/v1/payments/{payment_id}/reverse/",
            {"reason": "   "},
            format="json",
        )
        self.assertEqual(blank_reason.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            Payment.objects.get(pk=payment_id).payment_status,
            PaymentStatus.COMPLETED,
        )

        response = self.client.post(
            f"/api/v1/payments/{payment_id}/reverse/",
            {"reason": "  Duplicate transaction  "},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        audit = PaymentReversal.objects.get(payment_id=payment_id)
        payment = Payment.objects.get(pk=payment_id)
        self.assertEqual(audit.reason, "Duplicate transaction")
        self.assertEqual(audit.reversed_by, self.user)
        self.assertIsNotNone(audit.reversed_at)
        self.assertEqual(payment.payment_status, PaymentStatus.REVERSED)
        self.assertEqual(
            response.data["data"]["payment_reference"],
            payment.payment_reference,
        )

        detail = self.client.get(f"/api/v1/payments/{payment_id}/")
        self.assertEqual(detail.data["data"]["reversal"]["reason"], audit.reason)
        repeated = self.client.post(
            f"/api/v1/payments/{payment_id}/reverse/",
            {"reason": "Attempt to reverse twice"},
            format="json",
        )
        self.assertEqual(repeated.status_code, status.HTTP_400_BAD_REQUEST)

        audit.reason = "Changed reason"
        with self.assertRaises(ValidationError):
            audit.save()
        with self.assertRaises(ValidationError):
            audit.delete()
        payment.payment_status = PaymentStatus.COMPLETED
        with self.assertRaises(ValidationError):
            payment.save(update_fields=["payment_status"])

    def test_only_completed_payments_can_be_reversed_and_role_is_enforced(self):
        created = self.client.post(
            "/api/v1/payments/",
            self.payment_payload(),
            format="json",
        )
        payment_id = created.data["data"]["id"]
        payment = Payment.objects.get(pk=payment_id)
        payment.payment_status = PaymentStatus.PENDING
        payment.save(update_fields=["payment_status"])

        pending_reversal = self.client.post(
            f"/api/v1/payments/{payment_id}/reverse/",
            {"reason": "Incorrectly marked received"},
            format="json",
        )
        self.assertEqual(
            pending_reversal.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertFalse(PaymentReversal.objects.filter(payment=payment).exists())

        self.membership.role = MembershipRole.PROPERTY_MANAGER
        self.membership.save(update_fields=["role"])
        denied = self.client.post(
            f"/api/v1/payments/{payment_id}/reverse/",
            {"reason": "Unauthorized"},
            format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

    def test_receipt_issue_is_idempotent_and_pdf_contains_receipt_content(self):
        created = self.client.post(
            "/api/v1/payments/",
            self.payment_payload(),
            format="json",
        )
        payment_id = created.data["data"]["id"]
        charge = Charge.objects.create(
            organization=self.organization,
            tenancy=self.tenancy,
            charge_type=ChargeType.SERVICE_CHARGE,
            description="Water service",
            amount=Decimal("250.00"),
            currency="GHS",
            due_date=date(2026, 2, 1),
        )
        allocation = self.client.post(
            "/api/v1/payment-allocations/",
            {
                "payment": payment_id,
                "charge": str(charge.id),
                "allocated_amount": "200.00",
            },
            format="json",
        )
        self.assertEqual(allocation.status_code, status.HTTP_201_CREATED)

        response = self.client.post(
            "/api/v1/receipts/",
            {"payment": payment_id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        receipt_data = response.data["data"]["receipt_data"]
        self.assertTrue(response.data["data"]["receipt_number"].startswith("RCT-"))
        self.assertEqual(receipt_data["organization"]["name"], self.organization.name)
        self.assertEqual(receipt_data["tenant"]["reference"], "PAY-API-TENANT-001")
        self.assertEqual(receipt_data["property"]["reference"], "PROP-PAY-API-LEASE-001")
        self.assertEqual(receipt_data["payment"]["amount"], "500.00")
        self.assertEqual(receipt_data["allocations"][0]["description"], "Water service")
        self.assertEqual(receipt_data["allocations"][0]["amount"], "200.00")
        self.assertEqual(receipt_data["allocations"][0]["outstanding_balance"], "50.00")
        self.assertEqual(receipt_data["unallocated_amount"], "300.00")
        self.assertEqual(receipt_data["tenancy_outstanding_balance"], "50.00")

        duplicate = self.client.post(
            "/api/v1/receipts/",
            {"payment": payment_id},
            format="json",
        )
        self.assertEqual(duplicate.status_code, status.HTTP_200_OK)
        self.assertEqual(duplicate.data["data"]["id"], response.data["data"]["id"])
        self.assertEqual(PaymentReceipt.objects.count(), 1)

        receipt_id = response.data["data"]["id"]
        download = self.client.get(f"/api/v1/receipts/{receipt_id}/download/")
        pdf = b"".join(download.streaming_content)
        self.assertEqual(download.status_code, status.HTTP_200_OK)
        self.assertEqual(download["Content-Type"], "application/pdf")
        self.assertIn("attachment", download["Content-Disposition"])
        self.assertIn("private, no-store", download["Cache-Control"])
        self.assertTrue(pdf.startswith(b"%PDF-"))

        receipt = PaymentReceipt.objects.get(pk=receipt_id)
        receipt.receipt_data = {}
        with self.assertRaises(ValidationError):
            receipt.save()
        with self.assertRaises(ValidationError):
            receipt.delete()

    def test_receipts_require_completed_payments_and_are_tenant_scoped(self):
        pending_payment = Payment.objects.create(
            organization=self.organization,
            tenant=self.tenancy.tenant,
            tenancy=self.tenancy,
            amount=Decimal("50.00"),
            payment_method=PaymentMethod.CASH,
            payment_date=date(2026, 2, 5),
            payment_status=PaymentStatus.PENDING,
        )
        pending_receipt = self.client.post(
            "/api/v1/receipts/",
            {"payment": str(pending_payment.id)},
            format="json",
        )
        self.assertEqual(
            pending_receipt.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertFalse(PaymentReceipt.objects.exists())

        other_tenancy = self.create_tenancy(
            self.organization,
            "PAY-RECEIPT-OTHER-LEASE",
            "PAY-RECEIPT-OTHER-TENANT",
        )
        own_payment = Payment.objects.create(
            organization=self.organization,
            tenant=self.tenancy.tenant,
            tenancy=self.tenancy,
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.CASH,
            payment_date=date(2026, 2, 6),
        )
        other_payment = Payment.objects.create(
            organization=self.organization,
            tenant=other_tenancy.tenant,
            tenancy=other_tenancy,
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.CASH,
            payment_date=date(2026, 2, 6),
        )
        own_receipt, _ = issue_payment_receipt(
            organization_id=self.organization.id,
            payment_id=own_payment.id,
            issued_by=self.user,
        )
        other_receipt, _ = issue_payment_receipt(
            organization_id=self.organization.id,
            payment_id=other_payment.id,
            issued_by=self.user,
        )

        resident = User.objects.create_user(
            email="receipt-tenant@example.com",
            password="Secure-test-password-2026",
        )
        self.tenancy.tenant.user = resident
        self.tenancy.tenant.save(update_fields=["user"])
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=resident,
            role=MembershipRole.TENANT,
            status=MembershipStatus.ACTIVE,
        )
        resident_token, _ = Token.objects.get_or_create(user=resident)
        resident_client = APIClient()
        resident_client.credentials(
            HTTP_AUTHORIZATION=f"Token {resident_token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        list_response = resident_client.get("/api/v1/receipts/")
        own_detail = resident_client.get(f"/api/v1/receipts/{own_receipt.id}/")
        other_detail = resident_client.get(f"/api/v1/receipts/{other_receipt.id}/")
        denied_issue = resident_client.post(
            "/api/v1/receipts/",
            {"payment": str(own_payment.id)},
            format="json",
        )
        self.assertEqual(list_response.data["data"]["count"], 1)
        self.assertEqual(own_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(other_detail.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(denied_issue.status_code, status.HTTP_403_FORBIDDEN)

    def test_payment_records_are_organization_scoped_and_finance_role_gated(self):
        other_tenancy = self.create_tenancy(
            self.other_organization,
            "PAY-OTHER-LEASE",
            "PAY-OTHER-TENANT",
        )
        other_payment = Payment.objects.create(
            organization=self.other_organization,
            tenant=other_tenancy.tenant,
            tenancy=other_tenancy,
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.CASH,
            payment_date=date(2026, 1, 1),
        )

        list_response = self.client.get("/api/v1/payments/")
        detail_response = self.client.get(f"/api/v1/payments/{other_payment.id}/")
        reversal_response = self.client.post(
            f"/api/v1/payments/{other_payment.id}/reverse/",
            {"reason": "Cross-organization attempt"},
            format="json",
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 0)
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(reversal_response.status_code, status.HTTP_404_NOT_FOUND)

        self.membership.role = MembershipRole.PROPERTY_MANAGER
        self.membership.save(update_fields=["role"])
        denied_response = self.client.post(
            "/api/v1/payments/",
            self.payment_payload(),
            format="json",
        )
        self.assertEqual(denied_response.status_code, status.HTTP_403_FORBIDDEN)


class PaymentAllocationAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="Allocation Management")
        self.other_organization = Organization.objects.create(
            name="Other Allocation Management"
        )
        self.user = User.objects.create_user(
            email="allocation-finance@example.com",
            password="Secure-test-password-2026",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)
        self.membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.FINANCE_OFFICER,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.tenancy = self.create_tenancy(
            self.organization,
            "ALLOC-LEASE-001",
            "ALLOC-TENANT-001",
        )
        self.charge = self.create_charge(self.tenancy, "ALLOC-CHARGE-001", "1000.00")

    @staticmethod
    def create_tenancy(organization, agreement_reference, tenant_reference):
        property_record = Property.objects.create(
            organization=organization,
            property_reference=f"PROP-{agreement_reference}",
            property_name="Allocation Test Property",
        )
        tenant = Tenant.objects.create(
            organization=organization,
            tenant_reference=tenant_reference,
            first_name="Ama",
            last_name="Mensah",
        )
        return Tenancy.objects.create(
            organization=organization,
            property=property_record,
            tenant=tenant,
            agreement_reference=agreement_reference,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("2500.00"),
            currency="GHS",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            status=TenancyStatus.ACTIVE,
        )

    def create_charge(self, tenancy, reference, amount):
        return Charge.objects.create(
            organization=tenancy.organization,
            tenancy=tenancy,
            charge_type=ChargeType.SERVICE_CHARGE,
            description=reference,
            amount=Decimal(amount),
            due_date=date(2026, 3, 1),
        )

    def create_payment(self, tenancy, amount, reference):
        return Payment.objects.create(
            organization=tenancy.organization,
            tenant=tenancy.tenant,
            tenancy=tenancy,
            amount=Decimal(amount),
            payment_method=PaymentMethod.BANK_TRANSFER,
            payment_date=date(2026, 3, 1),
            transaction_reference=reference,
        )

    def allocate(self, payment, charge, amount):
        return self.client.post(
            "/api/v1/payment-allocations/",
            {
                "payment": str(payment.id),
                "charge": str(charge.id),
                "allocated_amount": amount,
            },
            format="json",
        )

    def test_payment_can_be_split_across_charges_and_charges_paid_partially(self):
        second_charge = self.create_charge(
            self.tenancy,
            "ALLOC-CHARGE-002",
            "500.00",
        )
        first_payment = self.create_payment(
            self.tenancy,
            "600.00",
            "ALLOC-TX-001",
        )
        second_payment = self.create_payment(
            self.tenancy,
            "600.00",
            "ALLOC-TX-002",
        )

        first_allocation = self.allocate(first_payment, self.charge, "400.00")
        split_allocation = self.allocate(first_payment, second_charge, "200.00")
        partial_allocation = self.allocate(second_payment, self.charge, "600.00")

        self.assertEqual(first_allocation.status_code, status.HTTP_201_CREATED)
        self.assertEqual(split_allocation.status_code, status.HTTP_201_CREATED)
        self.assertEqual(partial_allocation.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            first_allocation.data["data"]["payment_reference"],
            first_payment.payment_reference,
        )
        self.assertEqual(
            first_allocation.data["data"]["allocated_amount"],
            "400.00",
        )
        self.assertEqual(
            PaymentAllocation.objects.filter(payment=first_payment).count(),
            2,
        )
        self.assertEqual(
            PaymentAllocation.objects.filter(charge=self.charge).count(),
            2,
        )

    def test_rejects_allocation_above_payment_or_charge_balance(self):
        first_payment = self.create_payment(
            self.tenancy,
            "400.00",
            "ALLOC-LIMIT-TX-001",
        )
        excessive_payment_allocation = self.allocate(
            first_payment,
            self.charge,
            "401.00",
        )

        second_payment = self.create_payment(
            self.tenancy,
            "800.00",
            "ALLOC-LIMIT-TX-002",
        )
        valid_allocation = self.allocate(second_payment, self.charge, "800.00")
        third_payment = self.create_payment(
            self.tenancy,
            "300.00",
            "ALLOC-LIMIT-TX-003",
        )
        excessive_charge_allocation = self.allocate(
            third_payment,
            self.charge,
            "201.00",
        )

        self.assertEqual(
            excessive_payment_allocation.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertIn(
            "allocated_amount",
            excessive_payment_allocation.data["errors"],
        )
        self.assertEqual(valid_allocation.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            excessive_charge_allocation.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            PaymentAllocation.objects.filter(charge=self.charge).count(),
            1,
        )

    def test_rejects_duplicate_allocation_mismatched_tenancy_and_unconfirmed_payment(self):
        payment = self.create_payment(
            self.tenancy,
            "700.00",
            "ALLOC-CHECK-TX-001",
        )
        first = self.allocate(payment, self.charge, "300.00")
        duplicate = self.allocate(payment, self.charge, "100.00")

        other_tenancy = self.create_tenancy(
            self.organization,
            "ALLOC-LEASE-002",
            "ALLOC-TENANT-002",
        )
        other_charge = self.create_charge(
            other_tenancy,
            "ALLOC-OTHER-CHARGE",
            "500.00",
        )
        mismatched = self.allocate(payment, other_charge, "100.00")

        unconfirmed_payment = self.create_payment(
            self.tenancy,
            "200.00",
            "ALLOC-CHECK-TX-002",
        )
        unconfirmed_payment.payment_status = PaymentStatus.PENDING
        unconfirmed_payment.save(update_fields=["payment_status"])
        unconfirmed = self.allocate(unconfirmed_payment, self.charge, "100.00")

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(mismatched.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("charge", mismatched.data["errors"])
        self.assertEqual(unconfirmed.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("payment", unconfirmed.data["errors"])

    def test_allocations_are_org_scoped_read_only_and_role_gated(self):
        payment = self.create_payment(
            self.tenancy,
            "500.00",
            "ALLOC-SCOPE-TX-001",
        )
        allocation_response = self.allocate(payment, self.charge, "250.00")
        allocation_id = allocation_response.data["data"]["id"]
        list_response = self.client.get("/api/v1/payment-allocations/?search=ALLOC-LEASE-001")
        detail_response = self.client.get(
            f"/api/v1/payment-allocations/{allocation_id}/"
        )

        self.assertEqual(allocation_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 1)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)

        update_response = self.client.patch(
            f"/api/v1/payment-allocations/{allocation_id}/",
            {"allocated_amount": "300.00"},
            format="json",
        )
        delete_response = self.client.delete(
            f"/api/v1/payment-allocations/{allocation_id}/"
        )
        self.assertEqual(
            update_response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            delete_response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        charge_delete_response = self.client.delete(
            f"/api/v1/charges/{self.charge.id}/"
        )
        self.assertEqual(
            charge_delete_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertTrue(Charge.objects.filter(pk=self.charge.id).exists())

        other_tenancy = self.create_tenancy(
            self.other_organization,
            "ALLOC-OTHER-ORG-LEASE",
            "ALLOC-OTHER-ORG-TENANT",
        )
        other_charge = self.create_charge(
            other_tenancy,
            "ALLOC-OTHER-ORG-CHARGE",
            "100.00",
        )
        other_payment = self.create_payment(
            other_tenancy,
            "100.00",
            "ALLOC-OTHER-ORG-TX",
        )
        self.assertEqual(
            self.allocate(other_payment, other_charge, "50.00").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.membership.role = MembershipRole.PROPERTY_MANAGER
        self.membership.save(update_fields=["role"])
        denied = self.client.get("/api/v1/payment-allocations/")
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

    def test_charge_tenancy_and_tenant_balances_use_completed_allocations(self):
        second_charge = self.create_charge(
            self.tenancy,
            "ALLOC-BALANCE-CHARGE-002",
            "500.00",
        )
        first_payment = self.create_payment(
            self.tenancy,
            "600.00",
            "ALLOC-BALANCE-TX-001",
        )
        second_payment = self.create_payment(
            self.tenancy,
            "500.00",
            "ALLOC-BALANCE-TX-002",
        )
        self.allocate(first_payment, self.charge, "400.00")
        self.allocate(first_payment, second_charge, "200.00")
        self.allocate(second_payment, self.charge, "500.00")
        reverse_payment(
            organization_id=self.organization.id,
            payment_id=second_payment.id,
            reason="Duplicate transaction",
            reversed_by=self.user,
        )

        charge_response = self.client.get(
            f"/api/v1/balances/charges/?charge={self.charge.id}"
        )
        tenancy_response = self.client.get(
            f"/api/v1/balances/tenancies/?tenancy={self.tenancy.id}"
        )
        tenant_response = self.client.get(
            f"/api/v1/balances/tenants/?tenant={self.tenancy.tenant_id}"
        )

        self.assertEqual(charge_response.status_code, status.HTTP_200_OK)
        charge_balance = charge_response.data["data"]["results"][0]
        self.assertEqual(charge_balance["amount_charged"], "1000.00")
        self.assertEqual(charge_balance["amount_paid"], "400.00")
        self.assertEqual(charge_balance["outstanding_balance"], "600.00")

        self.assertEqual(tenancy_response.status_code, status.HTTP_200_OK)
        tenancy_balance = tenancy_response.data["data"]["results"][0]
        self.assertEqual(tenancy_balance["amount_charged"], "1500.00")
        self.assertEqual(tenancy_balance["amount_paid"], "600.00")
        self.assertEqual(tenancy_balance["outstanding_balance"], "900.00")

        self.assertEqual(tenant_response.status_code, status.HTTP_200_OK)
        tenant_balance = tenant_response.data["data"]["results"][0]
        self.assertEqual(tenant_balance["amount_charged"], "1500.00")
        self.assertEqual(tenant_balance["amount_paid"], "600.00")
        self.assertEqual(tenant_balance["outstanding_balance"], "900.00")

        replacement_payment = self.create_payment(
            self.tenancy,
            "500.00",
            "ALLOC-BALANCE-TX-003",
        )
        replacement_allocation = self.allocate(
            replacement_payment,
            self.charge,
            "500.00",
        )
        self.assertEqual(
            replacement_allocation.status_code,
            status.HTTP_201_CREATED,
        )

    def test_tenant_balance_rows_do_not_mix_currencies_and_are_org_scoped(self):
        usd_property = Property.objects.create(
            organization=self.organization,
            property_reference="ALLOC-USD-PROPERTY",
            property_name="USD Balance Property",
        )
        usd_tenancy = Tenancy.objects.create(
            organization=self.organization,
            property=usd_property,
            tenant=self.tenancy.tenant,
            agreement_reference="ALLOC-USD-LEASE",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("200.00"),
            currency="USD",
            payment_frequency=PaymentFrequency.MONTHLY,
            payment_due_day=5,
            status=TenancyStatus.ACTIVE,
        )
        self.create_charge(usd_tenancy, "ALLOC-USD-CHARGE", "200.00")
        deleted_charge = self.create_charge(
            usd_tenancy,
            "ALLOC-USD-DELETED-CHARGE",
            "900.00",
        )
        deleted_charge.is_deleted = True
        deleted_charge.save(update_fields=["is_deleted"])

        response = self.client.get(
            f"/api/v1/balances/tenants/?tenant={self.tenancy.tenant_id}"
        )
        rows = response.data["data"]["results"]

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual({row["currency"] for row in rows}, {"GHS", "USD"})
        self.assertEqual(
            {
                row["currency"]: row["outstanding_balance"]
                for row in rows
            },
            {"GHS": "1000.00", "USD": "200.00"},
        )
        charge_response = self.client.get(
            f"/api/v1/balances/charges/?tenancy={usd_tenancy.id}"
        )
        self.assertEqual(
            [row["description"] for row in charge_response.data["data"]["results"]],
            ["ALLOC-USD-CHARGE"],
        )

        other_tenancy = self.create_tenancy(
            self.other_organization,
            "ALLOC-OTHER-LEASE",
            "ALLOC-OTHER-TENANT",
        )
        self.create_charge(other_tenancy, "ALLOC-OTHER-CHARGE", "300.00")
        isolated_response = self.client.get(
            f"/api/v1/balances/tenancies/?tenancy={other_tenancy.id}"
        )
        self.assertEqual(isolated_response.data["data"]["results"], [])

        self.membership.role = MembershipRole.PROPERTY_MANAGER
        self.membership.save(update_fields=["role"])
        denied = self.client.get("/api/v1/balances/tenants/")
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)
