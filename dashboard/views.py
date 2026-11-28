"""
DairyTrack – Dashboard views (full backend).

All business data is fetched / mutated via parameterised raw SQL in core.db.
Django ORM is never used for business tables.
"""

import datetime
import json
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from core import db as coredb
from core.calculations import (
    calculate_rate_per_litre,
    calculate_snf,
    calculate_total_amount,
)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_admin(request):
    """Return the administrator_accounts row for the logged-in user."""
    return coredb.get_admin_by_auth_user(request.user.id)


def _coop_id(request):
    admin = _get_admin(request)
    return admin["cooperative_id"] if admin else None


def _require_admin(request):
    """Return (admin_row, coop_id) or redirect."""
    admin = _get_admin(request)
    if not admin:
        return None, None
    return admin, admin["cooperative_id"]


def _json_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serialisable")


def _serialize_rows(rows):
    """Convert Decimal and date/datetime fields in raw SQL dicts to JSON-safe primitives."""
    out = []
    for r in rows:
        item = {}
        for k, v in r.items():
            if isinstance(v, Decimal):
                item[k] = float(v)
            elif isinstance(v, (datetime.date, datetime.datetime)):
                item[k] = v.isoformat()
            else:
                item[k] = v
        # Add UI-friendly aliases so existing templates/JS keep working
        if "id" in item:
            item["db_id"] = item["id"]
        if "farmer_code" in item:
            item["farmer_id"] = item["farmer_code"]
        if "collection_code" in item:
            item["collection_id"] = item["collection_code"]
        out.append(item)
    return out


# ─────────────────────────────────────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────────────────────────────────────

