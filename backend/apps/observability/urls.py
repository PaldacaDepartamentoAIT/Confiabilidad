from django.urls import path

from apps.observability.api import (
    AvailabilityView,
    MaintenanceView,
    MetricsView,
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
    path("maintenance/", MaintenanceView.as_view(), name="observability-maintenance"),
    path("recipients/", RecipientListCreateView.as_view(), name="observability-recipients"),
    path(
        "recipients/<int:pk>/",
        RecipientDeleteView.as_view(),
        name="observability-recipient-delete",
    ),
    path("emails/test/", TestEmailView.as_view(), name="observability-email-test"),
]
