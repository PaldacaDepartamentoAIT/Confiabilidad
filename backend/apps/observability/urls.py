from django.urls import path

from apps.observability.api import (
    AccessView,
    AvailabilityView,
    MaintenanceView,
    MetricsView,
    NextMaintenanceView,
    RecipientDeleteView,
    RecipientListCreateView,
    TestEmailView,
    status_view,
)

urlpatterns = [
    path("status/", status_view, name="observability-status"),
    path(
        "availability/",
        AvailabilityView.as_view(),
        name="observability-availability",
    ),
    path("metrics/", MetricsView.as_view(), name="observability-metrics"),
    path("access/", AccessView.as_view(), name="observability-access"),
    path("maintenance/", MaintenanceView.as_view(), name="observability-maintenance"),
    path(
        "maintenance/next/",
        NextMaintenanceView.as_view(),
        name="observability-maintenance-next",
    ),
    path("recipients/", RecipientListCreateView.as_view(), name="observability-recipients"),
    path(
        "recipients/<int:pk>/",
        RecipientDeleteView.as_view(),
        name="observability-recipient-delete",
    ),
    path("emails/test/", TestEmailView.as_view(), name="observability-email-test"),
]
