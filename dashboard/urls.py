from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/",        views.dashboard_view,       name="dashboard"),
    path("farmers/",          views.farmers_view,          name="farmers"),
    path("milk-collection/",  views.milk_collection_view,  name="milk_collection"),
    path("fat-snf-test/",     views.fat_snf_view,          name="fat_snf_test"),
    path("payments-dues/",    views.payments_view,         name="payments_dues"),
    path("reports/",          views.reports_view,          name="reports"),
]
