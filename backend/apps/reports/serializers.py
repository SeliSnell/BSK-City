from rest_framework import serializers


class CurrencyFinancialSummarySerializer(serializers.Serializer):
    currency = serializers.CharField()
    rent_billed = serializers.DecimalField(max_digits=20, decimal_places=2)
    payments_received = serializers.DecimalField(max_digits=20, decimal_places=2)
    outstanding_balance = serializers.DecimalField(max_digits=20, decimal_places=2)


class DashboardStatsSerializer(serializers.Serializer):
    as_of_date = serializers.DateField()
    financial_period_start = serializers.DateField()
    financial_period_end = serializers.DateField()
    tenancy_expiry_window_days = serializers.IntegerField()
    total_estates = serializers.IntegerField()
    total_properties = serializers.IntegerField()
    occupied_properties = serializers.IntegerField()
    vacant_properties = serializers.IntegerField()
    total_units = serializers.IntegerField()
    occupied_units = serializers.IntegerField()
    vacant_units = serializers.IntegerField()
    active_tenancies = serializers.IntegerField()
    matching_tenancies = serializers.IntegerField()
    expiring_tenancies = serializers.IntegerField()
    financial_metrics_available = serializers.BooleanField()
    financials_by_currency = CurrencyFinancialSummarySerializer(
        many=True,
        allow_null=True,
    )
    maintenance_tracking_available = serializers.BooleanField()
    open_maintenance_requests = serializers.IntegerField(allow_null=True)
    completed_maintenance_requests = serializers.IntegerField(allow_null=True)


class OperationsMaintenanceRequestSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    category = serializers.CharField()
    category_display = serializers.CharField()
    property_name = serializers.CharField()
    property_unit_name = serializers.CharField(allow_null=True)
    tenant_name = serializers.CharField()
    status = serializers.CharField()
    status_display = serializers.CharField()
    description = serializers.CharField()
    created_at = serializers.DateTimeField()


class OperationsDashboardStatsSerializer(serializers.Serializer):
    as_of_date = serializers.DateField()
    open_maintenance_requests = serializers.IntegerField()
    urgent_maintenance_requests = serializers.IntegerField()
    submitted_maintenance_requests = serializers.IntegerField()
    under_review_maintenance_requests = serializers.IntegerField()
    in_progress_maintenance_requests = serializers.IntegerField()
    completed_maintenance_requests = serializers.IntegerField()
    rejected_maintenance_requests = serializers.IntegerField()
    upcoming_inspections = serializers.IntegerField(allow_null=True)
    overdue_work_orders = serializers.IntegerField(allow_null=True)
    contractor_activity = serializers.IntegerField(allow_null=True)
    recent_maintenance_requests = OperationsMaintenanceRequestSerializer(many=True)
