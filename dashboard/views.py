"""
DairyTrack – Dashboard views (full backend).

All business data is fetched / mutated via parameterised raw SQL in core.db.
Django ORM is never used for business tables.
"""

import csv
import datetime
import io
import json
import re
import threading
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from core import db as coredb
from core import reports as corereports
from core.pdf_export import generate_report_pdf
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


def _local_today():
    """Return today's local date in the project's configured TIME_ZONE (Asia/Kathmandu)."""
    return timezone.localdate()


def _validate_not_future_date(date_str, field_label="Date"):
    """
    Parse an ISO YYYY-MM-DD date string and verify it is not in the future.
    Historical backdated entries and today's date are always permitted.
    """
    raw = (date_str or "").strip()
    if not raw:
        raise ValueError(f"{field_label} is required.")
    try:
        parsed = datetime.date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid {field_label.lower()} format (expected YYYY-MM-DD).") from exc
    today = _local_today()
    if parsed > today:
        raise ValueError(
            f"{field_label} cannot be in the future. Today is {today.isoformat()}."
        )
    return parsed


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

    today_dt = _local_today()
    today = today_dt.isoformat()
    summary = coredb.today_summary(coop_id, today)
    farmers_count = coredb.count_farmers(coop_id)
    recent_collections = coredb.list_collections(coop_id, date_filter=today)[:10]

    # Last 7 days chart data
    labels, morning_data, evening_data = [], [], []
    for i in range(6, -1, -1):
        d = (today_dt - datetime.timedelta(days=i)).isoformat()
        s = coredb.today_summary(coop_id, d)
        labels.append(datetime.date.fromisoformat(d).strftime("%b %d"))
        morning_data.append(float(s["morning"]))
        evening_data.append(float(s["evening"]))

    chart_data = {"labels": labels, "morning": morning_data, "evening": evening_data}

    month_start = today_dt.replace(day=1).isoformat()
    total_payments_npr = coredb.get_total_payments(coop_id, month_start, today)
    outstanding_dues_npr = coredb.get_total_outstanding(coop_id)
    raw_recent_payments = coredb.get_recent_payments(coop_id, limit=5)
    recent_payments = [
        {
            "farmer_name": p["farmer_name"],
            "amount_npr": float(p["total_amount"]),
            "date": p["payment_date"].isoformat() if hasattr(p["payment_date"], "isoformat") else p["payment_date"],
            "status": "Paid",
        }
        for p in raw_recent_payments
    ]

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
            "total_payments_npr": float(total_payments_npr),
            "outstanding_dues_npr": float(outstanding_dues_npr),
        },
        "recent_collection": _serialize_rows(recent_collections),
        "recent_payments": recent_payments,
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
    if not re.fullmatch(r"\d{10}", phone):
        return JsonResponse({"ok": False, "error": "Phone number must be exactly 10 digits.", "field": "phone"})

    try:
        farmer_id, code = coredb.create_farmer(coop_id, full_name, phone, address, admin["id"])
        return JsonResponse({"ok": True, "farmer_id": farmer_id, "farmer_code": code})
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc), "field": "phone"})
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
    if not re.fullmatch(r"\d{10}", phone):
        return JsonResponse({"ok": False, "error": "Phone number must be exactly 10 digits.", "field": "phone"})

    try:
        rows = coredb.update_farmer(coop_id, farmer_id, full_name, phone, address)
        if rows == 0:
            return JsonResponse({"ok": False, "error": "Farmer not found."})
        return JsonResponse({"ok": True})
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc), "field": "phone"})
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

    today_str    = _local_today().isoformat()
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

        farmer = coredb.get_farmer(coop_id, farmer_id)
        if not farmer:
            return JsonResponse({"ok": False, "error": "Invalid farmer selected."}, status=400)

        try:
            col_dt = _validate_not_future_date(collection_date, "Collection date")
        except ValueError as exc:
            return JsonResponse({"ok": False, "error": str(exc), "field": "collection_date"}, status=400)

        if session not in ("Morning", "Evening"):
            return JsonResponse({"ok": False, "error": "Invalid session."}, status=400)
        if quantity <= 0:
            return JsonResponse({"ok": False, "error": "Quantity must be positive."}, status=400)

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
            collection_date=col_dt.isoformat(),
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
        return JsonResponse({
            "ok": True,
            "collection_id": col_id,
            "collection_code": code,
            "rate_per_litre": float(rate_pl) if rate_pl is not None else None,
            "total_amount": float(total_amt) if total_amt is not None else None,
        })
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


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
            return JsonResponse({"ok": False, "error": "Collection not found."}, status=404)

        farmer = coredb.get_farmer(coop_id, farmer_id)
        if not farmer:
            return JsonResponse({"ok": False, "error": "Invalid farmer selected."}, status=400)

        try:
            col_dt = _validate_not_future_date(collection_date, "Collection date")
        except ValueError as exc:
            return JsonResponse({"ok": False, "error": str(exc), "field": "collection_date"}, status=400)

        if session not in ("Morning", "Evening"):
            return JsonResponse({"ok": False, "error": "Invalid session."}, status=400)
        if quantity <= 0:
            return JsonResponse({"ok": False, "error": "Quantity must be positive."}, status=400)

        new_total = (
            calculate_total_amount(existing["rate_per_litre"], quantity)
            if existing["rate_per_litre"] else None
        )
        paid_amount = coredb.get_collection_paid_amount(collection_id, cooperative_id=coop_id)
        if paid_amount and Decimal(str(paid_amount)) > Decimal("0.00"):
            if int(existing["farmer_id"]) != farmer_id:
                return JsonResponse({
                    "ok": False,
                    "error": "Cannot change the farmer for a collection that already has allocated payments.",
                }, status=400)
            if new_total is not None and new_total < Decimal(str(paid_amount)):
                return JsonResponse({
                    "ok": False,
                    "error": f"Updated amount (NPR {new_total}) cannot be less than already paid amount (NPR {paid_amount}).",
                }, status=400)

        # Re-use existing quality and rate snapshots (do not recalculate on edit)
        rows = coredb.update_collection(
            cooperative_id=coop_id,
            collection_id=collection_id,
            farmer_id=farmer_id,
            collection_date=col_dt.isoformat(),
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
            total_amount=new_total,
        )
        return JsonResponse({
            "ok": True if rows else False,
            "rate_per_litre": float(existing["rate_per_litre"]) if existing["rate_per_litre"] is not None else None,
            "total_amount": float(new_total) if new_total is not None else None,
        })
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@login_required(login_url="login")
@require_http_methods(["POST"])
def collection_delete(request, collection_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Not authenticated"}, status=401)
    try:
        paid_amount = coredb.get_collection_paid_amount(collection_id, cooperative_id=coop_id)
        if paid_amount and Decimal(str(paid_amount)) > Decimal("0.00"):
            return JsonResponse({
                "ok": False,
                "error": "Cannot delete this collection because payments have already been allocated to it.",
            })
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
        "today_date": _local_today().isoformat(),
        "now_datetime": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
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
        farmer       = coredb.get_farmer(coop_id, farmer_id)
        if not farmer:
            return JsonResponse({"ok": False, "error": "Invalid farmer selected."}, status=400)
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

        with transaction.atomic():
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
            active_rate = coredb.get_active_rate(coop_id)
            updated_collections = coredb.backfill_unpriced_collections_for_farmer(
                cooperative_id=coop_id,
                farmer_id=farmer_id,
                quality_test_id=test_id,
                entry_method=entry_method,
                fat=fat,
                snf=snf,
                clr=clr,
                active_rate=active_rate,
            )
        return JsonResponse({
            "ok": True,
            "test_id": test_id,
            "snf": float(snf),
            "updated_collections": updated_collections,
        })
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
# Payments & Dues
# ─────────────────────────────────────────────────────────────────────────────

VALID_PAYMENT_METHODS = ("Cash", "Bank Transfer", "Cheque", "Mobile Payment")
_IDEMPOTENCY_LOCK = threading.Lock()
_INFLIGHT_PAYMENT_KEYS = set()


def _parse_iso_date(val):
    if not val:
        return None
    return datetime.date.fromisoformat(val)


@login_required(login_url="login")
def payments_view(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return redirect("login")

    today = _local_today()
    # Default period: Monthly (1st of current month to today)
    default_start = today.replace(day=1).isoformat()
    default_end = today.isoformat()

    summary_rows = _serialize_rows(coredb.get_payment_summary(coop_id, default_start, default_end))
    history_rows = _serialize_rows(coredb.get_payment_history(coop_id))
    farmers = _serialize_rows(coredb.list_farmers(coop_id))

    total_payable = sum((r["total_payable"] for r in summary_rows), 0.0)
    total_paid = sum((r["total_paid"] for r in summary_rows), 0.0)
    total_outstanding = sum((r["outstanding"] for r in summary_rows), 0.0)

    context = {
        "page_title": "Payments & Dues",
        "active_nav": "payments_dues",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
        "today_date": default_end,
        "default_start": default_start,
        "default_end": default_end,
        "total_payable": total_payable,
        "total_paid": total_paid,
        "total_outstanding": total_outstanding,
        "summary_json": summary_rows,
        "history_json": history_rows,
        "farmers": farmers,
    }
    return render(request, "dashboard/payments.html", context)


@login_required(login_url="login")
@require_http_methods(["GET"])
def payment_summary_api(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)

    start_str = request.GET.get("start", "").strip()
    end_str = request.GET.get("end", "").strip()
    try:
        start_dt = _parse_iso_date(start_str)
        end_dt = _parse_iso_date(end_str)
        if not start_dt or not end_dt or start_dt > end_dt:
            return JsonResponse({"ok": False, "error": "Invalid payment period dates."}, status=400)
    except ValueError:
        return JsonResponse({"ok": False, "error": "Invalid date format (expected YYYY-MM-DD)."}, status=400)

    rows = _serialize_rows(coredb.get_payment_summary(coop_id, start_dt.isoformat(), end_dt.isoformat()))
    total_payable = round(sum((r["total_payable"] for r in rows), 0.0), 2)
    total_paid = round(sum((r["total_paid"] for r in rows), 0.0), 2)
    total_outstanding = round(sum((r["outstanding"] for r in rows), 0.0), 2)

    return JsonResponse({
        "ok": True,
        "summary": rows,
        "totals": {
            "total_payable": total_payable,
            "total_paid": total_paid,
            "total_outstanding": total_outstanding,
        },
    })


@login_required(login_url="login")
@require_http_methods(["GET"])
def farmer_payable_api(request, farmer_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)

    farmer = coredb.get_farmer(coop_id, farmer_id)
    if not farmer:
        return JsonResponse({"ok": False, "error": "Farmer not found."}, status=404)

    start_str = request.GET.get("start", "").strip()
    end_str = request.GET.get("end", "").strip()
    try:
        start_dt = _parse_iso_date(start_str)
        end_dt = _parse_iso_date(end_str)
        if not start_dt or not end_dt or start_dt > end_dt:
            return JsonResponse({"ok": False, "error": "Invalid payment period dates."}, status=400)
    except ValueError:
        return JsonResponse({"ok": False, "error": "Invalid date format."}, status=400)

    unpaid = _serialize_rows(
        coredb.get_farmer_unpaid_collections(coop_id, farmer_id, start_dt.isoformat(), end_dt.isoformat())
    )
    total_outstanding = round(sum((c["outstanding"] for c in unpaid), 0.0), 2)

    return JsonResponse({
        "ok": True,
        "farmer": _serialize_rows([farmer])[0],
        "collections": unpaid,
        "total_outstanding": total_outstanding,
    })


@login_required(login_url="login")
@require_http_methods(["POST"])
def payment_add(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)

    try:
        farmer_id = int(request.POST.get("farmer_id", 0))
        payment_date_str = request.POST.get("payment_date", "").strip()
        period_start_str = request.POST.get("period_start", "").strip()
        period_end_str = request.POST.get("period_end", "").strip()
        amount_str = request.POST.get("total_amount", "").strip()
        method = request.POST.get("payment_method", "Cash").strip()
        reference = request.POST.get("reference_number", "").strip()
        notes = request.POST.get("notes", "").strip()

        farmer = coredb.get_farmer(coop_id, farmer_id)
        if not farmer:
            return JsonResponse({"ok": False, "error": "Invalid farmer selected."}, status=400)

        try:
            payment_dt = _validate_not_future_date(payment_date_str, "Payment date")
        except ValueError as exc:
            return JsonResponse({"ok": False, "error": str(exc), "field": "payment_date"}, status=400)

        start_dt = _parse_iso_date(period_start_str)
        end_dt = _parse_iso_date(period_end_str)
        if not start_dt or not end_dt or start_dt > end_dt:
            return JsonResponse({"ok": False, "error": "Invalid payment period dates."}, status=400)

        if method not in VALID_PAYMENT_METHODS:
            return JsonResponse({"ok": False, "error": "Invalid payment method."}, status=400)

        amount = Decimal(amount_str).quantize(Decimal("0.01"))
        if amount <= Decimal("0.00"):
            return JsonResponse({"ok": False, "error": "Payment amount must be greater than zero."}, status=400)

        idempotency_key = request.POST.get("idempotency_key", "").strip()[:64]
        cache_key = f"pay_idem:{coop_id}:{idempotency_key}" if idempotency_key else None
        session_map = request.session.get("payment_idempotency", {})

        if idempotency_key:
            existing_pid = session_map.get(idempotency_key) or cache.get(cache_key)
            if existing_pid:
                existing_pay = coredb.get_payment(coop_id, existing_pid)
                if existing_pay:
                    existing_allocs = coredb.get_payment_allocations(coop_id, existing_pid)
                    return JsonResponse({
                        "ok": True,
                        "deduplicated": True,
                        "payment": _serialize_rows([existing_pay])[0],
                        "allocations_count": len(existing_allocs),
                    })
            with _IDEMPOTENCY_LOCK:
                if cache_key in _INFLIGHT_PAYMENT_KEYS:
                    return JsonResponse({
                        "ok": False,
                        "error": "This payment request is already being processed. Please wait.",
                    }, status=409)
                _INFLIGHT_PAYMENT_KEYS.add(cache_key)

        try:
            payment_id, allocations = coredb.record_farmer_payment(
                cooperative_id=coop_id,
                farmer_id=farmer_id,
                payment_date=payment_dt.isoformat(),
                period_start=start_dt.isoformat(),
                period_end=end_dt.isoformat(),
                total_amount=amount,
                payment_method=method,
                reference_number=reference,
                notes=notes,
                admin_id=admin["id"],
            )
        finally:
            if idempotency_key:
                with _IDEMPOTENCY_LOCK:
                    _INFLIGHT_PAYMENT_KEYS.discard(cache_key)

        if idempotency_key:
            cache.set(cache_key, payment_id, timeout=600)
            session_map[idempotency_key] = payment_id
            # Bound session storage to the most recent 20 payment keys
            if len(session_map) > 20:
                oldest_key = next(iter(session_map))
                session_map.pop(oldest_key, None)
            request.session["payment_idempotency"] = session_map

        payment_row = _serialize_rows([coredb.get_payment(coop_id, payment_id)])[0]
        return JsonResponse({
            "ok": True,
            "payment": payment_row,
            "allocations_count": len(allocations),
        })
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)
    except RuntimeError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=409)
    except Exception as exc:
        return JsonResponse({"ok": False, "error": f"Could not record payment: {exc}"}, status=500)