@login_required(login_url="login")
def dashboard_view(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return redirect("login")

    today = datetime.date.today().isoformat()
    summary = coredb.today_summary(coop_id, today)
    farmers_count = coredb.count_farmers(coop_id)
    recent_collections = coredb.list_collections(coop_id, date_filter=today)[:10]

    # Last 7 days chart data
    labels, morning_data, evening_data = [], [], []
    for i in range(6, -1, -1):
        d = (datetime.date.today() - datetime.timedelta(days=i)).isoformat()
        s = coredb.today_summary(coop_id, d)
        labels.append(datetime.date.fromisoformat(d).strftime("%b %d"))
        morning_data.append(float(s["morning"]))
        evening_data.append(float(s["evening"]))

    chart_data = {"labels": labels, "morning": morning_data, "evening": evening_data}

    context = {
        "page_title": "Dashboard",
        "active_nav": "dashboard",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
        "cards": {
            "total_farmers": farmers_count,
            "today_collection_litres": float(summary["total"]),
            "morning_collection": float(summary["morning"]),
            "evening_collection": float(summary["evening"]),
            "total_payments_npr": 0,
            "outstanding_dues_npr": 0,
        },
        "recent_collection": _serialize_rows(recent_collections),
        "recent_payments": [],
        "chart_data_json": chart_data,
    }
    return render(request, "dashboard/dashboard.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Farmers
# ─────────────────────────────────────────────────────────────────────────────

@login_required(login_url="login")
def farmers_view(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return redirect("login")

    search = request.GET.get("q", "").strip()
    farmers = _serialize_rows(coredb.list_farmers(coop_id, search=search or None))
    total   = coredb.count_farmers(coop_id)

    context = {
        "page_title": "Farmers",
        "active_nav": "farmers",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
        "farmers": farmers,
        "total_farmers": total,
        "search_query": search,
        "farmers_json": farmers,
    }
    return render(request, "dashboard/farmers.html", context)


@login_required(login_url="login")
@require_http_methods(["POST"])
def farmer_add(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)

    full_name = request.POST.get("full_name", "").strip()
    phone     = request.POST.get("phone", "").strip()
    address   = request.POST.get("address", "").strip()

    if not full_name or not phone or not address:
        return JsonResponse({"ok": False, "error": "All fields are required."})

    try:
        farmer_id, code = coredb.create_farmer(coop_id, full_name, phone, address, admin["id"])
        return JsonResponse({"ok": True, "farmer_id": farmer_id, "farmer_code": code})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


@login_required(login_url="login")
@require_http_methods(["POST"])
def farmer_edit(request, farmer_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)

    full_name = request.POST.get("full_name", "").strip()
    phone     = request.POST.get("phone", "").strip()
    address   = request.POST.get("address", "").strip()

    if not full_name or not phone or not address:
        return JsonResponse({"ok": False, "error": "All fields are required."})

    try:
        rows = coredb.update_farmer(coop_id, farmer_id, full_name, phone, address)
        if rows == 0:
            return JsonResponse({"ok": False, "error": "Farmer not found."})
        return JsonResponse({"ok": True})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


@login_required(login_url="login")
@require_http_methods(["POST"])
def farmer_delete(request, farmer_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)
    try:
        rows = coredb.delete_farmer(coop_id, farmer_id)
        if rows == 0:
            return JsonResponse({"ok": False, "error": "Farmer not found."})
        return JsonResponse({"ok": True})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


@login_required(login_url="login")
def farmer_detail(request, farmer_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)
    farmer = coredb.get_farmer(coop_id, farmer_id)
    if not farmer:
        return JsonResponse({"ok": False, "error": "Farmer not found."})
    return JsonResponse({"ok": True, "farmer": farmer}, json_dumps_params={"default": _json_default})


# ─────────────────────────────────────────────────────────────────────────────
# Milk Collection
# ─────────────────────────────────────────────────────────────────────────────

@login_required(login_url="login")
def milk_collection_view(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return redirect("login")

    today_str    = datetime.date.today().isoformat()
    date_filter  = request.GET.get("date", "").strip() or None
    session_flt  = request.GET.get("session", "").strip() or None
    search       = request.GET.get("q", "").strip() or None

    summary     = coredb.today_summary(coop_id, today_str)
    collections = _serialize_rows(coredb.list_collections(coop_id, date_filter=date_filter,
                                          session_filter=session_flt, search=search))
    farmers     = _serialize_rows(coredb.list_farmers(coop_id))

    context = {
        "page_title": "Daily Milk Collection",
        "active_nav": "milk_collection",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
        "today_date": today_str,
        "today_total_litres": float(summary["total"]),
        "today_morning_litres": float(summary["morning"]),
        "today_evening_litres": float(summary["evening"]),
        "collections": collections,
        "total_collections": len(collections),
        "farmers_json": farmers,
        "collections_json": collections,
        "filter_date": date_filter or "",
        "filter_session": session_flt or "",
        "search_query": search or "",
    }
    return render(request, "dashboard/milk_collection.html", context)


@login_required(login_url="login")
@require_http_methods(["POST"])
def collection_add(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)

    try:
        farmer_id       = int(request.POST["farmer_id"])
        collection_date = request.POST["collection_date"]
        session         = request.POST["session"]
        quantity        = Decimal(request.POST["quantity"])

        if session not in ("Morning", "Evening"):
            return JsonResponse({"ok": False, "error": "Invalid session."})
        if quantity <= 0:
            return JsonResponse({"ok": False, "error": "Quantity must be positive."})

        # Fetch latest quality test for this farmer (may be None)
        latest_test = coredb.get_latest_test_for_farmer(coop_id, farmer_id)
        # Fetch active rate (may be None)
        active_rate = coredb.get_active_rate(coop_id)

        q_test_id, entry_method = None, "MANUAL"
        applied_fat = applied_snf = applied_clr = None
        rate_id = fat_ur = snf_ur = rate_pl = total_amt = None

        if latest_test:
            q_test_id    = latest_test["id"]
            entry_method = latest_test["entry_method"]
            applied_fat  = latest_test["fat"]
            applied_snf  = latest_test["snf"]
            applied_clr  = latest_test["clr"]

        if active_rate and applied_fat is not None and applied_snf is not None:
            rate_id = active_rate["id"]
            fat_ur  = Decimal(str(active_rate["fat_unit_rate"]))
            snf_ur  = Decimal(str(active_rate["snf_unit_rate"]))
            rate_pl = calculate_rate_per_litre(applied_fat, applied_snf, fat_ur, snf_ur)
            total_amt = calculate_total_amount(rate_pl, quantity)

        col_id, code = coredb.create_collection(
            cooperative_id=coop_id,
            farmer_id=farmer_id,
            collection_date=collection_date,
            session=session,
            quantity=quantity,
            quality_test_id=q_test_id,
            entry_method=entry_method,
            applied_fat=applied_fat,
            applied_snf=applied_snf,
            applied_clr=applied_clr,
            rate_id=rate_id,
            fat_unit_rate=fat_ur,
            snf_unit_rate=snf_ur,
            rate_per_litre=rate_pl,
            total_amount=total_amt,
            admin_id=admin["id"],
        )
        return JsonResponse({"ok": True, "collection_id": col_id, "collection_code": code})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


@login_required(login_url="login")
@require_http_methods(["POST"])
def collection_edit(request, collection_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)

    try:
        farmer_id       = int(request.POST["farmer_id"])
        collection_date = request.POST["collection_date"]
        session         = request.POST["session"]
        quantity        = Decimal(request.POST["quantity"])

        existing = coredb.get_collection(coop_id, collection_id)
        if not existing:
            return JsonResponse({"ok": False, "error": "Collection not found."})

        # Re-use existing quality and rate snapshots (do not recalculate on edit)
        rows = coredb.update_collection(
            cooperative_id=coop_id,
            collection_id=collection_id,
            farmer_id=farmer_id,
            collection_date=collection_date,
            session=session,
            quantity=quantity,
            quality_test_id=existing["quality_test_id"],
            entry_method=existing["entry_method"],
            applied_fat=existing["applied_fat"],
            applied_snf=existing["applied_snf"],
            applied_clr=existing["applied_clr"],
            rate_id=existing["rate_id"],
            fat_unit_rate=existing["fat_unit_rate"],
            snf_unit_rate=existing["snf_unit_rate"],
            rate_per_litre=existing["rate_per_litre"],
            total_amount=(
                calculate_total_amount(existing["rate_per_litre"], quantity)
                if existing["rate_per_litre"] else None
            ),
        )
        return JsonResponse({"ok": True if rows else False})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


@login_required(login_url="login")
@require_http_methods(["POST"])
def collection_delete(request, collection_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)
    try:
        rows = coredb.delete_collection(coop_id, collection_id)
        return JsonResponse({"ok": bool(rows)})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


@login_required(login_url="login")
def collection_detail(request, collection_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)
    col = coredb.get_collection(coop_id, collection_id)
    if not col:
        return JsonResponse({"ok": False, "error": "Not found."})
    return JsonResponse({"ok": True, "collection": col}, json_dumps_params={"default": _json_default})


# ─────────────────────────────────────────────────────────────────────────────
# Fat / SNF Quality Tests
# ─────────────────────────────────────────────────────────────────────────────

@login_required(login_url="login")
def fat_snf_view(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return redirect("login")

    farmers = _serialize_rows(coredb.list_farmers(coop_id))
    tests   = _serialize_rows(coredb.list_quality_tests(coop_id))
    rate    = coredb.get_active_rate(coop_id)
    rates   = _serialize_rows(coredb.list_rates(coop_id))

    context = {
        "page_title": "Fat & SNF Test",
        "active_nav": "fat_snf_test",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
        "farmers": farmers,
        "tests": tests,
        "total_tests": len(tests),
        "active_rate": rate,
        "rates_history": rates,
        "today_date": datetime.date.today().isoformat(),
        "now_datetime": datetime.datetime.now().strftime("%Y-%m-%dT%H:%M"),
        "farmers_json": farmers,
        "tests_json": tests,
    }
    return render(request, "dashboard/fat_snf.html", context)


@login_required(login_url="login")
@require_http_methods(["POST"])
def test_add(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)

    try:
        farmer_id    = int(request.POST["farmer_id"])
        tested_at    = request.POST["tested_at"]          # e.g. "2026-11-28T14:30"
        entry_method = request.POST["entry_method"]       # DIRECT_SNF or LACTO_CALC
        fat          = Decimal(request.POST["fat"])

        # Validation
        if not (Decimal("2") <= fat <= Decimal("12")):
            return JsonResponse({"ok": False, "error": "Fat must be between 2% and 12%."})

        if entry_method == "DIRECT_SNF":
            snf = Decimal(request.POST["snf"])
            clr = None
            if not (Decimal("6") <= snf <= Decimal("11")):
                return JsonResponse({"ok": False, "error": "SNF must be between 6% and 11%."})
        elif entry_method == "LACTO_CALC":
            clr = Decimal(request.POST["clr"])
            if not (Decimal("20") <= clr <= Decimal("35")):
                return JsonResponse({"ok": False, "error": "CLR must be between 20 and 35."})
            snf = calculate_snf(fat, clr)
        else:
            return JsonResponse({"ok": False, "error": "Invalid entry method."})

        test_id = coredb.create_quality_test(
            cooperative_id=coop_id,
            farmer_id=farmer_id,
            tested_at=tested_at,
            entry_method=entry_method,
            fat=fat,
            snf=snf,
            clr=clr,
            admin_id=admin["id"],
        )
        return JsonResponse({"ok": True, "test_id": test_id, "snf": float(snf)})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


@login_required(login_url="login")
@require_http_methods(["POST"])
def test_delete(request, test_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)
    try:
        rows = coredb.delete_quality_test(coop_id, test_id)
        return JsonResponse({"ok": bool(rows)})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


@login_required(login_url="login")
def test_detail(request, test_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)
    test = coredb.get_quality_test(coop_id, test_id)
    if not test:
        return JsonResponse({"ok": False, "error": "Not found."})
    return JsonResponse({"ok": True, "test": test}, json_dumps_params={"default": _json_default})


# SNF preview (live calculation without saving)
def snf_preview(request):
    try:
        fat = Decimal(request.GET["fat"])
        clr = Decimal(request.GET["clr"])
        snf = calculate_snf(fat, clr)
        return JsonResponse({"ok": True, "snf": float(snf)})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


# ─────────────────────────────────────────────────────────────────────────────
# Rate Settings
# ─────────────────────────────────────────────────────────────────────────────

@login_required(login_url="login")
@require_http_methods(["POST"])
def rate_set(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)

    try:
        fat_rate  = Decimal(request.POST["fat_unit_rate"])
        snf_rate  = Decimal(request.POST["snf_unit_rate"])
        eff_from  = request.POST["effective_from"]

        if fat_rate <= 0 or snf_rate <= 0:
            return JsonResponse({"ok": False, "error": "Rates must be positive."})

        rate_id = coredb.set_rate(coop_id, fat_rate, snf_rate, eff_from, admin["id"])
        return JsonResponse({"ok": True, "rate_id": rate_id})
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)})


# ─────────────────────────────────────────────────────────────────────────────
# Payments / Reports placeholders (retained until implemented)
# ─────────────────────────────────────────────────────────────────────────────

@login_required(login_url="login")
def payments_view(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return redirect("login")
    return render(request, "dashboard/placeholder.html", {
        "page_title": "Payments & Dues",
        "active_nav": "payments_dues",
        "module_name": "Payments & Dues",
        "module_description": "Calculate and manage farmer payments, dues, and payment history.",
        "module_icon": "payment",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
    })


@login_required(login_url="login")
def reports_view(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return redirect("login")
    return render(request, "dashboard/placeholder.html", {
        "page_title": "Reports",
        "active_nav": "reports",
        "module_name": "Reports",
        "module_description": "Generate daily, monthly, and custom reports on milk collection, quality, and payments.",
        "module_icon": "report",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
    })
