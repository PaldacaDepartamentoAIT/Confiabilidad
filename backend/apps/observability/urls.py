from django.urls import path

from apps.observability.api import RecipientDeleteView, RecipientListCreateView, status_view

urlpatterns = [
    path("status/", status_view, name="observability-status"),
    path("recipients/", RecipientListCreateView.as_view(), name="observability-recipients"),
    path(
        "recipients/<int:pk>/",
        RecipientDeleteView.as_view(),
        name="observability-recipient-delete",
    ),
]
