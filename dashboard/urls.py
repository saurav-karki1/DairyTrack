from django.urls import path
from . import views

urlpatterns = [
    # Dashboard
    path("dashboard/",  views.dashboard_view,      name="dashboard"),

    # Farmers
    path("farmers/",                       views.farmers_view,   name="farmers"),
    path("farmers/add/",                   views.farmer_add,     name="farmer_add"),
    path("farmers/<int:farmer_id>/edit/",  views.farmer_edit,    name="farmer_edit"),
    path("farmers/<int:farmer_id>/delete/",views.farmer_delete,  name="farmer_delete"),
    path("farmers/<int:farmer_id>/detail/",views.farmer_detail,  name="farmer_detail"),

    # Milk Collection
    path("milk-collection/",                           views.milk_collection_view, name="milk_collection"),
    path("milk-collection/add/",                       views.collection_add,       name="collection_add"),
    path("milk-collection/<int:collection_id>/edit/",  views.collection_edit,      name="collection_edit"),
    path("milk-collection/<int:collection_id>/delete/",views.collection_delete,    name="collection_delete"),
    path("milk-collection/<int:collection_id>/detail/",views.collection_detail,    name="collection_detail"),

    # Fat/SNF Tests
    path("fat-snf-test/",                  views.fat_snf_view, name="fat_snf_test"),
    path("fat-snf-test/add/",              views.test_add,     name="test_add"),
    path("fat-snf-test/<int:test_id>/delete/", views.test_delete, name="test_delete"),
    path("fat-snf-test/<int:test_id>/detail/", views.test_detail, name="test_detail"),
    path("fat-snf-test/snf-preview/",      views.snf_preview,  name="snf_preview"),

    # Rate Settings (POST only, used from fat_snf page)
    path("rates/set/", views.rate_set, name="rate_set"),

    # Payments & Dues
    path("payments-dues/",                         views.payments_view,       name="payments_dues"),
    path("payments-dues/summary/",                 views.payment_summary_api, name="payment_summary_api"),
    path("payments-dues/farmer/<int:farmer_id>/payable/", views.farmer_payable_api, name="farmer_payable_api"),
    path("payments-dues/add/",                     views.payment_add,         name="payment_add"),
    path("payments-dues/<int:payment_id>/detail/", views.payment_detail,      name="payment_detail"),
    path("payments-dues/history/",                 views.payment_history_api, name="payment_history_api"),

    # Reports & Analytics
    path("reports/",            views.reports_view,       name="reports"),
    path("reports/data/",       views.reports_data_api,   name="reports_data_api"),
    path("reports/export/csv/", views.reports_export_csv, name="reports_export_csv"),
    path("reports/export/pdf/", views.reports_export_pdf, name="reports_export_pdf"),

    # Administrator Profile
    path("profile/",            views.profile_view,       name="profile"),
]
