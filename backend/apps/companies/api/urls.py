from django.urls import path

from apps.companies.api.views import (
    AppCompaniesView,
    AppCompanyDetailView,
    BrowserCompaniesView,
    BrowserCompanyDetailView,
)

urlpatterns = [
    path("browser/v1/companies", BrowserCompaniesView.as_view(), name="companies-browser"),
    path("app/v1/companies", AppCompaniesView.as_view(), name="companies-app"),
    path(
        "browser/v1/companies/<int:company_id>",
        BrowserCompanyDetailView.as_view(),
        name="company-detail-browser",
    ),
    path(
        "app/v1/companies/<int:company_id>",
        AppCompanyDetailView.as_view(),
        name="company-detail-app",
    ),
]
