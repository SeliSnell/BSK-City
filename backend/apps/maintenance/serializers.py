import os
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from apps.tenancies.models import Tenancy, TenancyStatus
from apps.tenants.models import TenantStatus
from apps.organizations.roles import MembershipRole, MembershipStatus
from common.file_validation import MAX_FILE_SIZE, validate_image_upload

from .models import (
    Contractor,
    MaintenanceRequest,
    MaintenanceRequestCategory,
    MaintenanceRequestPhoto,
    MaintenanceRequestStatus,
    MaintenanceRequestUpdate,
    WorkOrder,
    WorkOrderCost,
    WorkOrderCostCategory,
    WorkOrderPhoto,
    WorkOrderPhotoPhase,
    WorkOrderPriority,
    WorkOrderStatus,
    WorkOrderUpdate,
)

MAX_MAINTENANCE_PHOTOS = 5
User = get_user_model()


class ContractorSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    user_email = serializers.EmailField(source="user.email", read_only=True, allow_null=True)

    service_category_display = serializers.CharField(
        source="get_service_category_display",
        read_only=True,
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.none(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Contractor
        fields = [
            "id",
            "user",
            "user_name",
            "user_email",
            "name",
            "company_name",
            "service_category",
            "service_category_display",
            "email",
            "phone",
            "status",
            "status_display",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "user_name",
            "user_email",
            "service_category_display",
            "status_display",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "name": {"trim_whitespace": True},
            "company_name": {"required": False, "allow_blank": True},
            "email": {"required": False, "allow_blank": True},
            "phone": {"required": False, "allow_blank": True},
            "status": {"required": False},
        }

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Contractor name cannot be blank.")
        return value

    def validate(self, attrs):
        if self.instance and "user" in attrs:
            if (
                attrs["user"] != self.instance.user
                and self.instance.assigned_maintenance_work_orders.filter(
                    is_deleted=False
                ).exists()
            ):
                raise serializers.ValidationError(
                    {"user": "The linked user cannot be changed while work orders are assigned."}
                )
        return attrs

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if not organization:
            fields["user"].queryset = User.objects.none()
            return fields

        eligible_users = User.objects.filter(
            is_active=True,
            memberships__organization=organization,
            memberships__role=MembershipRole.CONTRACTOR,
            memberships__status=MembershipStatus.ACTIVE,
            memberships__is_deleted=False,
            memberships__organization__is_active=True,
            memberships__organization__is_deleted=False,
        ).distinct()
        existing_profiles = Contractor.objects.filter(
            organization=organization,
            is_deleted=False,
            user__isnull=False,
        )
        if isinstance(self.instance, Contractor):
            existing_profiles = existing_profiles.exclude(pk=self.instance.pk)
        fields["user"].queryset = eligible_users.exclude(
            pk__in=existing_profiles.values("user_id")
        )
        return fields

    def get_user_name(self, obj):
        if not obj.user:
            return None
        return obj.user.full_name or obj.user.email

    def validate_company_name(self, value):
        return value.strip()

    def validate_email(self, value):
        return value.strip().lower()

    def validate_phone(self, value):
        return value.strip()


class MaintenanceRequestPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaintenanceRequestPhoto
        fields = ["id", "original_filename", "created_at"]
        read_only_fields = fields


class MaintenanceRequestUpdateSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True,
    )
    author_label = serializers.SerializerMethodField()

    class Meta:
        model = MaintenanceRequestUpdate
        fields = [
            "id",
            "status",
            "status_display",
            "response",
            "author_label",
            "created_at",
        ]
        read_only_fields = fields

    def get_author_label(self, obj):
        request = self.context.get("request")
        if request and obj.created_by_id == request.user.id:
            return "You"
        return obj.get_author_type_display()


class ManagementMaintenanceRequestUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=MaintenanceRequestStatus.choices)
    response = serializers.CharField(max_length=2000)

    def validate_response(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Provide a response for the resident.")
        return value


class ResidentMaintenanceFeedbackSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["CONFIRM", "REOPEN"])
    feedback = serializers.CharField(
        max_length=1800,
        required=False,
        allow_blank=True,
        default="",
    )

    def validate_feedback(self, value):
        return value.strip()

    def validate(self, attrs):
        if attrs["action"] == "REOPEN" and not attrs["feedback"]:
            raise serializers.ValidationError(
                {"feedback": "Explain why the request needs to be reopened."}
            )
        return attrs


