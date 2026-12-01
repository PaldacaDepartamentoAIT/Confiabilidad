from django.contrib import admin
from django.http import HttpRequest, JsonResponse
from django.urls import include, path

from apps.observability.api import status_view


def health(_request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/observability/status/", status_view, name="observability-status"),
    path("api/", include("apps.accounts.api.urls")),
    path("_allauth/", include("allauth.headless.urls")),
]
