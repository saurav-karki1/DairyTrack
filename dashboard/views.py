"""
Dashboard views for DairyTrack.

NOTE: All data used in this module is DUMMY_DATA for UI demonstration only.
Real data will be fetched from MySQL using parameterized raw SQL in a later
backend implementation stage.
"""

import json
from django.shortcuts import render


# ---------------------------------------------------------------------------
# DUMMY_DATA — Replace every value below with real MySQL queries later.
# ---------------------------------------------------------------------------
DUMMY_SUMMARY_CARDS = {
    "total_farmers": 48,
    "today_collection_litres": 312.5,
    "morning_collection": 178.0,
    "evening_collection": 134.5,
    "total_payments_npr": 184500,
    "outstanding_dues_npr": 12300,
}

DUMMY_RECENT_COLLECTION = [
    {"farmer_name": "Ram Bahadur Thapa",   "time": "Morning", "quantity": 8.5,  "date": "2026-11-26"},
    {"farmer_name": "Sita Devi Sharma",    "time": "Evening", "quantity": 6.0,  "date": "2026-11-26"},
    {"farmer_name": "Hari Prasad Paudel",  "time": "Morning", "quantity": 10.0, "date": "2026-11-26"},
    {"farmer_name": "Kamala Karki",        "time": "Evening", "quantity": 7.5,  "date": "2026-11-26"},
    {"farmer_name": "Bishnu Maya Gurung",  "time": "Morning", "quantity": 9.0,  "date": "2026-11-26"},
    {"farmer_name": "Laxman Adhikari",     "time": "Evening", "quantity": 5.5,  "date": "2026-11-26"},
]

DUMMY_RECENT_PAYMENTS = [
    {"farmer_name": "Ram Bahadur Thapa",  "amount_npr": 4250, "date": "2026-11-25", "status": "Paid"},
    {"farmer_name": "Sita Devi Sharma",   "amount_npr": 3100, "date": "2026-11-25", "status": "Paid"},
    {"farmer_name": "Hari Prasad Paudel", "amount_npr": 5000, "date": "2026-11-24", "status": "Paid"},
    {"farmer_name": "Kamala Karki",       "amount_npr": 2800, "date": "2026-11-24", "status": "Pending"},
    {"farmer_name": "Bishnu Maya Gurung", "amount_npr": 4600, "date": "2026-11-23", "status": "Paid"},
    {"farmer_name": "Laxman Adhikari",    "amount_npr": 2750, "date": "2026-11-23", "status": "Pending"},
]

# Chart data: last 7 days morning vs evening collection (litres)
DUMMY_CHART_DATA = {
    "labels": ["Nov 20", "Nov 21", "Nov 22", "Nov 23", "Nov 24", "Nov 25", "Nov 26"],
    "morning": [165.0, 170.5, 158.0, 182.0, 175.5, 169.0, 178.0],
    "evening": [120.5, 130.0, 118.5, 140.0, 132.5, 128.0, 134.5],
}
# ---------------------------------------------------------------------------
# END DUMMY_DATA
# ---------------------------------------------------------------------------


def dashboard_view(request):
    """Render the main administrator dashboard with DUMMY_DATA cards and tables."""
    context = {
        "page_title": "Dashboard",
        "active_nav": "dashboard",
        "cards": DUMMY_SUMMARY_CARDS,
        "recent_collection": DUMMY_RECENT_COLLECTION,
        "recent_payments": DUMMY_RECENT_PAYMENTS,
        # Pass chart data as a JSON string so JavaScript can consume it safely.
        "chart_data_json": json.dumps(DUMMY_CHART_DATA),
    }
    return render(request, "dashboard/dashboard.html", context)


# --- Placeholder views for modules not yet implemented ---

def farmers_view(request):
    """Placeholder: Farmers module (not yet implemented)."""
    return render(request, "dashboard/placeholder.html", {
        "page_title": "Farmers",
        "active_nav": "farmers",
        "module_name": "Farmers",
        "module_description": "Register and manage farmer profiles, animal details, and account status.",
        "module_icon": "farmer",
    })


def milk_collection_view(request):
    """Placeholder: Daily Milk Collection module (not yet implemented)."""
    return render(request, "dashboard/placeholder.html", {
        "page_title": "Daily Milk Collection",
        "active_nav": "milk_collection",
        "module_name": "Daily Milk Collection",
        "module_description": "Record morning and evening milk collection quantities for each farmer.",
        "module_icon": "milk",
    })


def fat_snf_view(request):
    """Placeholder: Fat & SNF Test module (not yet implemented)."""
    return render(request, "dashboard/placeholder.html", {
        "page_title": "Fat & SNF Test",
        "active_nav": "fat_snf_test",
        "module_name": "Fat & Lactometer / SNF Test",
        "module_description": "Record and manage fat percentage and SNF quality test results for milk collection.",
        "module_icon": "test",
    })


def payments_view(request):
    """Placeholder: Payments & Dues module (not yet implemented)."""
    return render(request, "dashboard/placeholder.html", {
        "page_title": "Payments & Dues",
        "active_nav": "payments_dues",
        "module_name": "Payments & Dues",
        "module_description": "Calculate and manage farmer payments, dues, and payment history.",
        "module_icon": "payment",
    })


def reports_view(request):
    """Placeholder: Reports module (not yet implemented)."""
    return render(request, "dashboard/placeholder.html", {
        "page_title": "Reports",
        "active_nav": "reports",
        "module_name": "Reports",
        "module_description": "Generate daily, monthly, and custom reports on milk collection, quality, and payments.",
        "module_icon": "report",
    })
