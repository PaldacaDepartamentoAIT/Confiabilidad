from django.urls import path

from apps.companies.api.views import AppCompaniesView, BrowserCompaniesView

urlpatterns = [
    path("browser/v1/companies", BrowserCompaniesView.as_view(), name="companies-browser"),
    path("app/v1/companies", AppCompaniesView.as_view(), name="companies-app"),
]
