from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.finances.models import (
    Charge,
    ChargeType,
    Payment,
    PaymentAllocation,
    PaymentMethod,
    PaymentStatus,
)
from apps.organizations.models import Organization, OrganizationType
from apps.ownership.models import (
    PropertyOwner,
    PropertyOwnerType,
    PropertyOwnership,
)
from apps.properties.models import (
    Building,
    BuildingType,
    Estate,
    EstateType,
    Property,
    PropertyListingStatus,
    PropertyOccupancyStatus,
    PropertyType,
    PropertyUnit,
    PropertyUnitType,
)
from apps.tenancies.models import PaymentFrequency, Tenancy, TenancyStatus, TenancyType
from apps.tenants.models import Tenant


DEMO_ORGANIZATIONS = (
    {
        "key": "BSK",
        "name": "BSK City Developments",
        "slug": "bsk-city-demo",
        "organization_type": OrganizationType.PROPERTY_DEVELOPER,
        "estate": {
            "name": "BSK City Demonstration Estate",
            "reference_code": "BSK-DEMO-EST",
            "estate_type": EstateType.RESIDENTIAL,
            "location": "Demo Avenue, East Legon",
            "region": "Greater Accra",
            "city": "Accra",
        },
        "buildings": (
            {"name": "Block A", "code": "BSK-A", "type": BuildingType.RESIDENTIAL},
            {"name": "Block B", "code": "BSK-B", "type": BuildingType.MIXED_USE},
        ),
        "owners": (
            {
                "name": "Nana Yaa Mensah",
                "email": "nana.mensah@example.test",
                "type": PropertyOwnerType.INDIVIDUAL,
            },
            {
                "name": "Gold Coast Holdings Demo Ltd",
                "email": "ownership@bsk-demo.example.test",
                "type": PropertyOwnerType.COMPANY,
            },
        ),
        "tenants": (
            {
                "reference": "BSK-TEN-001",
                "first_name": "Ama",
                "last_name": "Owusu",
                "email": "ama.owusu@example.test",
                "phone": "+233 20 000 1001",
                "emergency_contact_name": "Kofi Owusu",
                "emergency_contact_phone": "+233 20 000 1002",
            },
            {
                "reference": "BSK-TEN-002",
                "first_name": "Kwame",
                "last_name": "Asare",
                "email": "kwame.asare@example.test",
                "phone": "+233 20 000 1003",
                "emergency_contact_name": "Abena Asare",
                "emergency_contact_phone": "+233 20 000 1004",
            },
            {
                "reference": "BSK-TEN-003",
                "first_name": "Efua",
                "last_name": "Boateng",
                "email": "efua.boateng@example.test",
                "phone": "+233 20 000 1005",
                "emergency_contact_name": "Yaw Boateng",
                "emergency_contact_phone": "+233 20 000 1006",
            },
        ),
        "properties": (
            {
                "reference": "BSK-DEMO-APT",
                "name": "BSK Demonstration Apartments",
                "building": "BSK-A",
                "type": PropertyType.APARTMENT,
                "occupancy": PropertyOccupancyStatus.OCCUPIED,
                "bedrooms": 2,
                "bathrooms": Decimal("2.0"),
                "floor_area": Decimal("112.00"),
                "units": (
                    {
                        "reference": "APT-101",
                        "name": "Apartment 101",
                        "status": PropertyOccupancyStatus.OCCUPIED,
                    },
                    {
                        "reference": "APT-102",
                        "name": "Apartment 102",
                        "status": PropertyOccupancyStatus.VACANT,
                    },
                ),
                "owners": (
                    ("nana.mensah@example.test", Decimal("60.00"), True),
                    ("ownership@bsk-demo.example.test", Decimal("40.00"), False),
                ),
            },
            {
                "reference": "BSK-DEMO-HOUSE",
                "name": "BSK Demonstration Townhouse",
                "building": "BSK-B",
                "type": PropertyType.HOUSE,
                "occupancy": PropertyOccupancyStatus.OCCUPIED,
                "bedrooms": 3,
                "bathrooms": Decimal("2.5"),
                "floor_area": Decimal("168.00"),
                "units": (),
                "owners": (("nana.mensah@example.test", Decimal("100.00"), True),),
            },
            {
                "reference": "BSK-DEMO-SHOP",
                "name": "BSK Demonstration Retail Space",
                "building": "BSK-B",
                "type": PropertyType.SHOP,
                "occupancy": PropertyOccupancyStatus.VACANT,
                "bedrooms": 0,
                "bathrooms": Decimal("1.0"),
                "floor_area": Decimal("54.00"),
                "units": (),
                "owners": (
                    ("ownership@bsk-demo.example.test", Decimal("100.00"), True),
                ),
            },
        ),
        "tenancies": (
            {
                "reference": "BSK-LEASE-APT101",
                "tenant": "BSK-TEN-001",
                "property": "BSK-DEMO-APT",
                "unit": "APT-101",
                "status": TenancyStatus.ACTIVE,
                "rent": Decimal("3200.00"),
                "end_days": 20,
                "payment_key": "APT101",
            },
            {
                "reference": "BSK-LEASE-HOUSE",
                "tenant": "BSK-TEN-002",
                "property": "BSK-DEMO-HOUSE",
                "unit": None,
                "status": TenancyStatus.ACTIVE,
                "rent": Decimal("4800.00"),
                "end_days": 180,
                "payment_key": "HOUSE",
            },
            {
                "reference": "BSK-LEASE-APT102",
                "tenant": "BSK-TEN-003",
                "property": "BSK-DEMO-APT",
                "unit": "APT-102",
                "status": TenancyStatus.DRAFT,
                "rent": Decimal("3000.00"),
                "end_days": 395,
                "payment_key": None,
            },
        ),
    },
    {
        "key": "ADOM",
        "name": "Adom Property Services",
        "slug": "adom-property-services-demo",
        "organization_type": OrganizationType.PROPERTY_MANAGEMENT_COMPANY,
        "estate": {
            "name": "Adom Ridge Demonstration Estate",
            "reference_code": "ADOM-DEMO-EST",
            "estate_type": EstateType.MIXED_USE,
            "location": "Demo Ridge Road, Ahodwo",
            "region": "Ashanti",
            "city": "Kumasi",
        },
        "buildings": (
            {"name": "Palm Court", "code": "ADOM-A", "type": BuildingType.RESIDENTIAL},
            {"name": "Cedar Court", "code": "ADOM-B", "type": BuildingType.MIXED_USE},
        ),
        "owners": (
            {
                "name": "Kofi Agyeman",
                "email": "kofi.agyeman@example.test",
                "type": PropertyOwnerType.INDIVIDUAL,
            },
            {
                "name": "Adom Portfolio Demo Ltd",
                "email": "ownership@adom-demo.example.test",
                "type": PropertyOwnerType.COMPANY,
            },
        ),
        "tenants": (
            {
                "reference": "ADOM-TEN-001",
                "first_name": "Abena",
                "last_name": "Osei",
                "email": "abena.osei@example.test",
                "phone": "+233 20 000 2001",
                "emergency_contact_name": "Kojo Osei",
                "emergency_contact_phone": "+233 20 000 2002",
            },
            {
                "reference": "ADOM-TEN-002",
                "first_name": "Yaw",
                "last_name": "Darko",
                "email": "yaw.darko@example.test",
                "phone": "+233 20 000 2003",
                "emergency_contact_name": "Akua Darko",
                "emergency_contact_phone": "+233 20 000 2004",
            },
            {
                "reference": "ADOM-TEN-003",
                "first_name": "Akosua",
                "last_name": "Frimpong",
                "email": "akosua.frimpong@example.test",
                "phone": "+233 20 000 2005",
                "emergency_contact_name": "Kwesi Frimpong",
                "emergency_contact_phone": "+233 20 000 2006",
            },
        ),
        "properties": (
            {
                "reference": "ADOM-DEMO-APT",
                "name": "Adom Demonstration Apartments",
                "building": "ADOM-A",
                "type": PropertyType.APARTMENT,
                "occupancy": PropertyOccupancyStatus.OCCUPIED,
                "bedrooms": 2,
                "bathrooms": Decimal("2.0"),
                "floor_area": Decimal("105.00"),
                "units": (
                    {
                        "reference": "PALM-1A",
                        "name": "Palm Court 1A",
                        "status": PropertyOccupancyStatus.OCCUPIED,
                    },
                    {
                        "reference": "PALM-1B",
                        "name": "Palm Court 1B",
                        "status": PropertyOccupancyStatus.VACANT,
                    },
                ),
                "owners": (
                    ("kofi.agyeman@example.test", Decimal("70.00"), True),
                    ("ownership@adom-demo.example.test", Decimal("30.00"), False),
                ),
            },
            {
                "reference": "ADOM-DEMO-HOUSE",
                "name": "Adom Demonstration Family Home",
                "building": "ADOM-B",
                "type": PropertyType.HOUSE,
                "occupancy": PropertyOccupancyStatus.OCCUPIED,
                "bedrooms": 4,
                "bathrooms": Decimal("3.0"),
                "floor_area": Decimal("205.00"),
                "units": (),
                "owners": (("kofi.agyeman@example.test", Decimal("100.00"), True),),
            },
            {
                "reference": "ADOM-DEMO-SHOP",
                "name": "Adom Demonstration Shop",
                "building": "ADOM-B",
                "type": PropertyType.SHOP,
                "occupancy": PropertyOccupancyStatus.VACANT,
                "bedrooms": 0,
                "bathrooms": Decimal("1.0"),
                "floor_area": Decimal("62.00"),
                "units": (),
                "owners": (
                    ("ownership@adom-demo.example.test", Decimal("100.00"), True),
                ),
            },
        ),
        "tenancies": (
            {
                "reference": "ADOM-LEASE-PALM1A",
                "tenant": "ADOM-TEN-001",
                "property": "ADOM-DEMO-APT",
                "unit": "PALM-1A",
                "status": TenancyStatus.ACTIVE,
                "rent": Decimal("2500.00"),
                "end_days": 25,
                "payment_key": "PALM1A",
            },
            {
                "reference": "ADOM-LEASE-HOME",
                "tenant": "ADOM-TEN-002",
                "property": "ADOM-DEMO-HOUSE",
                "unit": None,
                "status": TenancyStatus.ACTIVE,
                "rent": Decimal("4200.00"),
                "end_days": 210,
                "payment_key": "HOUSE",
            },
            {
                "reference": "ADOM-LEASE-PALM1B",
                "tenant": "ADOM-TEN-003",
                "property": "ADOM-DEMO-APT",
                "unit": "PALM-1B",
                "status": TenancyStatus.DRAFT,
                "rent": Decimal("2400.00"),
                "end_days": 400,
                "payment_key": None,
            },
        ),
    },
)