@login_required(login_url="login")
@require_http_methods(["GET"])
def payment_detail(request, payment_id):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)

    payment = coredb.get_payment(coop_id, payment_id)
    if not payment:
        return JsonResponse({"ok": False, "error": "Payment record not found."}, status=404)

    allocations = coredb.get_payment_allocations(coop_id, payment_id)
    return JsonResponse({
        "ok": True,
        "payment": _serialize_rows([payment])[0],
        "allocations": _serialize_rows(allocations),
    })


@login_required(login_url="login")
@require_http_methods(["GET"])
def payment_history_api(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)

    farmer_id_raw = request.GET.get("farmer_id", "").strip()
    start_str = request.GET.get("start", "").strip() or None
    end_str = request.GET.get("end", "").strip() or None

    farmer_id = None
    if farmer_id_raw:
        try:
            farmer_id = int(farmer_id_raw)
        except ValueError:
            return JsonResponse({"ok": False, "error": "Invalid farmer ID."}, status=400)

    rows = _serialize_rows(
        coredb.get_payment_history(coop_id, farmer_id=farmer_id, start_date=start_str, end_date=end_str)
    )
    return JsonResponse({"ok": True, "history": rows})


def _parse_report_params(request):
    """Parse and validate report query params (report, start, end) for the 4 approved categories."""
    today = _local_today()
    report_type = request.GET.get("report", "weekly_collection").strip() or "weekly_collection"
    if report_type not in corereports.VALID_REPORT_TYPES:
        raise ValueError("Invalid report category selected.")

    if report_type == "weekly_collection":
        # Current week (Monday to Sunday, or 7-day range)
        week_start = today - datetime.timedelta(days=today.weekday())
        default_start = week_start.isoformat()
        default_end = (week_start + datetime.timedelta(days=6)).isoformat()
    else:
        default_start = today.replace(day=1).isoformat()
        default_end = today.isoformat()

    start_str = request.GET.get("start", "").strip() or default_start
    end_str = request.GET.get("end", "").strip() or default_end

    start_dt = _parse_iso_date(start_str)
    end_dt = _parse_iso_date(end_str)
    if not start_dt or not end_dt:
        raise ValueError("Invalid date format (expected YYYY-MM-DD).")
    if start_dt > end_dt:
        raise ValueError("Start date cannot be after end date.")

    return report_type, start_dt.isoformat(), end_dt.isoformat()


