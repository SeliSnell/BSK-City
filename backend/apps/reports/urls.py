from django.urls import path

from .views import DashboardStatsView, OperationsDashboardStatsView


urlpatterns = [
    path("dashboard/", DashboardStatsView.as_view(), name="dashboard-stats"),
    path(
        "operations-dashboard/",
        OperationsDashboardStatsView.as_view(),
        name="operations-dashboard-stats",
    ),
]