def month_start(value, offset):
    month_index = value.year * 12 + value.month - 1 + offset
    year, month = divmod(month_index, 12)
    return date(year, month + 1, 1)


class Command(BaseCommand):
    help = "Create idempotent Ghanaian-context demonstration data for two organizations."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data can only be seeded when DEBUG is enabled.")

        today = timezone.localdate()
        totals = {
            "organizations": 0,
            "estates": 0,
            "buildings": 0,
            "properties": 0,
            "units": 0,
            "owners": 0,
            "ownerships": 0,
            "tenants": 0,
            "tenancies": 0,
            "charges": 0,
            "payments": 0,
            "allocations": 0,
        }

        for organization_data in DEMO_ORGANIZATIONS:
            existing_organization = Organization.all_objects.filter(
                slug=organization_data["slug"]
            ).first()
            if existing_organization and existing_organization.is_deleted:
                raise CommandError(
                    f"Cannot seed {organization_data['slug']}: an organization with "
                    "that slug is soft-deleted."
                )
            organization, created = Organization.objects.get_or_create(
                slug=organization_data["slug"],
                defaults={
                    "name": organization_data["name"],
                    "organization_type": organization_data["organization_type"],
                    "email": f"hello@{organization_data['key'].lower()}-demo.example.test",
                    "phone": "+233 30 000 0000",
                    "address": organization_data["estate"]["location"],
                    "country": "Ghana",
                    "currency": "GHS",
                    "timezone": "Africa/Accra",
                },
            )
            totals["organizations"] += int(created)

            estate_data = organization_data["estate"]
            estate, created = Estate.objects.get_or_create(
                organization=organization,
                reference_code=estate_data["reference_code"],
                defaults={
                    "name": estate_data["name"],
                    "estate_type": estate_data["estate_type"],
                    "location": estate_data["location"],
                    "region": estate_data["region"],
                    "city": estate_data["city"],
                    "country": "Ghana",
                },
            )
            totals["estates"] += int(created)

            buildings = {}
            for building_data in organization_data["buildings"]:
                building, created = Building.objects.get_or_create(
                    estate=estate,
                    building_code=building_data["code"],
                    defaults={
                        "name": building_data["name"],
                        "building_type": building_data["type"],
                        "address": estate_data["location"],
                        "number_of_floors": 2,
                    },
                )
                buildings[building_data["code"]] = building
                totals["buildings"] += int(created)

            owners = {}
            for owner_data in organization_data["owners"]:
                owner, created = PropertyOwner.objects.get_or_create(
                    managing_organization=organization,
                    email=owner_data["email"],
                    defaults={
                        "owner_type": owner_data["type"],
                        "full_name_or_company_name": owner_data["name"],
                        "phone": "+233 24 000 0000",
                        "address": estate_data["location"],
                        "notes": "Fictitious owner profile created by seed_demo_data.",
                    },
                )
                owners[owner_data["email"]] = owner
                totals["owners"] += int(created)

            properties = {}
            units = {}
            for property_data in organization_data["properties"]:
                property_record, created = Property.objects.get_or_create(
                    organization=organization,
                    property_reference=property_data["reference"],
                    defaults={
                        "estate": estate,
                        "building": buildings[property_data["building"]],
                        "property_name": property_data["name"],
                        "property_type": property_data["type"],
                        "address": estate_data["location"],
                        "region": estate_data["region"],
                        "city": estate_data["city"],
                        "country": "Ghana",
                        "bedrooms": property_data["bedrooms"],
                        "bathrooms": property_data["bathrooms"],
                        "floor_area": property_data["floor_area"],
                        "status": "ACTIVE",
                        "listing_status": PropertyListingStatus.NOT_LISTED,
                        "occupancy_status": property_data["occupancy"],
                    },
                )
                properties[property_data["reference"]] = property_record
                totals["properties"] += int(created)

                for unit_data in property_data["units"]:
                    unit, created = PropertyUnit.objects.get_or_create(
                        property=property_record,
                        unit_reference=unit_data["reference"],
                        defaults={
                            "unit_name": unit_data["name"],
                            "unit_type": PropertyUnitType.APARTMENT,
                            "bedrooms": property_data["bedrooms"],
                            "bathrooms": property_data["bathrooms"],
                            "floor": 1,
                            "size": Decimal("52.00"),
                            "occupancy_status": unit_data["status"],
                        },
                    )
                    units[(property_data["reference"], unit_data["reference"])] = unit
                    totals["units"] += int(created)

                for owner_email, percentage, is_primary in property_data["owners"]:
                    _, created = PropertyOwnership.objects.get_or_create(
                        property=property_record,
                        property_unit=None,
                        owner=owners[owner_email],
                        defaults={
                            "ownership_percentage": percentage,
                            "ownership_start_date": today - timedelta(days=365),
                            "is_primary_owner": is_primary,
                        },
                    )
                    totals["ownerships"] += int(created)

            tenants = {}
            for tenant_data in organization_data["tenants"]:
                tenant, created = Tenant.objects.get_or_create(
                    organization=organization,
                    tenant_reference=tenant_data["reference"],
                    defaults={
                        "first_name": tenant_data["first_name"],
                        "last_name": tenant_data["last_name"],
                        "email": tenant_data["email"],
                        "phone": tenant_data["phone"],
                        "emergency_contact_name": tenant_data["emergency_contact_name"],
                        "emergency_contact_phone": tenant_data["emergency_contact_phone"],
                        "address": estate_data["location"],
                    },
                )
                tenants[tenant_data["reference"]] = tenant
                totals["tenants"] += int(created)

            for tenancy_data in organization_data["tenancies"]:
                property_record = properties[tenancy_data["property"]]
                property_unit = (
                    units[(tenancy_data["property"], tenancy_data["unit"])]
                    if tenancy_data["unit"]
                    else None
                )
                tenancy, created = Tenancy.objects.get_or_create(
                    organization=organization,
                    agreement_reference=tenancy_data["reference"],
                    defaults={
                        "property": property_record,
                        "property_unit": property_unit,
                        "tenant": tenants[tenancy_data["tenant"]],
                        "tenancy_type": (
                            TenancyType.COMMERCIAL
                            if property_record.property_type == PropertyType.SHOP
                            else TenancyType.RESIDENTIAL
                        ),
                        "start_date": today - timedelta(days=180),
                        "end_date": today + timedelta(days=tenancy_data["end_days"]),
                        "rent_amount": tenancy_data["rent"],
                        "currency": "GHS",
                        "payment_frequency": PaymentFrequency.MONTHLY,
                        "payment_due_day": 1,
                        "security_deposit": tenancy_data["rent"] * Decimal("2"),
                        "status": tenancy_data["status"],
                        "notes": "Fictitious demonstration tenancy created by seed_demo_data.",
                    },
                )
                totals["tenancies"] += int(created)

                if tenancy_data["status"] != TenancyStatus.ACTIVE:
                    continue
                latest_rent_charge = None
                for month_offset in (-3, -2, -1, 0):
                    billing_start = month_start(today, month_offset)
                    billing_end = month_start(today, month_offset + 1) - timedelta(days=1)
                    charge, created = Charge.objects.get_or_create(
                        organization=organization,
                        tenancy=tenancy,
                        charge_type=ChargeType.RENT,
                        billing_period_start=billing_start,
                        billing_period_end=billing_end,
                        defaults={
                            "description": f"Monthly rent - {tenancy.agreement_reference}",
                            "amount": tenancy_data["rent"],
                            "currency": "GHS",
                            "due_date": billing_start,
                        },
                    )
                    totals["charges"] += int(created)
                    if month_offset == 0:
                        latest_rent_charge = charge

                _, created = Charge.objects.get_or_create(
                    organization=organization,
                    tenancy=tenancy,
                    charge_type=ChargeType.DEPOSIT,
                    description=f"Security deposit - {tenancy.agreement_reference}",
                    due_date=tenancy.start_date,
                    defaults={
                        "amount": tenancy.security_deposit,
                        "currency": "GHS",
                    },
                )
                totals["charges"] += int(created)

                payment_key = tenancy_data["payment_key"]
                payment_date = min(today, month_start(today, 0) + timedelta(days=5))
                payment_reference = (
                    f"DEMO-{organization_data['key']}-{payment_key}-"
                    f"{today:%Y%m}"
                )
                transaction_reference = (
                    f"DEMO-TXN-{organization_data['key']}-{payment_key}-"
                    f"{today:%Y%m}"
                )
                payment, created = Payment.objects.get_or_create(
                    organization=organization,
                    payment_reference=payment_reference,
                    defaults={
                        "tenant": tenancy.tenant,
                        "tenancy": tenancy,
                        "amount": tenancy_data["rent"] / Decimal("2"),
                        "currency": "GHS",
                        "payment_method": (
                            PaymentMethod.MOBILE_MONEY
                            if organization_data["key"] == "BSK"
                            else PaymentMethod.BANK_TRANSFER
                        ),
                        "payment_date": payment_date,
                        "transaction_reference": transaction_reference,
                        "payment_status": PaymentStatus.COMPLETED,
                        "notes": "Fictitious demonstration payment created by seed_demo_data.",
                    },
                )
                totals["payments"] += int(created)

                if latest_rent_charge:
                    _, created = PaymentAllocation.objects.get_or_create(
                        payment=payment,
                        charge=latest_rent_charge,
                        defaults={
                            "organization": organization,
                            "allocated_amount": payment.amount,
                        },
                    )
                    totals["allocations"] += int(created)

        self.stdout.write(self.style.SUCCESS("Demo data is ready. This command is safe to rerun."))
        for model_name, count in totals.items():
            self.stdout.write(f"  {model_name}: {count} created")
