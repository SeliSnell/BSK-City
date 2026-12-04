from io import BytesIO
from decimal import Decimal
from tempfile import TemporaryDirectory
from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.core.files.storage import storages
from django.test.utils import override_settings
from PIL import Image
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.roles import MembershipRole, MembershipStatus
from .models import (
    Building,
    BuildingStatus,
    BuildingType,
    Estate,
    EstateStatus,
    EstateType,
    Property,
    PropertyFile,
    PropertyFileType,
    PropertyListingStatus,
    PropertyOccupancyStatus,
    PropertyStatus,
    PropertyType,
    PropertyUnit,
    PropertyUnitType,
)

User = get_user_model()


class EstateModelTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="BSK City")

    def test_create_estate_defaults_and_normalizes_reference(self):
        estate = Estate.objects.create(
            organization=self.organization,
            name=" East Legon Hills ",
            reference_code=" elh-01 ",
        )

        self.assertEqual(estate.name, "East Legon Hills")
        self.assertEqual(estate.reference_code, "ELH-01")
        self.assertEqual(estate.estate_type, EstateType.RESIDENTIAL)
        self.assertEqual(estate.status, EstateStatus.ACTIVE)
        self.assertEqual(estate.country, "Ghana")
        self.assertIsNone(estate.cover_image.name or None)

    def test_reference_code_is_unique_per_organization(self):
        Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )
        another_organization = Organization.objects.create(name="Another Organization")

        Estate.objects.create(
            organization=another_organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Estate.objects.create(
                organization=self.organization,
                name="Duplicate Estate",
                reference_code="ELH-01",
            )

    def test_soft_deleted_estate_is_hidden_and_reference_can_be_reused(self):
        estate = Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )
        estate.delete()

        replacement = Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills Phase 2",
            reference_code="ELH-01",
        )

        self.assertFalse(Estate.objects.filter(pk=estate.pk).exists())
        self.assertTrue(Estate.objects.filter(pk=replacement.pk).exists())


class EstateAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="BSK City")
        self.other_organization = Organization.objects.create(name="Other Estate Group")
        self.user = User.objects.create_user(
            email="manager@example.com",
            password="test-password-123",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
            is_default=True,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

    def test_estate_list_requires_authentication(self):
        self.client.credentials()

        response = self.client.get("/api/v1/estates/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_and_retrieve_estate(self):
        payload = {
            "name": "East Legon Hills",
            "reference_code": "ELH-01",
            "description": "Residential development",
            "location": "East Legon Hills",
            "region": "Greater Accra",
            "city": "Accra",
            "country": "Ghana",
            "estate_type": EstateType.RESIDENTIAL,
            "status": EstateStatus.ACTIVE,
        }

        create_response = self.client.post("/api/v1/estates/", payload, format="json")

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        estate_id = create_response.data["data"]["id"]
        self.assertEqual(create_response.data["data"]["organization_id"], str(self.organization.id))
        self.assertEqual(create_response.data["data"]["reference_code"], "ELH-01")
        self.assertIsNone(create_response.data["data"]["cover_image_url"])

        detail_response = self.client.get(f"/api/v1/estates/{estate_id}/")

        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["data"]["name"], "East Legon Hills")

    def test_update_estate(self):
        estate = Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )

        response = self.client.patch(
            f"/api/v1/estates/{estate.id}/",
            {"name": "East Legon Hills Phase 2", "status": EstateStatus.UNDER_DEVELOPMENT},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["name"], "East Legon Hills Phase 2")
        self.assertEqual(response.data["data"]["status"], EstateStatus.UNDER_DEVELOPMENT)

    def test_list_filters_by_active_organization(self):
        Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )
        Estate.objects.create(
            organization=self.other_organization,
            name="Other Estate",
            reference_code="OTH-01",
        )

        response = self.client.get("/api/v1/estates/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["data"]["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "East Legon Hills")

    def test_list_can_filter_by_estate_status(self):
        Estate.objects.create(
            organization=self.organization,
            name="Active Estate",
            reference_code="ACT-01",
            status=EstateStatus.ACTIVE,
        )
        Estate.objects.create(
            organization=self.organization,
            name="Planned Estate",
            reference_code="PLN-01",
            status=EstateStatus.PLANNED,
        )

        response = self.client.get("/api/v1/estates/?status=PLANNED")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["data"]["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Planned Estate")

    def test_cannot_read_or_modify_estate_in_another_organization(self):
        estate = Estate.objects.create(
            organization=self.other_organization,
            name="Other Estate",
            reference_code="OTH-01",
        )

        detail_response = self.client.get(f"/api/v1/estates/{estate.id}/")
        update_response = self.client.patch(
            f"/api/v1/estates/{estate.id}/",
            {"name": "Changed Name"},
            format="json",
        )

        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_does_not_accept_client_supplied_organization(self):
        payload = {
            "name": "East Legon Hills",
            "reference_code": "ELH-01",
            "organization": str(self.other_organization.id),
        }

        response = self.client.post("/api/v1/estates/", payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data["data"]["organization_id"],
            str(self.organization.id),
        )

    def test_duplicate_reference_code_is_rejected_within_organization(self):
        Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )

        response = self.client.post(
            "/api/v1/estates/",
            {"name": "Duplicate Estate", "reference_code": "elh-01"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("reference_code", response.data["errors"])

    def test_property_manager_can_create_and_estate_officer_can_read(self):
        self.user.memberships.filter(organization=self.organization).update(
            role=MembershipRole.PROPERTY_MANAGER
        )
        create_response = self.client.post(
            "/api/v1/estates/",
            {"name": "Manager Estate", "reference_code": "MGR-01"},
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)

        self.user.memberships.filter(organization=self.organization).update(
            role=MembershipRole.ESTATE_OFFICER
        )
        read_response = self.client.get("/api/v1/estates/")
        write_response = self.client.post(
            "/api/v1/estates/",
            {"name": "Officer Estate", "reference_code": "OFF-01"},
            format="json",
        )

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_delete_soft_deletes_estate(self):
        estate = Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )

        response = self.client.delete(f"/api/v1/estates/{estate.id}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Estate.objects.filter(pk=estate.pk).exists())
        self.assertTrue(Estate.all_objects.filter(pk=estate.pk, is_deleted=True).exists())

    def test_invalid_cover_image_is_rejected(self):
        response = self.client.post(
            "/api/v1/estates/",
            {
                "name": "East Legon Hills",
                "reference_code": "ELH-01",
                "cover_image": b"not-an-image",
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cover_image", response.data["errors"])

    def test_valid_cover_image_upload(self):
        image_buffer = BytesIO()
        Image.new("RGB", (2, 2), color="green").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        cover_image = SimpleUploadedFile(
            "estate-cover.png",
            image_buffer.read(),
            content_type="image/png",
        )

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    "/api/v1/estates/",
                    {
                        "name": "East Legon Hills",
                        "reference_code": "ELH-01",
                        "cover_image": cover_image,
                    },
                    format="multipart",
                )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["data"]["cover_image_url"].endswith(".png"))


class BuildingModelTests(TestCase):
    def setUp(self):
        organization = Organization.objects.create(name="BSK City")
        self.estate = Estate.objects.create(
            organization=organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )

    def test_create_building_defaults_and_normalizes_code(self):
        building = Building.objects.create(
            estate=self.estate,
            name=" Block A ",
            building_code=" blk-a ",
        )

        self.assertEqual(building.name, "Block A")
        self.assertEqual(building.building_code, "BLK-A")
        self.assertEqual(building.building_type, BuildingType.RESIDENTIAL)
        self.assertEqual(building.number_of_floors, 1)
        self.assertEqual(building.status, BuildingStatus.ACTIVE)

    def test_building_code_is_unique_per_estate(self):
        Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="BLK-A",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Building.objects.create(
                estate=self.estate,
                name="Another Block A",
                building_code="BLK-A",
            )

        another_estate = Estate.objects.create(
            organization=self.estate.organization,
            name="Tema Estate",
            reference_code="TEM-01",
        )
        Building.objects.create(
            estate=another_estate,
            name="Block A",
            building_code="BLK-A",
        )

    def test_soft_deleted_building_code_can_be_reused(self):
        building = Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="BLK-A",
        )
        building.delete()

        replacement = Building.objects.create(
            estate=self.estate,
            name="Block A Phase 2",
            building_code="BLK-A",
        )

        self.assertFalse(Building.objects.filter(pk=building.pk).exists())
        self.assertTrue(Building.objects.filter(pk=replacement.pk).exists())

    def test_cannot_create_building_for_soft_deleted_estate(self):
        self.estate.delete()

        with self.assertRaises(ValidationError):
            Building.objects.create(
                estate=self.estate,
                name="Block A",
                building_code="BLK-A",
            )


class BuildingAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="BSK City")
        self.other_organization = Organization.objects.create(name="Other Estate Group")
        self.estate = Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )
        self.other_estate = Estate.objects.create(
            organization=self.other_organization,
            name="Airport Residential",
            reference_code="AIR-01",
        )
        self.user = User.objects.create_user(
            email="building-manager@example.com",
            password="test-password-123",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

    def test_create_and_retrieve_building(self):
        response = self.client.post(
            "/api/v1/buildings/",
            {
                "estate": str(self.estate.id),
                "name": "Block A",
                "building_code": " blk-a ",
                "building_type": BuildingType.RESIDENTIAL,
                "number_of_floors": 4,
                "status": BuildingStatus.ACTIVE,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        building_id = response.data["data"]["id"]
        self.assertEqual(response.data["data"]["building_code"], "BLK-A")
        self.assertEqual(response.data["data"]["estate_name"], self.estate.name)
        self.assertEqual(response.data["data"]["organization_id"], str(self.organization.id))

        detail_response = self.client.get(f"/api/v1/buildings/{building_id}/")
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["data"]["name"], "Block A")

    def test_list_filters_by_organization_and_estate(self):
        Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="BLK-A",
        )
        Building.objects.create(
            estate=self.other_estate,
            name="Block B",
            building_code="BLK-B",
        )

        response = self.client.get(f"/api/v1/buildings/?estate={self.estate.id}")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["data"]["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Block A")

    def test_cannot_read_or_modify_building_in_another_organization(self):
        building = Building.objects.create(
            estate=self.other_estate,
            name="Block B",
            building_code="BLK-B",
        )

        detail_response = self.client.get(f"/api/v1/buildings/{building.id}/")
        update_response = self.client.patch(
            f"/api/v1/buildings/{building.id}/",
            {"name": "Modified"},
            format="json",
        )

        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_cannot_create_building_under_estate_from_another_organization(self):
        response = self.client.post(
            "/api/v1/buildings/",
            {
                "estate": str(self.other_estate.id),
                "name": "Unauthorized Block",
                "building_code": "UNAUTH-01",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("estate", response.data["errors"])

    def test_cannot_move_building_to_estate_in_another_organization(self):
        building = Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="BLK-A",
        )

        response = self.client.patch(
            f"/api/v1/buildings/{building.id}/",
            {"estate": str(self.other_estate.id)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("estate", response.data["errors"])

    def test_duplicate_building_code_is_rejected_within_estate(self):
        Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="BLK-A",
        )

        response = self.client.post(
            "/api/v1/buildings/",
            {
                "estate": str(self.estate.id),
                "name": "Second Block A",
                "building_code": "blk-a",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("building_code", response.data["errors"])

    def test_floor_count_must_be_positive(self):
        response = self.client.post(
            "/api/v1/buildings/",
            {
                "estate": str(self.estate.id),
                "name": "Block A",
                "building_code": "BLK-A",
                "number_of_floors": 0,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("number_of_floors", response.data["errors"])

    def test_estate_officer_can_read_but_not_write_buildings(self):
        self.user.memberships.filter(organization=self.organization).update(
            role=MembershipRole.ESTATE_OFFICER
        )

        read_response = self.client.get("/api/v1/buildings/")
        write_response = self.client.post(
            "/api/v1/buildings/",
            {
                "estate": str(self.estate.id),
                "name": "Block A",
                "building_code": "BLK-A",
            },
            format="json",
        )

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_delete_soft_deletes_building(self):
        building = Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="BLK-A",
        )

        response = self.client.delete(f"/api/v1/buildings/{building.id}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Building.objects.filter(pk=building.pk).exists())
        self.assertTrue(Building.all_objects.filter(pk=building.pk, is_deleted=True).exists())

    def test_buildings_under_soft_deleted_estate_are_not_visible(self):
        building = Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="BLK-A",
        )
        self.estate.delete()

        response = self.client.get("/api/v1/buildings/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["count"], 0)
        self.assertEqual(response.data["data"]["results"], [])


class PropertyModelTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="BSK City")
        self.estate = Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )
        self.building = Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="BLK-A",
        )

    def test_create_property_defaults_and_normalizes_reference(self):
        property_record = Property.objects.create(
            organization=self.organization,
            estate=self.estate,
            building=self.building,
            property_reference=" res-001 ",
            property_name=" Residence 001 ",
        )

        self.assertEqual(property_record.property_reference, "RES-001")
        self.assertEqual(property_record.property_name, "Residence 001")
        self.assertEqual(property_record.property_type, PropertyType.HOUSE)
        self.assertEqual(property_record.status, PropertyStatus.ACTIVE)
        self.assertEqual(property_record.listing_status, PropertyListingStatus.NOT_LISTED)
        self.assertEqual(property_record.occupancy_status, PropertyOccupancyStatus.VACANT)
        self.assertEqual(property_record.bedrooms, 0)
        self.assertEqual(property_record.bathrooms, Decimal("0"))

    def test_property_reference_is_unique_per_organization(self):
        Property.objects.create(
            organization=self.organization,
            property_reference="RES-001",
            property_name="Residence 001",
        )
        other_organization = Organization.objects.create(name="Other Organization")
        Property.objects.create(
            organization=other_organization,
            property_reference="RES-001",
            property_name="Residence 001",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Property.objects.create(
                organization=self.organization,
                property_reference="RES-001",
                property_name="Duplicate Residence",
            )

    def test_soft_deleted_property_reference_can_be_reused(self):
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference="RES-001",
            property_name="Residence 001",
        )
        property_record.delete()

        replacement = Property.objects.create(
            organization=self.organization,
            property_reference="RES-001",
            property_name="Residence 001 Phase 2",
        )

        self.assertFalse(Property.objects.filter(pk=property_record.pk).exists())
        self.assertTrue(Property.objects.filter(pk=replacement.pk).exists())

    def test_property_rejects_estate_or_building_from_another_organization(self):
        other_organization = Organization.objects.create(name="Other Organization")
        other_estate = Estate.objects.create(
            organization=other_organization,
            name="Other Estate",
            reference_code="OTH-01",
        )
        other_building = Building.objects.create(
            estate=other_estate,
            name="Block B",
            building_code="BLK-B",
        )

        with self.assertRaises(ValidationError):
            Property.objects.create(
                organization=self.organization,
                estate=other_estate,
                property_reference="RES-001",
                property_name="Invalid Estate Link",
            )

        with self.assertRaises(ValidationError):
            Property.objects.create(
                organization=self.organization,
                building=other_building,
                property_reference="RES-002",
                property_name="Invalid Building Link",
            )

    def test_property_rejects_building_from_different_estate(self):
        other_estate = Estate.objects.create(
            organization=self.organization,
            name="Tema Estate",
            reference_code="TEM-01",
        )
        other_building = Building.objects.create(
            estate=other_estate,
            name="Block B",
            building_code="BLK-B",
        )

        with self.assertRaises(ValidationError):
            Property.objects.create(
                organization=self.organization,
                estate=self.estate,
                building=other_building,
                property_reference="RES-001",
                property_name="Invalid Estate Building Pair",
            )

    def test_negative_measurements_are_rejected(self):
        with self.assertRaises(ValidationError):
            Property.objects.create(
                organization=self.organization,
                property_reference="RES-001",
                property_name="Invalid Area",
                floor_area=Decimal("-1"),
            )


class PropertyAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="BSK City")
        self.other_organization = Organization.objects.create(name="Other Organization")
        self.estate = Estate.objects.create(
            organization=self.organization,
            name="East Legon Hills",
            reference_code="ELH-01",
        )
        self.second_estate = Estate.objects.create(
            organization=self.organization,
            name="Tema Estate",
            reference_code="TEM-01",
        )
        self.building = Building.objects.create(
            estate=self.estate,
            name="Block A",
            building_code="BLK-A",
        )
        self.other_estate = Estate.objects.create(
            organization=self.other_organization,
            name="Airport Residential",
            reference_code="AIR-01",
        )
        self.other_building = Building.objects.create(
            estate=self.other_estate,
            name="Block B",
            building_code="BLK-B",
        )
        self.user = User.objects.create_user(
            email="property-manager@example.com",
            password="test-password-123",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

    def test_create_and_retrieve_property(self):
        response = self.client.post(
            "/api/v1/properties/",
            {
                "estate": str(self.estate.id),
                "building": str(self.building.id),
                "property_reference": " res-001 ",
                "property_name": "Residence 001",
                "property_type": PropertyType.HOUSE,
                "description": "Three-bedroom house",
                "address": "East Legon Hills",
                "region": "Greater Accra",
                "city": "Accra",
                "country": "Ghana",
                "bedrooms": 3,
                "bathrooms": "2.5",
                "floor_area": "145.50",
                "plot_size": "350.00",
                "status": PropertyStatus.ACTIVE,
                "listing_status": PropertyListingStatus.FOR_RENT,
                "occupancy_status": PropertyOccupancyStatus.VACANT,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        property_id = response.data["data"]["id"]
        property_data = response.data["data"]
        self.assertEqual(property_data["organization_id"], str(self.organization.id))
        self.assertEqual(property_data["property_reference"], "RES-001")
        self.assertEqual(property_data["estate_name"], self.estate.name)
        self.assertEqual(property_data["building_name"], self.building.name)
        self.assertEqual(property_data["bathrooms"], "2.5")
        self.assertEqual(property_data["floor_area"], "145.50")

        detail_response = self.client.get(f"/api/v1/properties/{property_id}/")
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["data"]["property_name"], "Residence 001")

    def test_create_standalone_property(self):
        response = self.client.post(
            "/api/v1/properties/",
            {
                "property_reference": "LAND-001",
                "property_name": "Serviced Plot 001",
                "property_type": PropertyType.LAND_PLOT,
                "listing_status": PropertyListingStatus.FOR_SALE,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(response.data["data"]["estate"])
        self.assertIsNone(response.data["data"]["building"])

    def test_list_filters_organization_and_statuses_independently(self):
        Property.objects.create(
            organization=self.organization,
            estate=self.estate,
            property_reference="RES-001",
            property_name="Vacant Residence",
            status=PropertyStatus.ACTIVE,
            listing_status=PropertyListingStatus.FOR_RENT,
            occupancy_status=PropertyOccupancyStatus.VACANT,
        )
        Property.objects.create(
            organization=self.organization,
            estate=self.second_estate,
            property_reference="RES-002",
            property_name="Occupied Residence",
            status=PropertyStatus.UNDER_MAINTENANCE,
            listing_status=PropertyListingStatus.NOT_LISTED,
            occupancy_status=PropertyOccupancyStatus.OCCUPIED,
        )
        Property.objects.create(
            organization=self.other_organization,
            property_reference="OTH-001",
            property_name="Other Organization Property",
        )

        response = self.client.get(
            "/api/v1/properties/?status=ACTIVE&listing_status=FOR_RENT&occupancy_status=VACANT"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["data"]["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["property_name"], "Vacant Residence")

    def test_cannot_read_or_modify_property_in_another_organization(self):
        property_record = Property.objects.create(
            organization=self.other_organization,
            property_reference="OTH-001",
            property_name="Other Organization Property",
        )

        detail_response = self.client.get(f"/api/v1/properties/{property_record.id}/")
        update_response = self.client.patch(
            f"/api/v1/properties/{property_record.id}/",
            {"property_name": "Modified"},
            format="json",
        )

        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_cannot_link_estate_or_building_from_another_organization(self):
        estate_response = self.client.post(
            "/api/v1/properties/",
            {
                "estate": str(self.other_estate.id),
                "property_reference": "BAD-001",
                "property_name": "Invalid Estate Property",
            },
            format="json",
        )
        building_response = self.client.post(
            "/api/v1/properties/",
            {
                "building": str(self.other_building.id),
                "property_reference": "BAD-002",
                "property_name": "Invalid Building Property",
            },
            format="json",
        )

        self.assertEqual(estate_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("estate", estate_response.data["errors"])
        self.assertEqual(building_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("building", building_response.data["errors"])

    def test_building_must_belong_to_selected_estate(self):
        response = self.client.post(
            "/api/v1/properties/",
            {
                "estate": str(self.estate.id),
                "building": str(
                    Building.objects.create(
                        estate=self.second_estate,
                        name="Block C",
                        building_code="BLK-C",
                    ).id
                ),
                "property_reference": "BAD-003",
                "property_name": "Mismatched Property",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("building", response.data["errors"])

    def test_duplicate_property_reference_is_rejected(self):
        Property.objects.create(
            organization=self.organization,
            property_reference="RES-001",
            property_name="Residence 001",
        )

        response = self.client.post(
            "/api/v1/properties/",
            {
                "property_reference": "res-001",
                "property_name": "Duplicate Residence",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("property_reference", response.data["errors"])

    def test_update_property_and_soft_delete(self):
        property_record = Property.objects.create(
            organization=self.organization,
            estate=self.estate,
            property_reference="RES-001",
            property_name="Residence 001",
        )

        update_response = self.client.patch(
            f"/api/v1/properties/{property_record.id}/",
            {
                "property_name": "Residence 001 Updated",
                "occupancy_status": PropertyOccupancyStatus.OCCUPIED,
            },
            format="json",
        )

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            update_response.data["data"]["occupancy_status"],
            PropertyOccupancyStatus.OCCUPIED,
        )

        delete_response = self.client.delete(f"/api/v1/properties/{property_record.id}/")

        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(Property.objects.filter(pk=property_record.pk).exists())
        self.assertTrue(Property.all_objects.filter(pk=property_record.pk, is_deleted=True).exists())

    def test_invalid_negative_measurements_are_rejected(self):
        response = self.client.post(
            "/api/v1/properties/",
            {
                "property_reference": "BAD-004",
                "property_name": "Invalid Measurements",
                "bedrooms": -1,
                "floor_area": "-10.00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("bedrooms", response.data["errors"])
        self.assertIn("floor_area", response.data["errors"])

    def test_finance_officer_can_read_but_not_write_properties(self):
        self.user.memberships.filter(organization=self.organization).update(
            role=MembershipRole.FINANCE_OFFICER
        )

        read_response = self.client.get("/api/v1/properties/")
        write_response = self.client.post(
            "/api/v1/properties/",
            {
                "property_reference": "FIN-001",
                "property_name": "Finance Cannot Create",
            },
            format="json",
        )

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_create_and_retrieve_unit_for_standalone_property(self):
        property_record = Property.objects.create(
            organization=self.organization,
            property_reference="STAND-001",
            property_name="Standalone Apartment Building",
        )

        response = self.client.post(
            "/api/v1/units/",
            {
                "property": str(property_record.id),
                "unit_reference": " apt-01 ",
                "unit_name": "Apartment 1",
                "unit_type": PropertyUnitType.APARTMENT,
                "bedrooms": 2,
                "bathrooms": "1.5",
                "floor": 0,
                "size": "82.50",
                "occupancy_status": PropertyOccupancyStatus.VACANT,
                "notes": "Ground floor unit",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        unit_data = response.data["data"]
        self.assertEqual(unit_data["unit_reference"], "APT-01")
        self.assertEqual(unit_data["organization_id"], str(self.organization.id))
        self.assertEqual(unit_data["property_name"], property_record.property_name)
        self.assertEqual(unit_data["floor"], 0)
        self.assertEqual(unit_data["size"], "82.50")
        self.assertEqual(unit_data["occupancy_status"], PropertyOccupancyStatus.VACANT)

        detail_response = self.client.get(f"/api/v1/units/{unit_data['id']}/")

        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["data"]["unit_name"], "Apartment 1")

    def test_unit_list_is_organization_scoped_and_filterable(self):
        local_unit = PropertyUnit.objects.create(
            property=Property.objects.create(
                organization=self.organization,
                property_reference="LOCAL-001",
                property_name="Local Property",
            ),
            unit_reference="LOCAL-UNIT-01",
            unit_name="Local Unit",
            unit_type=PropertyUnitType.ROOM,
            floor=-1,
            occupancy_status=PropertyOccupancyStatus.OCCUPIED,
        )
        PropertyUnit.objects.create(
            property=Property.objects.create(
                organization=self.other_organization,
                property_reference="OTHER-001",
                property_name="Other Organization Property",
            ),
            unit_reference="OTHER-UNIT-01",
            unit_name="Other Unit",
            occupancy_status=PropertyOccupancyStatus.OCCUPIED,
        )

        response = self.client.get(
            "/api/v1/units/?occupancy_status=OCCUPIED&unit_type=ROOM&floor=-1"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["data"]["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], str(local_unit.id))

    def test_unit_cannot_be_linked_to_property_in_another_organization(self):
        other_property = Property.objects.create(
            organization=self.other_organization,
            property_reference="OTHER-002",
            property_name="Other Property",
        )

        response = self.client.post(
            "/api/v1/units/",
            {
                "property": str(other_property.id),
                "unit_reference": "BAD-001",
                "unit_name": "Invalid Unit",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("property", response.data["errors"])

        other_unit = PropertyUnit.objects.create(
            property=other_property,
            unit_reference="OTHER-UNIT-02",
            unit_name="Other Organization Unit",
        )
        detail_response = self.client.get(f"/api/v1/units/{other_unit.id}/")
        update_response = self.client.patch(
            f"/api/v1/units/{other_unit.id}/",
            {"unit_name": "Modified Unit"},
            format="json",
        )
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unit_reference_is_unique_within_property(self):
        PropertyUnit.objects.create(
            property=self.property_for_unit_tests(),
            unit_reference="UNIT-001",
            unit_name="Existing Unit",
        )
        property_record = Property.objects.get(property_reference="UNIT-TEST-PROPERTY")

        response = self.client.post(
            "/api/v1/units/",
            {
                "property": str(property_record.id),
                "unit_reference": "unit-001",
                "unit_name": "Duplicate Unit",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("unit_reference", response.data["errors"])

    def test_update_and_soft_delete_unit(self):
        property_record = self.property_for_unit_tests()
        unit = PropertyUnit.objects.create(
            property=property_record,
            unit_reference="UNIT-002",
            unit_name="Original Unit",
        )

        update_response = self.client.patch(
            f"/api/v1/units/{unit.id}/",
            {
                "unit_name": "Updated Unit",
                "occupancy_status": PropertyOccupancyStatus.OCCUPIED,
            },
            format="json",
        )
        delete_response = self.client.delete(f"/api/v1/units/{unit.id}/")

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["data"]["unit_name"], "Updated Unit")
        self.assertEqual(
            update_response.data["data"]["occupancy_status"],
            PropertyOccupancyStatus.OCCUPIED,
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(PropertyUnit.objects.filter(pk=unit.pk).exists())
        self.assertTrue(PropertyUnit.all_objects.filter(pk=unit.pk, is_deleted=True).exists())

    def test_invalid_unit_measurements_are_rejected(self):
        property_record = self.property_for_unit_tests()

        response = self.client.post(
            "/api/v1/units/",
            {
                "property": str(property_record.id),
                "unit_reference": "BAD-002",
                "unit_name": "Invalid Unit",
                "bedrooms": -1,
                "size": "-12.50",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("bedrooms", response.data["errors"])
        self.assertIn("size", response.data["errors"])

    def test_finance_officer_can_read_but_not_write_units(self):
        self.user.memberships.filter(organization=self.organization).update(
            role=MembershipRole.FINANCE_OFFICER
        )
        property_record = self.property_for_unit_tests()
        read_response = self.client.get("/api/v1/units/")
        write_response = self.client.post(
            "/api/v1/units/",
            {
                "property": str(property_record.id),
                "unit_reference": "FIN-UNIT-001",
                "unit_name": "Finance Cannot Create",
            },
            format="json",
        )

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(write_response.status_code, status.HTTP_403_FORBIDDEN)

    def property_for_unit_tests(self):
        return Property.objects.create(
            organization=self.organization,
            property_reference="UNIT-TEST-PROPERTY",
            property_name="Property for Unit Tests",
        )


class PropertyFileAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.organization = Organization.objects.create(name="BSK City")
        self.other_organization = Organization.objects.create(name="Other Organization")
        self.property_record = Property.objects.create(
            organization=self.organization,
            property_reference="FILE-001",
            property_name="Property with Files",
        )
        self.other_property = Property.objects.create(
            organization=self.other_organization,
            property_reference="OTHER-001",
            property_name="Other Organization Property",
        )
        self.user = User.objects.create_user(
            email="file-manager@example.com",
        )
        self.token, _ = Token.objects.get_or_create(user=self.user)
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=MembershipRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )

        self.private_root = TemporaryDirectory()
        self.addCleanup(self.private_root.cleanup)
        storage_override = override_settings(
            STORAGES={
                **settings.STORAGES,
                "private": {
                    "BACKEND": "django.core.files.storage.FileSystemStorage",
                    "OPTIONS": {"location": self.private_root.name},
                },
            }
        )
        storage_override.enable()
        self.addCleanup(storage_override.disable)

    def make_photo(self, name="property-photo.png", color="blue"):
        image_buffer = BytesIO()
        Image.new("RGB", (4, 4), color=color).save(image_buffer, format="PNG")
        return SimpleUploadedFile(name, image_buffer.getvalue(), content_type="image/png")

    def make_pdf(self, name="property-document.pdf"):
        return SimpleUploadedFile(
            name,
            b"%PDF-1.4\n% test document\n",
            content_type="application/pdf",
        )

    def upload(self, file, file_type, property_record=None):
        return self.client.post(
            "/api/v1/property-files/",
            {
                "property": str((property_record or self.property_record).id),
                "file_type": file_type,
                "file": file,
                "description": "Property supporting file",
            },
            format="multipart",
        )

    def test_upload_photo_and_download_only_through_private_api(self):
        response = self.upload(self.make_photo(), PropertyFileType.PHOTO)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        file_data = response.data["data"]
        property_file = PropertyFile.objects.get(pk=file_data["id"])
        self.assertEqual(file_data["original_filename"], "property-photo.png")
        self.assertEqual(file_data["organization_id"], str(self.organization.id))
        self.assertNotIn("file", file_data)
        self.assertIn("/api/v1/property-files/", file_data["download_url"])
        self.assertTrue(property_file.file.name.startswith(
            f"{self.organization.id}/properties/{self.property_record.id}/"
        ))
        self.assertTrue(property_file.file.storage.exists(property_file.file.name))
        self.assertFalse(property_file.file.name.startswith("media/"))
        with self.assertRaises(ValueError):
            property_file.file.url

        public_media_response = self.client.get(f"/media/{property_file.file.name}")
        download_response = self.client.get(f"/api/v1/property-files/{property_file.id}/download/")
        inline_response = self.client.get(
            f"/api/v1/property-files/{property_file.id}/download/?inline=true"
        )

        self.assertEqual(public_media_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(download_response.status_code, status.HTTP_200_OK)
        self.assertEqual(download_response["Content-Type"], "image/png")
        self.assertIn("attachment", download_response["Content-Disposition"])
        self.assertEqual(download_response["Cache-Control"], "private, no-store")
        self.assertEqual(download_response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(inline_response.status_code, status.HTTP_200_OK)
        self.assertIn("inline", inline_response["Content-Disposition"])
        self.assertEqual(b"".join(download_response.streaming_content)[:8], b"\x89PNG\r\n\x1a\n")

    def test_upload_and_download_pdf_document_as_attachment(self):
        response = self.upload(self.make_pdf(), PropertyFileType.DOCUMENT)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        property_file_id = response.data["data"]["id"]
        download_response = self.client.get(
            f"/api/v1/property-files/{property_file_id}/download/?inline=true"
        )

        self.assertEqual(download_response.status_code, status.HTTP_200_OK)
        self.assertEqual(download_response["Content-Type"], "application/pdf")
        self.assertIn("attachment", download_response["Content-Disposition"])
        self.assertEqual(
            b"".join(download_response.streaming_content),
            b"%PDF-1.4\n% test document\n",
        )

    def test_reject_invalid_or_oversized_uploads(self):
        invalid_photo_response = self.upload(
            SimpleUploadedFile("fake.png", b"not an image", content_type="image/png"),
            PropertyFileType.PHOTO,
        )
        invalid_pdf_response = self.upload(
            SimpleUploadedFile("fake.pdf", b"not a pdf", content_type="application/pdf"),
            PropertyFileType.DOCUMENT,
        )
        invalid_extension_response = self.upload(
            SimpleUploadedFile("image.svg", b"<svg></svg>", content_type="image/svg+xml"),
            PropertyFileType.PHOTO,
        )
        oversized_response = self.upload(
            SimpleUploadedFile(
                "large.pdf",
                b"%PDF-" + b"0" * (10 * 1024 * 1024),
                content_type="application/pdf",
            ),
            PropertyFileType.DOCUMENT,
        )

        for response in (
            invalid_photo_response,
            invalid_pdf_response,
            invalid_extension_response,
            oversized_response,
        ):
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(PropertyFile.objects.count(), 0)

    def test_file_list_and_download_are_organization_scoped(self):
        other_file = PropertyFile.objects.create(
            property=self.other_property,
            file_type=PropertyFileType.DOCUMENT,
            file=SimpleUploadedFile("other.pdf", b"%PDF-1.4\n"),
            original_filename="other.pdf",
        )

        list_response = self.client.get("/api/v1/property-files/")
        detail_response = self.client.get(f"/api/v1/property-files/{other_file.id}/")
        download_response = self.client.get(
            f"/api/v1/property-files/{other_file.id}/download/"
        )
        upload_response = self.upload(
            self.make_photo("cross-org.png"),
            PropertyFileType.PHOTO,
            property_record=self.other_property,
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["data"]["count"], 0)
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(download_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(upload_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_upload_requires_authentication_and_write_role(self):
        self.client.credentials()
        unauthenticated_response = self.client.get("/api/v1/property-files/")
        self.assertEqual(unauthenticated_response.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token.key}",
            HTTP_X_ORGANIZATION_ID=str(self.organization.id),
        )
        self.user.memberships.filter(organization=self.organization).update(
            role=MembershipRole.FINANCE_OFFICER
        )
        read_response = self.client.get("/api/v1/property-files/")
        upload_response = self.upload(self.make_photo(), PropertyFileType.PHOTO)

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(upload_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_replace_file_cleans_old_storage_and_delete_soft_deletes_metadata(self):
        upload_response = self.upload(self.make_photo(), PropertyFileType.PHOTO)
        property_file = PropertyFile.objects.get(pk=upload_response.data["data"]["id"])
        old_file_name = property_file.file.name

        update_response = self.client.patch(
            f"/api/v1/property-files/{property_file.id}/",
            {"file": self.make_photo("replacement.png", color="red")},
            format="multipart",
        )

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        property_file.refresh_from_db()
        self.assertNotEqual(property_file.file.name, old_file_name)
        self.assertFalse(property_file.file.storage.exists(old_file_name))
        self.assertEqual(property_file.original_filename, "replacement.png")

        delete_response = self.client.delete(f"/api/v1/property-files/{property_file.id}/")
        deleted_download_response = self.client.get(
            f"/api/v1/property-files/{property_file.id}/download/"
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(PropertyFile.objects.filter(pk=property_file.pk).exists())
        self.assertTrue(PropertyFile.all_objects.filter(pk=property_file.pk, is_deleted=True).exists())
        self.assertEqual(deleted_download_response.status_code, status.HTTP_404_NOT_FOUND)


class PropertyUnitModelTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Unit Test Organization")
        self.property_record = Property.objects.create(
            organization=self.organization,
            property_reference="UNIT-PROP-001",
            property_name="Unit Test Property",
        )

    def test_create_unit_defaults_and_normalizes_reference(self):
        unit = PropertyUnit.objects.create(
            property=self.property_record,
            unit_reference=" unit-01 ",
            unit_name=" Apartment 1 ",
        )

        self.assertEqual(unit.unit_reference, "UNIT-01")
        self.assertEqual(unit.unit_name, "Apartment 1")
        self.assertEqual(unit.unit_type, PropertyUnitType.OTHER)
        self.assertEqual(unit.occupancy_status, PropertyOccupancyStatus.VACANT)
        self.assertEqual(unit.bedrooms, 0)
        self.assertEqual(unit.bathrooms, Decimal("0"))

    def test_unit_reference_is_unique_per_property_and_reusable_after_soft_delete(self):
        unit = PropertyUnit.objects.create(
            property=self.property_record,
            unit_reference="UNIT-01",
            unit_name="Apartment 1",
        )
        other_property = Property.objects.create(
            organization=self.organization,
            property_reference="UNIT-PROP-002",
            property_name="Another Property",
        )
        PropertyUnit.objects.create(
            property=other_property,
            unit_reference="UNIT-01",
            unit_name="Apartment 1",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            PropertyUnit.objects.create(
                property=self.property_record,
                unit_reference="UNIT-01",
                unit_name="Duplicate Unit",
            )

        unit.delete()
        replacement = PropertyUnit.objects.create(
            property=self.property_record,
            unit_reference="UNIT-01",
            unit_name="Replacement Unit",
        )
        self.assertTrue(PropertyUnit.objects.filter(pk=replacement.pk).exists())

    def test_unit_rejects_deleted_parent_property_and_negative_size(self):
        deleted_property = Property.objects.create(
            organization=self.organization,
            property_reference="UNIT-PROP-003",
            property_name="Deleted Property",
        )
        deleted_property.delete()

        with self.assertRaises(ValidationError):
            PropertyUnit.objects.create(
                property=deleted_property,
                unit_reference="UNIT-02",
                unit_name="Invalid Parent Unit",
            )

        with self.assertRaises(ValidationError):
            PropertyUnit.objects.create(
                property=self.property_record,
                unit_reference="UNIT-03",
                unit_name="Invalid Size Unit",
                size=Decimal("-1"),
            )
