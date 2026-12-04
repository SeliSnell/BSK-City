import os
import uuid
from django.db import models
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from common.models import SoftDeleteModel, TimeStampedUUIDModel
from .storage import PrivateStorage


def property_file_upload_path(instance, filename):
    extension = os.path.splitext(filename.replace("\\", "/"))[1].lower()
    return (
        f"{instance.property.organization_id}/properties/{instance.property_id}/"
        f"{uuid.uuid4().hex}{extension}"
    )


class EstateType(models.TextChoices):
    RESIDENTIAL = "RESIDENTIAL", "Residential"
    COMMERCIAL = "COMMERCIAL", "Commercial"
    MIXED_USE = "MIXED_USE", "Mixed Use"
    INDUSTRIAL = "INDUSTRIAL", "Industrial"
    OTHER = "OTHER", "Other"


class EstateStatus(models.TextChoices):
    PLANNED = "PLANNED", "Planned"
    UNDER_DEVELOPMENT = "UNDER_DEVELOPMENT", "Under Development"
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"
    ARCHIVED = "ARCHIVED", "Archived"


class Estate(TimeStampedUUIDModel, SoftDeleteModel):
    """A managed development or property community belonging to an organization."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="estates",
    )
    name = models.CharField(max_length=255)
    reference_code = models.CharField(max_length=50)
    description = models.TextField(blank=True, default="")
    location = models.CharField(max_length=255, blank=True, default="")
    region = models.CharField(max_length=100, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, default="Ghana")
    estate_type = models.CharField(
        max_length=24,
        choices=EstateType.choices,
        default=EstateType.RESIDENTIAL,
        db_index=True,
    )
    status = models.CharField(
        max_length=24,
        choices=EstateStatus.choices,
        default=EstateStatus.ACTIVE,
        db_index=True,
    )
    cover_image = models.ImageField(
        upload_to="estates/covers/%Y/%m/",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "reference_code"],
                condition=models.Q(is_deleted=False),
                name="unique_active_estate_reference_per_org",
            ),
            models.CheckConstraint(
                condition=~models.Q(reference_code=""),
                name="estate_reference_code_not_blank",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "estate_type"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.reference_code})"

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        self.reference_code = self.reference_code.strip().upper()
        self.location = self.location.strip()
        self.region = self.region.strip()
        self.city = self.city.strip()
        self.country = self.country.strip()
        super().save(*args, **kwargs)


class BuildingType(models.TextChoices):
    RESIDENTIAL = "RESIDENTIAL", "Residential"
    COMMERCIAL = "COMMERCIAL", "Commercial"
    MIXED_USE = "MIXED_USE", "Mixed Use"
    PARKING = "PARKING", "Parking"
    OTHER = "OTHER", "Other"


class BuildingStatus(models.TextChoices):
    PLANNED = "PLANNED", "Planned"
    UNDER_CONSTRUCTION = "UNDER_CONSTRUCTION", "Under Construction"
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"
    UNDER_MAINTENANCE = "UNDER_MAINTENANCE", "Under Maintenance"
    ARCHIVED = "ARCHIVED", "Archived"


class Building(TimeStampedUUIDModel, SoftDeleteModel):
    """A structure within an estate; its organization is inherited from that estate."""

    estate = models.ForeignKey(
        Estate,
        on_delete=models.PROTECT,
        related_name="buildings",
    )
    name = models.CharField(max_length=255)
    building_code = models.CharField(max_length=50)
    description = models.TextField(blank=True, default="")
    building_type = models.CharField(
        max_length=24,
        choices=BuildingType.choices,
        default=BuildingType.RESIDENTIAL,
        db_index=True,
    )
    address = models.CharField(max_length=255, blank=True, default="")
    number_of_floors = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    status = models.CharField(
        max_length=24,
        choices=BuildingStatus.choices,
        default=BuildingStatus.ACTIVE,
        db_index=True,
    )

    class Meta:
        ordering = ["estate__name", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["estate", "building_code"],
                condition=models.Q(is_deleted=False),
                name="unique_active_building_code_per_estate",
            ),
            models.CheckConstraint(
                condition=~models.Q(building_code=""),
                name="building_code_not_blank",
            ),
            models.CheckConstraint(
                condition=models.Q(number_of_floors__gte=1),
                name="building_has_at_least_one_floor",
            ),
        ]
        indexes = [
            models.Index(fields=["estate", "status"]),
            models.Index(fields=["estate", "building_type"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.building_code})"

    def clean(self):
        super().clean()
        self.name = self.name.strip()
        self.building_code = self.building_code.strip().upper()
        self.address = self.address.strip()
        if not self.name:
            raise ValidationError({"name": "Building name cannot be blank."})
        if not self.building_code:
            raise ValidationError({"building_code": "Building code cannot be blank."})
        if self.number_of_floors < 1:
            raise ValidationError({"number_of_floors": "A building must have at least one floor."})
        if self.estate_id and not Estate.all_objects.filter(
            pk=self.estate_id,
            is_deleted=False,
        ).exists():
            raise ValidationError({"estate": "Building must belong to an active estate."})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class PropertyType(models.TextChoices):
    HOUSE = "HOUSE", "House"
    APARTMENT = "APARTMENT", "Apartment"
    OFFICE = "OFFICE", "Office"
    SHOP = "SHOP", "Shop"
    WAREHOUSE = "WAREHOUSE", "Warehouse"
    COMMERCIAL_SPACE = "COMMERCIAL_SPACE", "Commercial Space"
    LAND_PLOT = "LAND_PLOT", "Land Plot"
    OTHER = "OTHER", "Other"


class PropertyStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"
    UNDER_MAINTENANCE = "UNDER_MAINTENANCE", "Under Maintenance"
    ARCHIVED = "ARCHIVED", "Archived"


class PropertyListingStatus(models.TextChoices):
    NOT_LISTED = "NOT_LISTED", "Not Listed"
    FOR_RENT = "FOR_RENT", "For Rent"
    FOR_SALE = "FOR_SALE", "For Sale"
    FOR_RENT_AND_SALE = "FOR_RENT_AND_SALE", "For Rent and Sale"
    RESERVED = "RESERVED", "Reserved"
    SOLD = "SOLD", "Sold"
    LET = "LET", "Let"


class PropertyOccupancyStatus(models.TextChoices):
    NOT_APPLICABLE = "NOT_APPLICABLE", "Not Applicable"
    VACANT = "VACANT", "Vacant"
    OCCUPIED = "OCCUPIED", "Occupied"
    RESERVED = "RESERVED", "Reserved"


class Property(TimeStampedUUIDModel, SoftDeleteModel):
    """A property asset, optionally located in an estate and/or building."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="properties",
    )
    estate = models.ForeignKey(
        Estate,
        on_delete=models.PROTECT,
        related_name="properties",
        blank=True,
        null=True,
    )
    building = models.ForeignKey(
        Building,
        on_delete=models.PROTECT,
        related_name="properties",
        blank=True,
        null=True,
    )
    property_reference = models.CharField(max_length=50)
    property_name = models.CharField(max_length=255)
    property_type = models.CharField(
        max_length=32,
        choices=PropertyType.choices,
        default=PropertyType.HOUSE,
        db_index=True,
    )
    description = models.TextField(blank=True, default="")
    address = models.CharField(max_length=255, blank=True, default="")
    region = models.CharField(max_length=100, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, default="Ghana")
    bedrooms = models.PositiveSmallIntegerField(default=0)
    bathrooms = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        default=0,
        validators=[MinValueValidator(0)],
    )
    floor_area = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(0)],
    )
    plot_size = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(0)],
    )
    status = models.CharField(
        max_length=24,
        choices=PropertyStatus.choices,
        default=PropertyStatus.ACTIVE,
        db_index=True,
    )
    listing_status = models.CharField(
        max_length=24,
        choices=PropertyListingStatus.choices,
        default=PropertyListingStatus.NOT_LISTED,
        db_index=True,
    )
    occupancy_status = models.CharField(
        max_length=24,
        choices=PropertyOccupancyStatus.choices,
        default=PropertyOccupancyStatus.VACANT,
        db_index=True,
    )

    class Meta:
        ordering = ["property_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "property_reference"],
                condition=models.Q(is_deleted=False),
                name="unique_active_property_reference_per_org",
            ),
            models.CheckConstraint(
                condition=~models.Q(property_reference=""),
                name="property_reference_not_blank",
            ),
            models.CheckConstraint(
                condition=models.Q(bathrooms__gte=0),
                name="property_bathrooms_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(floor_area__isnull=True) | models.Q(floor_area__gte=0),
                name="property_floor_area_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(plot_size__isnull=True) | models.Q(plot_size__gte=0),
                name="property_plot_size_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "property_type"]),
            models.Index(fields=["organization", "occupancy_status"]),
        ]

    def __str__(self):
        return f"{self.property_name} ({self.property_reference})"

    def clean(self):
        super().clean()
        self.property_reference = self.property_reference.strip().upper()
        self.property_name = self.property_name.strip()
        self.address = self.address.strip()
        self.region = self.region.strip()
        self.city = self.city.strip()
        self.country = self.country.strip()
        if not self.property_reference:
            raise ValidationError({"property_reference": "Property reference cannot be blank."})
        if not self.property_name:
            raise ValidationError({"property_name": "Property name cannot be blank."})
        if self.bathrooms < 0:
            raise ValidationError({"bathrooms": "Bathroom count cannot be negative."})
        if self.floor_area is not None and self.floor_area < 0:
            raise ValidationError({"floor_area": "Floor area cannot be negative."})
        if self.plot_size is not None and self.plot_size < 0:
            raise ValidationError({"plot_size": "Plot size cannot be negative."})

        if self.estate_id and not Estate.objects.filter(
            pk=self.estate_id,
            organization_id=self.organization_id,
            organization__is_active=True,
            organization__is_deleted=False,
        ).exists():
            raise ValidationError(
                {"estate": "Estate must be active and belong to the property's organization."}
            )
        if self.building_id:
            building = Building.objects.filter(
                pk=self.building_id,
                estate__organization_id=self.organization_id,
                estate__is_deleted=False,
                estate__organization__is_active=True,
                estate__organization__is_deleted=False,
            ).select_related("estate").first()
            if not building:
                raise ValidationError(
                    {"building": "Building must be active and belong to the property's organization."}
                )
            if self.estate_id and building.estate_id != self.estate_id:
                raise ValidationError(
                    {"building": "Building must belong to the selected estate."}
                )

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class PropertyUnitType(models.TextChoices):
    APARTMENT = "APARTMENT", "Apartment"
    ROOM = "ROOM", "Room"
    OFFICE = "OFFICE", "Office"
    SHOP = "SHOP", "Shop"
    PARKING = "PARKING", "Parking"
    STORAGE = "STORAGE", "Storage"
    OTHER = "OTHER", "Other"


