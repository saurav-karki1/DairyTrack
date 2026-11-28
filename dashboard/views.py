"""
Dashboard views for DairyTrack.

NOTE: All data used in this module is DUMMY_DATA for UI demonstration only.
Real data will be fetched from MySQL using parameterized raw SQL in a later
backend implementation stage.
"""

import datetime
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

# Dummy farmer list for Farmers Management UI preview.
# Each farmer strictly stores only the three confirmed fields (full_name, phone, address)
# alongside a cooperative-scoped display ID (farmer_id).
DUMMY_FARMERS = [
    {"farmer_id": "F-001", "full_name": "Ram Bahadur Thapa",  "phone": "9841234501", "address": "Ward 4, Panchkhal, Kavre"},
    {"farmer_id": "F-002", "full_name": "Sita Devi Sharma",   "phone": "9841234502", "address": "Ward 2, Banepa, Kavre"},
    {"farmer_id": "F-003", "full_name": "Hari Prasad Paudel", "phone": "9841234503", "address": "Ward 5, Panauti, Kavre"},
    {"farmer_id": "F-004", "full_name": "Kamala Karki",       "phone": "9841234504", "address": "Ward 3, Dhulikhel, Kavre"},
    {"farmer_id": "F-005", "full_name": "Bishnu Maya Gurung", "phone": "9841234505", "address": "Ward 1, Namobuddha, Kavre"},
    {"farmer_id": "F-006", "full_name": "Laxman Adhikari",    "phone": "9841234506", "address": "Ward 6, Panchkhal, Kavre"},
    {"farmer_id": "F-007", "full_name": "Gita Kumari Tamang", "phone": "9841234507", "address": "Ward 7, Mandandeupur, Kavre"},
    {"farmer_id": "F-008", "full_name": "Nabin Raj Bhandari", "phone": "9841234508", "address": "Ward 4, Banepa, Kavre"},
]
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


def farmers_view(request):
    """Render the Farmer Management UI page with DUMMY_DATA (MySQL CRUD pending)."""
    context = {
        "page_title": "Farmers",
        "active_nav": "farmers",
        "farmers": DUMMY_FARMERS,
        "total_farmers": len(DUMMY_FARMERS),
        "farmers_json": DUMMY_FARMERS,
    }
    return render(request, "dashboard/farmers.html", context)


def _build_dummy_collections():
    """
    Build sample milk collection records anchored to today's date so the
    Daily Milk Collection summary cards (Today Total / Morning / Evening)
    match the sample table rows accurately.
    """
    today = datetime.date.today()
    yesterday = (today - datetime.timedelta(days=1)).isoformat()
    two_days_ago = (today - datetime.timedelta(days=2)).isoformat()
    today_str = today.isoformat()

    records = [
        {"collection_id": "MC-001", "farmer_id": "F-001", "farmer_name": "Ram Bahadur Thapa",  "collection_date": today_str,    "session": "Morning", "quantity": 8.50},
        {"collection_id": "MC-002", "farmer_id": "F-002", "farmer_name": "Sita Devi Sharma",   "collection_date": today_str,    "session": "Morning", "quantity": 6.25},
        {"collection_id": "MC-003", "farmer_id": "F-003", "farmer_name": "Hari Prasad Paudel", "collection_date": today_str,    "session": "Morning", "quantity": 10.00},
        {"collection_id": "MC-004", "farmer_id": "F-004", "farmer_name": "Kamala Karki",       "collection_date": today_str,    "session": "Evening", "quantity": 7.50},
        {"collection_id": "MC-005", "farmer_id": "F-005", "farmer_name": "Bishnu Maya Gurung", "collection_date": today_str,    "session": "Evening", "quantity": 9.00},
        {"collection_id": "MC-006", "farmer_id": "F-006", "farmer_name": "Laxman Adhikari",    "collection_date": yesterday,    "session": "Morning", "quantity": 5.50},
        {"collection_id": "MC-007", "farmer_id": "F-007", "farmer_name": "Gita Kumari Tamang", "collection_date": yesterday,    "session": "Evening", "quantity": 7.00},
        {"collection_id": "MC-008", "farmer_id": "F-008", "farmer_name": "Nabin Raj Bhandari", "collection_date": two_days_ago, "session": "Morning", "quantity": 11.25},
    ]
    return today_str, records


def milk_collection_view(request):
    """Render the Daily Milk Collection UI page with DUMMY_DATA (MySQL CRUD pending)."""
    today_str, collections = _build_dummy_collections()
    today_morning = sum(
        row["quantity"]
        for row in collections
        if row["collection_date"] == today_str and row["session"] == "Morning"
    )
    today_evening = sum(
        row["quantity"]
        for row in collections
        if row["collection_date"] == today_str and row["session"] == "Evening"
    )
    context = {
        "page_title": "Daily Milk Collection",
        "active_nav": "milk_collection",
        "today_date": today_str,
        "today_total_litres": today_morning + today_evening,
        "today_morning_litres": today_morning,
        "today_evening_litres": today_evening,
        "collections": collections,
        "total_collections": len(collections),
        "farmers_json": DUMMY_FARMERS,
        "collections_json": collections,
    }
    return render(request, "dashboard/milk_collection.html", context)


# --- Placeholder views for modules not yet implemented ---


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