@login_required(login_url="login")
def reports_view(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return redirect("login")

    today = _local_today()
    iso_year, iso_week, _ = today.isocalendar()
    week_start = today - datetime.timedelta(days=today.weekday())
    week_end = week_start + datetime.timedelta(days=6)
    categories = [{"code": code, "label": label} for code, label in corereports.REPORT_CATEGORIES]

    try:
        report_type, start_str, end_str = _parse_report_params(request)
    except ValueError:
        report_type = "weekly_collection"
        start_str = week_start.isoformat()
        end_str = week_end.isoformat()

    initial_report = corereports.build_report(coop_id, report_type, start_str, end_str)

    return render(request, "dashboard/reports.html", {
        "page_title": "Reports & Analytics",
        "active_nav": "reports",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
        "today_date": today.isoformat(),
        "default_iso_week": f"{iso_year}-W{iso_week:02d}",
        "current_year": today.year,
        "current_month": today.month,
        "year_options": list(range(today.year - 5, today.year + 1)),
        "week_start": week_start.isoformat(),
        "week_end": week_end.isoformat(),
        "month_start": today.replace(day=1).isoformat(),
        "categories": categories,
        "initial_report_json": initial_report,
    })


@login_required(login_url="login")
@require_http_methods(["GET"])
def reports_data_api(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)

    try:
        report_type, start_str, end_str = _parse_report_params(request)
        report = corereports.build_report(coop_id, report_type, start_str, end_str)
        return JsonResponse({"ok": True, "report": report})
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@login_required(login_url="login")
@require_http_methods(["GET"])
def reports_export_csv(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)

    try:
        report_type, start_str, end_str = _parse_report_params(request)
        report = corereports.build_report(coop_id, report_type, start_str, end_str)
    except ValueError as exc:
        return HttpResponse(str(exc), status=400, content_type="text/plain")

    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM for Excel compatibility
    writer = csv.writer(buf)

    writer.writerow(["DairyTrack Cooperative Report"])
    writer.writerow(["Cooperative", admin["cooperative_name"]])
    writer.writerow(["Report", report["report_title"]])
    writer.writerow(["Period", f"{report['period_start']} to {report['period_end']}"])
    writer.writerow(["Generated At", timezone.localtime().strftime("%Y-%m-%d %H:%M NPT")])
    writer.writerow([])

    if report.get("summary_cards"):
        writer.writerow(["SUMMARY"])
        for c in report["summary_cards"]:
            val = f"{c.get('currency', '')} {c['value']} {c.get('unit', '')}".strip()
            writer.writerow([c["label"], val])
        writer.writerow([])

    for sec in report.get("sections") or []:
        writer.writerow([sec["title"].upper()])
        writer.writerow(sec["columns"])
        for row in sec["rows"]:
            writer.writerow(row)
        if sec.get("totals_row"):
            writer.writerow(sec["totals_row"])
        writer.writerow([])

    filename = f"dairytrack_{report_type}_{start_str}_to_{end_str}.csv"
    resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


@login_required(login_url="login")
@require_http_methods(["GET"])
def reports_export_pdf(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)

    try:
        report_type, start_str, end_str = _parse_report_params(request)
        report = corereports.build_report(coop_id, report_type, start_str, end_str)
    except ValueError as exc:
        return HttpResponse(str(exc), status=400, content_type="text/plain")

    pdf_bytes = generate_report_pdf(admin["cooperative_name"], report)
    filename = f"dairytrack_{report_type}_{start_str}_to_{end_str}.pdf"
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


@login_required(login_url="login")
def profile_view(request):
    admin, coop_id = _require_admin(request)
    if not admin:
        return redirect("login")

    profile = coredb.get_administrator_profile(request.user.id)
    if not profile:
        return redirect("login")

    transfer_open = bool(request.session.pop("transfer_open", False))
    return render(request, "dashboard/profile.html", {
        "page_title": "My Profile",
        "active_nav": "profile",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
        "profile": profile,
        "previous_admins": coredb.get_previous_administrators(coop_id),
        "auth_user": request.user,
        "transfer_open": transfer_open,
    })
