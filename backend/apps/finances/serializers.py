from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.tenancies.models import Tenancy
from .models import (
    Charge,
    Payment,
    PaymentAllocation,
    PaymentReceipt,
    PaymentReversal,
)


class PaymentReceiptRequestSerializer(serializers.Serializer):
    payment = serializers.PrimaryKeyRelatedField(queryset=Payment.objects.none())

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if organization:
            fields["payment"].queryset = Payment.objects.filter(
                organization=organization,
                organization__is_active=True,
                organization__is_deleted=False,
                tenant__is_deleted=False,
                tenancy__is_deleted=False,
                tenancy__property__is_deleted=False,
            )
        return fields


class PaymentReceiptSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(
        source="organization.id",
        read_only=True,
    )
    payment_id = serializers.UUIDField(read_only=True)
    payment_reference = serializers.CharField(
        source="payment.payment_reference",
        read_only=True,
    )
    issued_by_email = serializers.EmailField(
        source="issued_by.email",
        read_only=True,
    )

    class Meta:
        model = PaymentReceipt
        fields = [
            "id",
            "organization_id",
            "payment_id",
            "payment_reference",
            "receipt_number",
            "receipt_data",
            "issued_by",
            "issued_by_email",
            "issued_at",
            "created_at",
        ]
        read_only_fields = fields


class PaymentReversalRequestSerializer(serializers.Serializer):
    reason = serializers.CharField(trim_whitespace=True, allow_blank=False)


class PaymentReversalSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(
        source="organization.id",
        read_only=True,
    )
    payment_id = serializers.UUIDField(read_only=True)
    payment_reference = serializers.CharField(
        source="payment.payment_reference",
        read_only=True,
    )
    reversed_by_email = serializers.EmailField(
        source="reversed_by.email",
        read_only=True,
    )

    class Meta:
        model = PaymentReversal
        fields = [
            "id",
            "organization_id",
            "payment_id",
            "payment_reference",
            "reason",
            "reversed_by",
            "reversed_by_email",
            "reversed_at",
            "created_at",
        ]
        read_only_fields = fields


class ChargeSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(
        source="organization.id",
        read_only=True,
    )
    organization_name = serializers.CharField(
        source="organization.name",
        read_only=True,
    )
    tenancy_reference = serializers.CharField(
        source="tenancy.agreement_reference",
        read_only=True,
    )
    tenant_reference = serializers.CharField(
        source="tenancy.tenant.tenant_reference",
        read_only=True,
    )
    tenant_name = serializers.SerializerMethodField()
    property_reference = serializers.CharField(
        source="tenancy.property.property_reference",
        read_only=True,
    )
    property_name = serializers.CharField(
        source="tenancy.property.property_name",
        read_only=True,
    )
    created_by_email = serializers.EmailField(
        source="created_by.email",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Charge
        fields = [
            "id",
            "organization_id",
            "organization_name",
            "tenancy",
            "tenancy_reference",
            "tenant_reference",
            "tenant_name",
            "property_reference",
            "property_name",
            "charge_type",
            "description",
            "amount",
            "currency",
            "due_date",
            "billing_period_start",
            "billing_period_end",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "organization_name",
            "tenancy_reference",
            "tenant_reference",
            "tenant_name",
            "property_reference",
            "property_name",
            "currency",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "description": {"required": False, "allow_blank": True},
            "billing_period_start": {"required": False, "allow_null": True},
            "billing_period_end": {"required": False, "allow_null": True},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if organization:
            fields["tenancy"].queryset = Tenancy.objects.filter(
                organization=organization,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            )
        else:
            fields["tenancy"].queryset = Tenancy.objects.none()
        return fields

    def get_tenant_name(self, obj):
        return f"{obj.tenancy.tenant.first_name} {obj.tenancy.tenant.last_name}".strip()

    def validate(self, attrs):
        organization = self.context.get("active_organization")
        if not organization:
            raise serializers.ValidationError(
                "An active organization membership is required to manage charges."
            )

        tenancy = attrs.get(
            "tenancy",
            self.instance.tenancy if self.instance else None,
        )
        if not self.instance and not tenancy:
            raise serializers.ValidationError({"tenancy": "This field is required."})
        if tenancy and tenancy.organization_id != organization.id:
            raise serializers.ValidationError(
                {"tenancy": "Tenancy must belong to the active organization."}
            )

        candidate = Charge(
            organization=organization,
            tenancy=tenancy,
            charge_type=attrs.get(
                "charge_type",
                self.instance.charge_type if self.instance else None,
            ),
            description=attrs.get(
                "description",
                self.instance.description if self.instance else "",
            ),
            amount=attrs.get(
                "amount",
                self.instance.amount if self.instance else None,
            ),
            currency=self.instance.currency if self.instance else "",
            due_date=attrs.get(
                "due_date",
                self.instance.due_date if self.instance else None,
            ),
            billing_period_start=attrs.get(
                "billing_period_start",
                self.instance.billing_period_start if self.instance else None,
            ),
            billing_period_end=attrs.get(
                "billing_period_end",
                self.instance.billing_period_end if self.instance else None,
            ),
        )
        if self.instance:
            candidate.pk = self.instance.pk
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return attrs


class PaymentSerializer(serializers.ModelSerializer):
    reversal = PaymentReversalSerializer(
        read_only=True,
        allow_null=True,
    )
    organization_id = serializers.UUIDField(
        source="organization.id",
        read_only=True,
    )
    organization_name = serializers.CharField(
        source="organization.name",
        read_only=True,
    )
    tenant_reference = serializers.CharField(
        source="tenant.tenant_reference",
        read_only=True,
    )
    tenant_name = serializers.SerializerMethodField()
    tenancy_reference = serializers.CharField(
        source="tenancy.agreement_reference",
        read_only=True,
    )
    property_reference = serializers.CharField(
        source="tenancy.property.property_reference",
        read_only=True,
    )
    property_name = serializers.CharField(
        source="tenancy.property.property_name",
        read_only=True,
    )
    recorded_by_email = serializers.EmailField(
        source="recorded_by.email",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Payment
        fields = [
            "id",
            "organization_id",
            "organization_name",
            "tenant",
            "tenant_reference",
            "tenant_name",
            "tenancy",
            "tenancy_reference",
            "property_reference",
            "property_name",
            "payment_reference",
            "amount",
            "currency",
            "payment_method",
            "payment_date",
            "transaction_reference",
            "payment_status",
            "reversal",
            "recorded_by",
            "recorded_by_email",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "organization_name",
            "tenant",
            "tenant_reference",
            "tenant_name",
            "tenancy_reference",
            "property_reference",
            "property_name",
            "payment_reference",
            "currency",
            "payment_status",
            "recorded_by",
            "recorded_by_email",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "transaction_reference": {"required": False, "allow_blank": True},
            "notes": {"required": False, "allow_blank": True},
        }

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if organization:
            fields["tenancy"].queryset = Tenancy.objects.filter(
                organization=organization,
                is_deleted=False,
                organization__is_active=True,
                organization__is_deleted=False,
            )
        else:
            fields["tenancy"].queryset = Tenancy.objects.none()
        return fields

    def get_tenant_name(self, obj):
        return f"{obj.tenant.first_name} {obj.tenant.last_name}".strip()

    def validate(self, attrs):
        organization = self.context.get("active_organization")
        if not organization:
            raise serializers.ValidationError(
                "An active organization membership is required to record payments."
            )

        tenancy = attrs.get("tenancy")
        if not tenancy:
            raise serializers.ValidationError({"tenancy": "This field is required."})
        if tenancy.organization_id != organization.id:
            raise serializers.ValidationError(
                {"tenancy": "Tenancy must belong to the active organization."}
            )

        candidate = Payment(
            organization=organization,
            tenant=tenancy.tenant,
            tenancy=tenancy,
            amount=attrs.get("amount"),
            currency=tenancy.currency,
            payment_method=attrs.get("payment_method"),
            payment_date=attrs.get("payment_date"),
            transaction_reference=attrs.get("transaction_reference", ""),
            notes=attrs.get("notes", ""),
        )
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return attrs


class PaymentAllocationSerializer(serializers.ModelSerializer):
    organization_id = serializers.UUIDField(
        source="organization.id",
        read_only=True,
    )
    payment_reference = serializers.CharField(
        source="payment.payment_reference",
        read_only=True,
    )
    payment_amount = serializers.DecimalField(
        source="payment.amount",
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    payment_currency = serializers.CharField(
        source="payment.currency",
        read_only=True,
    )
    charge_type = serializers.CharField(
        source="charge.charge_type",
        read_only=True,
    )
    charge_description = serializers.CharField(
        source="charge.description",
        read_only=True,
    )
    charge_amount = serializers.DecimalField(
        source="charge.amount",
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    charge_due_date = serializers.DateField(
        source="charge.due_date",
        read_only=True,
    )
    tenancy_reference = serializers.CharField(
        source="payment.tenancy.agreement_reference",
        read_only=True,
    )
    tenant_reference = serializers.CharField(
        source="payment.tenant.tenant_reference",
        read_only=True,
    )
    created_by_email = serializers.EmailField(
        source="created_by.email",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = PaymentAllocation
        fields = [
            "id",
            "organization_id",
            "payment",
            "payment_reference",
            "payment_amount",
            "payment_currency",
            "charge",
            "charge_type",
            "charge_description",
            "charge_amount",
            "charge_due_date",
            "tenancy_reference",
            "tenant_reference",
            "allocated_amount",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "organization_id",
            "payment_reference",
            "payment_amount",
            "payment_currency",
            "charge_type",
            "charge_description",
            "charge_amount",
            "charge_due_date",
            "tenancy_reference",
            "tenant_reference",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]

    def get_fields(self):
        fields = super().get_fields()
        organization = self.context.get("active_organization")
        if organization:
            fields["payment"].queryset = Payment.objects.filter(
                organization=organization,
                organization__is_active=True,
                organization__is_deleted=False,
                tenant__is_deleted=False,
                tenancy__is_deleted=False,
            )
            fields["charge"].queryset = Charge.objects.filter(
                organization=organization,
                organization__is_active=True,
                organization__is_deleted=False,
                tenancy__is_deleted=False,
            )
        else:
            fields["payment"].queryset = Payment.objects.none()
            fields["charge"].queryset = Charge.objects.none()
        return fields

    def validate(self, attrs):
        organization = self.context.get("active_organization")
        if not organization:
            raise serializers.ValidationError(
                "An active organization membership is required to allocate payments."
            )

        payment = attrs.get("payment")
        charge = attrs.get("charge")
        if not payment:
            raise serializers.ValidationError({"payment": "This field is required."})
        if not charge:
            raise serializers.ValidationError({"charge": "This field is required."})
        if payment.organization_id != organization.id:
            raise serializers.ValidationError(
                {"payment": "Payment must belong to the active organization."}
            )
        if charge.organization_id != organization.id:
            raise serializers.ValidationError(
                {"charge": "Charge must belong to the active organization."}
            )

        candidate = PaymentAllocation(
            organization=organization,
            payment=payment,
            charge=charge,
            allocated_amount=attrs.get("allocated_amount"),
        )
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return attrs


class ChargeBalanceSerializer(serializers.Serializer):
    charge_id = serializers.UUIDField(source="id", read_only=True)
    tenancy_id = serializers.UUIDField(source="tenancy.id", read_only=True)
    tenancy_reference = serializers.CharField(
        source="tenancy.agreement_reference",
        read_only=True,
    )
    tenant_id = serializers.UUIDField(source="tenancy.tenant.id", read_only=True)
    tenant_reference = serializers.CharField(
        source="tenancy.tenant.tenant_reference",
        read_only=True,
    )
    tenant_name = serializers.SerializerMethodField()
    property_reference = serializers.CharField(
        source="tenancy.property.property_reference",
        read_only=True,
    )
    charge_type = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    amount_charged = serializers.DecimalField(
        source="amount",
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    amount_paid = serializers.DecimalField(
        max_digits=20,
        decimal_places=2,
        read_only=True,
    )
    outstanding_balance = serializers.DecimalField(
        max_digits=20,
        decimal_places=2,
        read_only=True,
    )
    currency = serializers.CharField(read_only=True)
    due_date = serializers.DateField(read_only=True)

    def get_tenant_name(self, obj):
        return f"{obj.tenancy.tenant.first_name} {obj.tenancy.tenant.last_name}".strip()


class TenancyBalanceSerializer(serializers.Serializer):
    tenancy_id = serializers.UUIDField(read_only=True)
    tenancy_reference = serializers.CharField(read_only=True)
    tenant_id = serializers.UUIDField(read_only=True)
    tenant_reference = serializers.CharField(read_only=True)
    tenant_name = serializers.CharField(read_only=True)
    currency = serializers.CharField(read_only=True)
    amount_charged = serializers.DecimalField(
        max_digits=20,
        decimal_places=2,
        read_only=True,
    )
    amount_paid = serializers.DecimalField(
        max_digits=20,
        decimal_places=2,
        read_only=True,
    )
    outstanding_balance = serializers.DecimalField(
        max_digits=20,
        decimal_places=2,
        read_only=True,
    )


class TenantBalanceSerializer(serializers.Serializer):
    tenant_id = serializers.UUIDField(read_only=True)
    tenant_reference = serializers.CharField(read_only=True)
    tenant_name = serializers.CharField(read_only=True)
    currency = serializers.CharField(read_only=True)
    amount_charged = serializers.DecimalField(
        max_digits=20,
        decimal_places=2,
        read_only=True,
    )
    amount_paid = serializers.DecimalField(
        max_digits=20,
        decimal_places=2,
        read_only=True,
    )
    outstanding_balance = serializers.DecimalField(
        max_digits=20,
        decimal_places=2,
        read_only=True,
    )