class PropertyUnit(TimeStampedUUIDModel, SoftDeleteModel):
    """A separately occupiable space within a property."""

    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name="units",
    )
    unit_reference = models.CharField(max_length=50)
    unit_name = models.CharField(max_length=255)
    unit_type = models.CharField(
        max_length=24,
        choices=PropertyUnitType.choices,
        default=PropertyUnitType.OTHER,
        db_index=True,
    )
    bedrooms = models.PositiveSmallIntegerField(default=0)
    bathrooms = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        default=0,
        validators=[MinValueValidator(0)],
    )
    floor = models.IntegerField(blank=True, null=True)
    size = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(0)],
    )
    occupancy_status = models.CharField(
        max_length=24,
        choices=PropertyOccupancyStatus.choices,
        default=PropertyOccupancyStatus.VACANT,
        db_index=True,
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["property__property_name", "unit_reference"]
        constraints = [
            models.UniqueConstraint(
                fields=["property", "unit_reference"],
                condition=models.Q(is_deleted=False),
                name="unique_active_unit_reference_per_property",
            ),
            models.CheckConstraint(
                condition=~models.Q(unit_reference=""),
                name="property_unit_reference_not_blank",
            ),
            models.CheckConstraint(
                condition=models.Q(bathrooms__gte=0),
                name="property_unit_bathrooms_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(size__isnull=True) | models.Q(size__gte=0),
                name="property_unit_size_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["property", "unit_type"]),
            models.Index(fields=["property", "occupancy_status"]),
        ]

    def __str__(self):
        return f"{self.unit_name} ({self.unit_reference})"

    def clean(self):
        super().clean()
        self.unit_reference = self.unit_reference.strip().upper()
        self.unit_name = self.unit_name.strip()
        if not self.unit_reference:
            raise ValidationError({"unit_reference": "Unit reference cannot be blank."})
        if not self.unit_name:
            raise ValidationError({"unit_name": "Unit name cannot be blank."})
        if self.bedrooms < 0:
            raise ValidationError({"bedrooms": "Bedroom count cannot be negative."})
        if self.bathrooms < 0:
            raise ValidationError({"bathrooms": "Bathroom count cannot be negative."})
        if self.size is not None and self.size < 0:
            raise ValidationError({"size": "Unit size cannot be negative."})
        if self.property_id and not Property.objects.filter(
            pk=self.property_id,
            organization__is_active=True,
            organization__is_deleted=False,
        ).exists():
            raise ValidationError({"property": "Unit must belong to an active property."})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class PropertyFileType(models.TextChoices):
    PHOTO = "PHOTO", "Photo"
    DOCUMENT = "DOCUMENT", "Document"


class PropertyFile(TimeStampedUUIDModel, SoftDeleteModel):
    """A private photo or document attached to an organization-owned property."""

    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name="files",
    )
    file_type = models.CharField(max_length=16, choices=PropertyFileType.choices)
    file = models.FileField(
        storage=PrivateStorage(),
        upload_to=property_file_upload_path,
    )
    original_filename = models.CharField(max_length=255)
    description = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["property", "file_type"])]

    def __str__(self):
        return f"{self.file_type}: {self.original_filename}"

    def clean(self):
        super().clean()
        if self.property_id and not Property.objects.filter(
            pk=self.property_id,
            organization__is_active=True,
            organization__is_deleted=False,
        ).exists():
            raise ValidationError({"property": "File must belong to an active property."})
        if not self.original_filename.strip():
            raise ValidationError({"original_filename": "A filename is required."})
        self.original_filename = self.original_filename.strip()
        self.description = self.description.strip()

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