class ResidentMaintenanceRequestSerializer(serializers.ModelSerializer):
    tenancy_id = serializers.PrimaryKeyRelatedField(
        source="tenancy",
        queryset=Tenancy.objects.none(),
        write_only=True,
    )
    category_display = serializers.CharField(
        source="get_category_display",
        read_only=True,
    )
    property_name = serializers.CharField(source="property.property_name", read_only=True)
    property_unit_name = serializers.CharField(
        source="property_unit.unit_name",
        read_only=True,
        allow_null=True,
    )
    tenancy_reference = serializers.CharField(
        source="tenancy.agreement_reference",
        read_only=True,
    )
    tenant_name = serializers.SerializerMethodField()
    description = serializers.CharField(max_length=5000)
    photos = serializers.ListField(
        child=serializers.FileField(),
        required=False,
        write_only=True,
        max_length=MAX_MAINTENANCE_PHOTOS,
    )
    photo_files = MaintenanceRequestPhotoSerializer(
        source="photos",
        many=True,
        read_only=True,
    )
    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True,
    )
    updates = MaintenanceRequestUpdateSerializer(many=True, read_only=True)

    class Meta:
        model = MaintenanceRequest
        fields = [
            "id",
            "tenancy_id",
            "property_name",
            "property_unit_name",
            "tenancy_reference",
            "tenant_name",
            "category",
            "category_display",
            "description",
            "preferred_access_time",
            "status",
            "status_display",
            "created_at",
            "photos",
            "photo_files",
            "updates",
        ]
        read_only_fields = [
            "id",
            "property_name",
            "property_unit_name",
            "tenancy_reference",
            "tenant_name",
            "category_display",
            "status",
            "status_display",
            "created_at",
            "photo_files",
            "updates",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        organization = self.context.get("organization")
        if request and organization:
            today = timezone.localdate()
            self.fields["tenancy_id"].queryset = Tenancy.objects.filter(
                organization=organization,
                organization__is_active=True,
                organization__is_deleted=False,
                tenant__user=request.user,
                tenant__organization=organization,
                tenant__is_deleted=False,
                tenant__status=TenantStatus.ACTIVE,
                status=TenancyStatus.ACTIVE,
                start_date__lte=today,
                is_deleted=False,
                property__organization=organization,
                property__is_deleted=False,
            ).filter(
                Q(end_date__isnull=True)
                | Q(end_date__gte=today)
            )

    def get_tenant_name(self, obj):
        return f"{obj.tenant.first_name} {obj.tenant.last_name}".strip()

    def validate_category(self, value):
        if value not in MaintenanceRequestCategory.values:
            raise serializers.ValidationError("Select a valid maintenance category.")
        return value

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Describe the maintenance issue.")
        return value

    def validate_preferred_access_time(self, value):
        return value.strip()

    def validate_photos(self, photos):
        for photo in photos:
            if photo.size > MAX_FILE_SIZE:
                raise serializers.ValidationError(
                    "Each photo must be 10 MB or smaller."
                )
            validate_image_upload(photo)
        return photos

    def create(self, validated_data):
        photos = validated_data.pop("photos", [])
        tenancy = validated_data["tenancy"]
        maintenance_request = MaintenanceRequest.objects.create(
            organization=self.context["organization"],
            tenancy=tenancy,
            property=tenancy.property,
            property_unit=tenancy.property_unit,
            tenant=tenancy.tenant,
            **{
                key: value
                for key, value in validated_data.items()
                if key != "tenancy"
            },
        )
        for photo in photos:
            original_filename = os.path.basename(photo.name.replace("\\", "/"))[:255]
            MaintenanceRequestPhoto.objects.create(
                maintenance_request=maintenance_request,
                file=photo,
                original_filename=original_filename,
            )
        return maintenance_request


class WorkOrderSerializer(serializers.ModelSerializer):
    maintenance_request_id = serializers.UUIDField(
        source="maintenance_request.id",
        read_only=True,
    )
    property_id = serializers.UUIDField(
        source="maintenance_request.property.id",
        read_only=True,
    )
    work_order_reference = serializers.CharField(read_only=True)
    priority_display = serializers.CharField(
        source="get_priority_display",
        read_only=True,
    )
    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True,
    )
    property_name = serializers.CharField(
        source="maintenance_request.property.property_name",
        read_only=True,
    )
    property_unit_name = serializers.CharField(
        source="maintenance_request.property_unit.unit_name",
        read_only=True,
        allow_null=True,
    )
    tenant_name = serializers.SerializerMethodField()
    assigned_to_name = serializers.SerializerMethodField()
    assigned_contractor_id = serializers.UUIDField(
        source="assigned_contractor.id",
        read_only=True,
        allow_null=True,
    )
    assigned_contractor_name = serializers.SerializerMethodField()
    assigned_at = serializers.DateTimeField(read_only=True)
    started_at = serializers.DateTimeField(read_only=True)
    completed_at = serializers.DateTimeField(read_only=True)
    completion_notes = serializers.CharField(read_only=True)

    class Meta:
        model = WorkOrder
        fields = [
            "id",
            "work_order_reference",
            "maintenance_request_id",
            "property_id",
            "property_name",
            "property_unit_name",
            "tenant_name",
            "title",
            "description",
            "priority",
            "priority_display",
            "status",
            "status_display",
            "scheduled_date",
            "assigned_to",
            "assigned_to_name",
            "assigned_contractor_id",
            "assigned_contractor_name",
            "assigned_at",
            "started_at",
            "completed_at",
            "completion_notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "work_order_reference",
            "maintenance_request_id",
            "property_id",
            "property_name",
            "property_unit_name",
            "tenant_name",
            "priority_display",
            "status_display",
            "assigned_to",
            "assigned_to_name",
            "assigned_contractor_id",
            "assigned_contractor_name",
            "assigned_at",
            "started_at",
            "completed_at",
            "completion_notes",
            "created_at",
            "updated_at",
        ]

    def get_tenant_name(self, obj):
        tenant = obj.maintenance_request.tenant
        return f"{tenant.first_name} {tenant.last_name}".strip()

    def get_assigned_to_name(self, obj):
        if obj.assigned_contractor_id:
            return obj.assigned_contractor.name
        if not obj.assigned_to:
            return None
        return obj.assigned_to.full_name or obj.assigned_to.email

    def get_assigned_contractor_name(self, obj):
        if not obj.assigned_contractor_id:
            return None
        return obj.assigned_contractor.name


