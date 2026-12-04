from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.test.utils import override_settings

from apps.finances.models import Charge, Payment, PaymentAllocation
from apps.organizations.models import Organization
from apps.ownership.models import PropertyOwner, PropertyOwnership
from apps.properties.models import Building, Estate, Property, PropertyUnit
from apps.tenancies.models import Tenancy
from apps.tenants.models import Tenant


class SeedDemoDataCommandTests(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_command_creates_realistic_records_and_is_idempotent(self):
        call_command("seed_demo_data", stdout=StringIO())
        first_counts = self.model_counts()

        call_command("seed_demo_data", stdout=StringIO())
        second_counts = self.model_counts()

        self.assertEqual(first_counts, second_counts)
        self.assertEqual(Organization.objects.count(), 2)
        self.assertEqual(Estate.objects.count(), 2)
        self.assertEqual(Building.objects.count(), 4)
        self.assertEqual(Property.objects.count(), 6)
        self.assertEqual(PropertyUnit.objects.count(), 4)
        self.assertEqual(PropertyOwner.objects.count(), 4)
        self.assertEqual(PropertyOwnership.objects.count(), 8)
        self.assertEqual(Tenant.objects.count(), 6)
        self.assertEqual(Tenancy.objects.count(), 6)
        self.assertEqual(Charge.objects.count(), 20)
        self.assertEqual(Payment.objects.count(), 4)
        self.assertEqual(PaymentAllocation.objects.count(), 4)

        self.assertEqual(
            set(Organization.objects.values_list("currency", flat=True)),
            {"GHS"},
        )
        self.assertEqual(
            set(Property.objects.values_list("country", flat=True)),
            {"Ghana"},
        )

    def test_seed_command_refuses_to_run_when_debug_is_disabled(self):
        with self.assertRaisesMessage(
            CommandError,
            "Demo data can only be seeded when DEBUG is enabled.",
        ):
            call_command("seed_demo_data", stdout=StringIO())

        self.assertEqual(Organization.objects.count(), 0)

    @staticmethod
    def model_counts():
        return (
            Organization.objects.count(),
            Estate.objects.count(),
            Building.objects.count(),
            Property.objects.count(),
            PropertyUnit.objects.count(),
            PropertyOwner.objects.count(),
            PropertyOwnership.objects.count(),
            Tenant.objects.count(),
            Tenancy.objects.count(),
            Charge.objects.count(),
            Payment.objects.count(),
            PaymentAllocation.objects.count(),
        )