class WorkOrderCreateSerializer(serializers.Serializer):
    maintenance_request_id = serializers.UUIDField()
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(max_length=5000, required=False, allow_blank=True)
    priority = serializers.ChoiceField(
        choices=WorkOrderPriority.choices,
        default=WorkOrderPriority.MEDIUM,
    )
    scheduled_date = serializers.DateField(required=False, allow_null=True)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("A work order title is required.")
        return value

    def validate_description(self, value):
        return value.strip()


class WorkOrderUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(
        max_length=5000,
        required=False,
        allow_blank=True,
    )
    priority = serializers.ChoiceField(
        choices=WorkOrderPriority.choices,
        required=False,
    )
    status = serializers.ChoiceField(
        choices=WorkOrderStatus.choices,
        required=False,
    )
    scheduled_date = serializers.DateField(required=False, allow_null=True)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("A work order title is required.")
        return value


class WorkOrderAssignmentSerializer(serializers.Serializer):
    assigned_to = serializers.UUIDField(required=False)
    contractor_id = serializers.UUIDField(required=False)

    def validate(self, attrs):
        if ("assigned_to" in attrs) == ("contractor_id" in attrs):
            raise serializers.ValidationError(
                "Provide exactly one of assigned_to or contractor_id."
            )
        return attrs


class WorkOrderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=WorkOrderStatus.choices)
    notes = serializers.CharField(max_length=2000)

    def validate_notes(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Add a note for this work-order update.")
        return value


class WorkOrderAssigneeSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    user_id = serializers.UUIDField(required=False)
    name = serializers.CharField()
    email = serializers.EmailField()
    role = serializers.CharField()
    assignment_type = serializers.ChoiceField(choices=["USER", "CONTRACTOR"])


class WorkOrderCostSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(
        source="get_category_display",
        read_only=True,
    )
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = WorkOrderCost
        fields = [
            "id",
            "category",
            "category_display",
            "description",
            "amount",
            "currency",
            "incurred_on",
            "created_by",
            "created_by_name",
            "created_at",
        ]
        read_only_fields = fields

    def get_created_by_name(self, obj):
        if not obj.created_by:
            return None
        return obj.created_by.full_name or obj.created_by.email


class WorkOrderCostCreateSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=WorkOrderCostCategory.choices)
    description = serializers.CharField(max_length=500)
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    incurred_on = serializers.DateField(required=False)

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Describe this work-order cost.")
        return value


class WorkOrderPhotoSerializer(serializers.ModelSerializer):
    phase_display = serializers.CharField(source="get_phase_display", read_only=True)
    uploaded_by_name = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = WorkOrderPhoto
        fields = [
            "id",
            "phase",
            "phase_display",
            "original_filename",
            "uploaded_by_name",
            "created_at",
            "download_url",
        ]
        read_only_fields = fields

    def get_uploaded_by_name(self, obj):
        if not obj.uploaded_by:
            return None
        return obj.uploaded_by.full_name or obj.uploaded_by.email

    def get_download_url(self, obj):
        from django.urls import reverse

        return reverse(
            "work-order-photo-download",
            kwargs={"work_order_id": obj.work_order_id, "photo_id": obj.id},
        )


class WorkOrderPhotoCreateSerializer(serializers.Serializer):
    phase = serializers.ChoiceField(choices=WorkOrderPhotoPhase.choices)
    photo = serializers.FileField()

    def validate_photo(self, photo):
        if photo.size > MAX_FILE_SIZE:
            raise serializers.ValidationError("Each photo must be 10 MB or smaller.")
        validate_image_upload(photo)
        return photo


class WorkOrderHistoryUpdateSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = WorkOrderUpdate
        fields = ["status", "status_display", "notes", "author_name", "created_at"]
        read_only_fields = fields

    def get_author_name(self, obj):
        if not obj.created_by:
            return None
        return obj.created_by.full_name or obj.created_by.email


class WorkOrderHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    photos = WorkOrderPhotoSerializer(many=True, read_only=True)
    updates = WorkOrderHistoryUpdateSerializer(many=True, read_only=True)
    total_cost = serializers.SerializerMethodField()

    class Meta:
        model = WorkOrder
        fields = [
            "id",
            "work_order_reference",
            "title",
            "status",
            "status_display",
            "scheduled_date",
            "started_at",
            "completed_at",
            "completion_notes",
            "currency",
            "total_cost",
            "photos",
            "updates",
        ]
        read_only_fields = fields

    currency = serializers.CharField(source="organization.currency", read_only=True)

    def get_total_cost(self, obj):
        return sum(
            (cost.amount for cost in obj.cost_entries.all()),
            Decimal("0.00"),
        )


class PropertyMaintenanceHistorySerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    property_unit_name = serializers.CharField(
        source="property_unit.unit_name",
        read_only=True,
        allow_null=True,
    )
    tenant_name = serializers.SerializerMethodField()
    updates = MaintenanceRequestUpdateSerializer(many=True, read_only=True)
    work_order = serializers.SerializerMethodField()

    class Meta:
        model = MaintenanceRequest
        fields = [
            "id",
            "category",
            "category_display",
            "description",
            "status",
            "status_display",
            "property_unit_name",
            "tenant_name",
            "created_at",
            "updated_at",
            "updates",
            "work_order",
        ]
        read_only_fields = fields

    def get_tenant_name(self, obj):
        return f"{obj.tenant.first_name} {obj.tenant.last_name}".strip()

    def get_work_order(self, obj):
        try:
            work_order = obj.work_order
        except WorkOrder.DoesNotExist:
            return None
        return WorkOrderHistorySerializer(work_order, context=self.context).data
