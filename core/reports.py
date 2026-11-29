"""
DairyTrack – Parameterized Raw SQL Reports & Analytics Engine.

Approved Report Categories (4 only):
  1. weekly_collection  – Weekly Collection Report
  2. monthly_collection – Monthly Collection Report
  3. custom_collection  – Custom Date Range Collection Report
  4. payment_summary    – Payment Summary Report

Rules enforced:
  - Parameterized raw SQL (%s placeholders) via django.db.connection only.
  - Strict cooperative_id filtering on every single query.
  - Python Decimal with ROUND_HALF_UP (2 decimal places) for all financial math.
  - Historical accuracy: always reads snapshot values from milk_collections and
    actual settlements from farmer_payments / payment_allocations.
"""

import datetime
from decimal import Decimal, ROUND_HALF_UP

from django.db import connection

from core import db as coredb

_TWO = Decimal("0.01")
_ZERO = Decimal("0.00")

REPORT_CATEGORIES = [
    ("weekly_collection", "Weekly Collection Report"),
    ("monthly_collection", "Monthly Collection Report"),
    ("custom_collection", "Custom Date Range Report"),
    ("payment_summary", "Payment Summary Report"),
]

VALID_REPORT_TYPES = {code for code, _ in REPORT_CATEGORIES}


def _d(val) -> Decimal:
    if val is None or val == "":
        return _ZERO
    return Decimal(str(val))


def _q2(val) -> Decimal:
    return _d(val).quantize(_TWO, rounding=ROUND_HALF_UP)


def _fmt2(val) -> str:
    return f"{_q2(val):.2f}"


def _iso(val) -> str:
    if val is None:
        return "—"
    if isinstance(val, datetime.datetime):
        return val.strftime("%Y-%m-%d %H:%M")
    if isinstance(val, datetime.date):
        return val.isoformat()
    return str(val)


def _fetchall_dict(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


# ─────────────────────────────────────────────────────────────────────────────
# Shared Raw SQL Queries (Cooperative-Isolated)
# ─────────────────────────────────────────────────────────────────────────────

def _query_daily_breakdown(cooperative_id, start_date, end_date):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                mc.collection_date,
                COUNT(mc.id) AS collection_count,
                SUM(CASE WHEN mc.session = 'Morning' THEN 1 ELSE 0 END) AS morning_count,
                SUM(CASE WHEN mc.session = 'Evening' THEN 1 ELSE 0 END) AS evening_count,
                COALESCE(SUM(CASE WHEN mc.session = 'Morning' THEN mc.quantity ELSE 0 END), 0) AS morning_litres,
                COALESCE(SUM(CASE WHEN mc.session = 'Evening' THEN mc.quantity ELSE 0 END), 0) AS evening_litres,
                COALESCE(SUM(mc.quantity), 0) AS total_litres,
                COALESCE(SUM(CASE WHEN mc.session = 'Morning' THEN COALESCE(mc.total_amount, 0) ELSE 0 END), 0) AS morning_payable,
                COALESCE(SUM(CASE WHEN mc.session = 'Evening' THEN COALESCE(mc.total_amount, 0) ELSE 0 END), 0) AS evening_payable,
                COALESCE(SUM(COALESCE(mc.total_amount, 0)), 0) AS total_payable
            FROM milk_collections mc
            WHERE mc.cooperative_id = %s
              AND mc.collection_date BETWEEN %s AND %s
            GROUP BY mc.collection_date
            ORDER BY mc.collection_date ASC
            """,
            [cooperative_id, start_date, end_date],
        )
        return _fetchall_dict(cur)


def _query_farmer_collection_totals(cooperative_id, start_date, end_date):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                f.id AS farmer_id,
                f.farmer_code,
                f.full_name AS farmer_name,
                COUNT(mc.id) AS collection_count,
                COALESCE(SUM(CASE WHEN mc.session = 'Morning' THEN mc.quantity ELSE 0 END), 0) AS morning_litres,
                COALESCE(SUM(CASE WHEN mc.session = 'Evening' THEN mc.quantity ELSE 0 END), 0) AS evening_litres,
                COALESCE(SUM(mc.quantity), 0) AS total_litres,
                ROUND(AVG(mc.applied_fat), 2) AS avg_fat,
                ROUND(AVG(mc.applied_snf), 2) AS avg_snf,
                COALESCE(SUM(COALESCE(mc.total_amount, 0)), 0) AS total_payable
            FROM farmers f
            JOIN milk_collections mc
              ON mc.farmer_id = f.id
             AND mc.cooperative_id = %s
             AND mc.collection_date BETWEEN %s AND %s
            WHERE f.cooperative_id = %s
            GROUP BY f.id, f.farmer_code, f.full_name
            ORDER BY total_litres DESC, f.full_name ASC
            """,
            [cooperative_id, start_date, end_date, cooperative_id],
        )
        return _fetchall_dict(cur)


# ─────────────────────────────────────────────────────────────────────────────
# Table / Chart Formatters
# ─────────────────────────────────────────────────────────────────────────────

def _daily_breakdown_section(daily_rows, title="Date-wise Collection Breakdown", subtitle="Morning and evening collection quantities and payable amounts by date"):
    rows = []
    t_cnt = t_m_cnt = t_e_cnt = 0
    t_m_l = t_e_l = t_l = _ZERO
    t_m_p = t_e_p = t_p = _ZERO
    for d in daily_rows:
        cnt = int(d["collection_count"] or 0)
        mcnt = int(d["morning_count"] or 0)
        ecnt = int(d["evening_count"] or 0)
        ml = _q2(d["morning_litres"])
        el = _q2(d["evening_litres"])
        tl = _q2(d["total_litres"])
        mp = _q2(d["morning_payable"])
        ep = _q2(d["evening_payable"])
        tp = _q2(d["total_payable"])
        t_cnt += cnt
        t_m_cnt += mcnt
        t_e_cnt += ecnt
        t_m_l += ml
        t_e_l += el
        t_l += tl
        t_m_p += mp
        t_e_p += ep
        t_p += tp
        rows.append([
            _iso(d["collection_date"]),
            str(cnt),
            f"{ml:.2f} ({mcnt})",
            f"{el:.2f} ({ecnt})",
            f"{tl:.2f}",
            f"{mp:.2f}",
            f"{ep:.2f}",
            f"{tp:.2f}",
        ])
    totals = {
        "count": t_cnt,
        "morning_litres": _q2(t_m_l),
        "evening_litres": _q2(t_e_l),
        "total_litres": _q2(t_l),
        "total_payable": _q2(t_p),
    }
    section = {
        "id": "daily_summary",
        "title": title,
        "subtitle": subtitle,
        "columns": [
            "Date",
            "Entries",
            "Morning L (Count)",
            "Evening L (Count)",
            "Total Litres (L)",
            "Morning (NPR)",
            "Evening (NPR)",
            "Total Payable (NPR)",
        ],
        "rows": rows,
        "totals_row": [
            f"Total ({len(rows)} days)",
            str(t_cnt),
            f"{_q2(t_m_l):.2f} ({t_m_cnt})",
            f"{_q2(t_e_l):.2f} ({t_e_cnt})",
            f"{_q2(t_l):.2f}",
            f"{_q2(t_m_p):.2f}",
            f"{_q2(t_e_p):.2f}",
            f"{_q2(t_p):.2f}",
        ] if rows else None,
        "empty_message": "No milk collection records found in this period.",
    }
    return section, totals


def _farmer_totals_section(farmer_rows, title="Collection Summary by Farmer"):
    rows = []
    t_cnt = 0
    t_m = t_e = t_l = t_p = _ZERO
    for f in farmer_rows:
        cnt = int(f["collection_count"] or 0)
        ml = _q2(f["morning_litres"])
        el = _q2(f["evening_litres"])
        tl = _q2(f["total_litres"])
        tp = _q2(f["total_payable"])
        t_cnt += cnt
        t_m += ml
        t_e += el
        t_l += tl
        t_p += tp
        rows.append([
            f["farmer_code"],
            f["farmer_name"],
            str(cnt),
            f"{ml:.2f}",
            f"{el:.2f}",
            f"{tl:.2f}",
            f"{_q2(f['avg_fat']):.2f}%" if f["avg_fat"] is not None else "—",
            f"{_q2(f['avg_snf']):.2f}%" if f["avg_snf"] is not None else "—",
            f"{tp:.2f}",
        ])
    return {
        "id": "farmer_totals",
        "title": title,
        "subtitle": "Farmer-wise milk volume, average snapshot Fat/SNF, and payable totals",
        "columns": [
            "Farmer ID",
            "Farmer Name",
            "Entries",
            "Morning (L)",
            "Evening (L)",
            "Total Litres (L)",
            "Avg Fat",
            "Avg SNF",
            "Total Payable (NPR)",
        ],
        "rows": rows,
        "totals_row": [
            "Total",
            f"{len(rows)} farmer(s)",
            str(t_cnt),
            f"{_q2(t_m):.2f}",
            f"{_q2(t_e):.2f}",
            f"{_q2(t_l):.2f}",
            "—",
            "—",
            f"{_q2(t_p):.2f}",
        ] if rows else None,
        "empty_message": "No farmer collections found in this period.",
    }


def _daily_trend_chart(daily_rows, title, subtitle):
    return {
        "type": "bar",
        "title": title,
        "subtitle": subtitle,
        "labels": [_iso(d["collection_date"]) for d in daily_rows],
        "datasets": [
            {
                "label": "Morning (L)",
                "data": [float(_q2(d["morning_litres"])) for d in daily_rows],
                "backgroundColor": "rgba(22, 101, 52, 0.82)",
            },
            {
                "label": "Evening (L)",
                "data": [float(_q2(d["evening_litres"])) for d in daily_rows],
                "backgroundColor": "rgba(79, 70, 229, 0.58)",
            },
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# 4 Approved Report Builders
# ─────────────────────────────────────────────────────────────────────────────

def _build_weekly_collection_report(coop_id, start_date, end_date):
    daily_rows = _query_daily_breakdown(coop_id, start_date, end_date)
    daily_sec, totals = _daily_breakdown_section(
        daily_rows,
        title="Date-wise Weekly Collection Breakdown",
        subtitle="Morning and evening collection quantities and payable amounts per day",
    )

    start_dt = datetime.date.fromisoformat(start_date)
    iso_year, iso_week, _ = start_dt.isocalendar()

    return {
        "report_title": "Weekly Collection Report",
        "summary_cards": [
            {"label": "Total Milk Collected", "value": _fmt2(totals["total_litres"]), "unit": "L", "tone": "card-teal"},
            {"label": "Total Payable Amount", "value": _fmt2(totals["total_payable"]), "currency": "NPR", "tone": "card-green"},
            {"label": "Collection Entries", "value": str(totals["count"]), "tone": "card-indigo"},
            {"label": "Morning / Evening (L)", "value": f"{_fmt2(totals['morning_litres'])} / {_fmt2(totals['evening_litres'])}", "unit": "L", "tone": "card-amber"},
        ],
        "chart": _daily_trend_chart(
            daily_rows,
            title="Weekly Collection Trend",
            subtitle=f"Week {iso_week}, {iso_year} ({start_date} to {end_date})",
        ),
        "meta_notes": [
            f"Selected Week: {iso_year}-W{iso_week:02d} ({start_date} to {end_date})",
        ],
        "sections": [daily_sec],
    }


def _build_monthly_collection_report(coop_id, start_date, end_date):
    daily_rows = _query_daily_breakdown(coop_id, start_date, end_date)
    farmer_rows = _query_farmer_collection_totals(coop_id, start_date, end_date)
    daily_sec, totals = _daily_breakdown_section(
        daily_rows,
        title="Daily Collection Breakdown",
        subtitle="Day-by-day milk quantity and payable summary for the selected month",
    )
    farmer_sec = _farmer_totals_section(farmer_rows, title="Farmer-wise Monthly Totals")

    start_dt = datetime.date.fromisoformat(start_date)
    end_dt = datetime.date.fromisoformat(end_date)
    month_label = start_dt.strftime("%B %Y")
    days_in_period = max(1, (end_dt - start_dt).days + 1)
    avg_daily = _q2(totals["total_litres"] / Decimal(days_in_period))

    return {
        "report_title": "Monthly Collection Report",
        "summary_cards": [
            {"label": "Total Milk Collected", "value": _fmt2(totals["total_litres"]), "unit": "L", "tone": "card-teal"},
            {"label": "Total Payable Amount", "value": _fmt2(totals["total_payable"]), "currency": "NPR", "tone": "card-green"},
            {"label": "Collection Entries", "value": str(totals["count"]), "tone": "card-indigo"},
            {"label": "Average Daily Collection", "value": _fmt2(avg_daily), "unit": "L/day", "tone": "card-amber"},
        ],
        "chart": _daily_trend_chart(
            daily_rows,
            title=f"Daily Collection Trend — {month_label}",
            subtitle=f"{start_date} to {end_date} (Litres)",
        ),
        "meta_notes": [
            f"Selected Month: {month_label} ({start_date} to {end_date})",
        ],
        "sections": [daily_sec, farmer_sec],
    }


def _build_custom_collection_report(coop_id, start_date, end_date):
    daily_rows = _query_daily_breakdown(coop_id, start_date, end_date)
    farmer_rows = _query_farmer_collection_totals(coop_id, start_date, end_date)
    daily_sec, totals = _daily_breakdown_section(
        daily_rows,
        title="Date-wise Collection Details",
        subtitle="Daily Morning/Evening quantities and payable amounts across the custom range",
    )
    farmer_sec = _farmer_totals_section(farmer_rows, title="Collection Summary (By Farmer)")

    start_dt = datetime.date.fromisoformat(start_date)
    end_dt = datetime.date.fromisoformat(end_date)
    days_count = max(1, (end_dt - start_dt).days + 1)
    avg_rate = _q2(totals["total_payable"] / totals["total_litres"]) if totals["total_litres"] > _ZERO else _ZERO

    return {
        "report_title": "Custom Date Range Collection Report",
        "summary_cards": [
            {"label": "Total Quantity", "value": _fmt2(totals["total_litres"]), "unit": "L", "tone": "card-teal"},
            {"label": "Total Payable", "value": _fmt2(totals["total_payable"]), "currency": "NPR", "tone": "card-green"},
            {"label": "Collection Entries", "value": str(totals["count"]), "tone": "card-indigo"},
            {"label": "Weighted Avg Rate/L", "value": _fmt2(avg_rate), "currency": "NPR", "tone": "card-amber"},
        ],
        "chart": _daily_trend_chart(
            daily_rows,
            title="Custom Period Collection Trend",
            subtitle=f"{start_date} to {end_date} ({days_count} day(s))",
        ),
        "meta_notes": [
            f"Custom Historical Range: {start_date} to {end_date} ({days_count} day(s))",
        ],
        "sections": [farmer_sec, daily_sec],
    }


def _build_payment_summary_report(coop_id, start_date, end_date):
    with connection.cursor() as cur:
        # 1. Total payable for collections within [start_date, end_date]
        cur.execute(
            """
            SELECT COALESCE(SUM(COALESCE(total_amount, 0)), 0)
            FROM milk_collections
            WHERE cooperative_id = %s
              AND collection_date BETWEEN %s AND %s
              AND total_amount IS NOT NULL
            """,
            [coop_id, start_date, end_date],
        )
        period_payable = _q2(cur.fetchone()[0])

        # 2. Cumulative outstanding balance up to end_date (INCLUDES previous unpaid collections!)
        cur.execute(
            """
            SELECT COALESCE(SUM(COALESCE(mc.total_amount, 0) - COALESCE(pa_sum.paid_amount, 0)), 0)
            FROM milk_collections mc
            LEFT JOIN (
                SELECT pa.milk_collection_id, SUM(pa.allocated_amount) AS paid_amount
                FROM payment_allocations pa
                JOIN milk_collections mc2 ON mc2.id = pa.milk_collection_id
                WHERE mc2.cooperative_id = %s
                GROUP BY pa.milk_collection_id
            ) pa_sum ON pa_sum.milk_collection_id = mc.id
            WHERE mc.cooperative_id = %s
              AND mc.collection_date <= %s
              AND mc.total_amount IS NOT NULL
            """,
            [coop_id, coop_id, end_date],
        )
        total_outstanding = _q2(cur.fetchone()[0])

        # 3. Payment methods & amounts received in [start_date, end_date]
        cur.execute(
            """
            SELECT
                fp.payment_method,
                COUNT(fp.id) AS txn_count,
                COALESCE(SUM(fp.total_amount), 0) AS total_received
            FROM farmer_payments fp
            WHERE fp.cooperative_id = %s
              AND fp.payment_date BETWEEN %s AND %s
            GROUP BY fp.payment_method
            ORDER BY total_received DESC
            """,
            [coop_id, start_date, end_date],
        )
        method_rows = _fetchall_dict(cur)

    # 4. Payment transaction history in [start_date, end_date]
    payments = coredb.get_payment_history(coop_id, start_date=start_date, end_date=end_date)

    txn_rows = []
    tot_received = _ZERO
    for p in payments:
        amt = _q2(p["total_amount"])
        tot_received += amt
        txn_rows.append([
            f"PAY-{int(p['id']):04d}",
            _iso(p["payment_date"]),
            f"{p['farmer_name']} ({p['farmer_code']})",
            f"{_iso(p['period_start'])} to {_iso(p['period_end'])}",
            p["payment_method"],
            p["reference_number"] or "—",
            f"{amt:.2f}",
            p["recorded_by_name"],
        ])

    method_table_rows = []
    tot_txns = 0
    method_labels = []
    method_vals = []
    for m in method_rows:
        tc = int(m["txn_count"] or 0)
        tr = _q2(m["total_received"])
        tot_txns += tc
        method_labels.append(m["payment_method"])
        method_vals.append(float(tr))
        method_table_rows.append([m["payment_method"], str(tc), f"{tr:.2f}"])

    return {
        "report_title": "Payment Summary Report",
        "summary_cards": [
            {"label": "Payments Received (Period)", "value": _fmt2(tot_received), "currency": "NPR", "tone": "card-emerald"},
            {"label": "Total Payable (Period)", "value": _fmt2(period_payable), "currency": "NPR", "tone": "card-teal"},
            {"label": "Total Outstanding Balance", "value": _fmt2(total_outstanding), "currency": "NPR", "tone": "card-rose"},
            {"label": "Payment Transactions", "value": str(len(payments)), "tone": "card-indigo"},
        ],
        "chart": {
            "type": "doughnut",
            "title": "Payments Received by Method",
            "subtitle": f"Payment transactions dated {start_date} to {end_date} (NPR)",
            "labels": method_labels if method_labels else ["No Payments"],
            "datasets": [
                {
                    "label": "Amount (NPR)",
                    "data": method_vals if method_vals else [0],
                    "backgroundColor": [
                        "rgba(22, 101, 52, 0.85)",
                        "rgba(13, 148, 136, 0.80)",
                        "rgba(79, 70, 229, 0.75)",
                        "rgba(217, 119, 6, 0.80)",
                    ],
                }
            ],
        },
        "meta_notes": [
            f"Outstanding balance (NPR {_fmt2(total_outstanding)}) includes all previous unpaid collections dated up to {end_date}.",
        ],
        "sections": [
            {
                "id": "payment_transaction_history",
                "title": "Payment Transaction History",
                "subtitle": f"Payments recorded between {start_date} and {end_date}",
                "columns": [
                    "Payment #",
                    "Payment Date",
                    "Farmer",
                    "Period Covered",
                    "Method",
                    "Reference",
                    "Amount (NPR)",
                    "Recorded By",
                ],
                "rows": txn_rows,
                "totals_row": [
                    f"Total ({len(txn_rows)} txns)",
                    "",
                    "",
                    "",
                    "",
                    "",
                    f"{_q2(tot_received):.2f}",
                    "",
                ] if txn_rows else None,
                "empty_message": "No payment transactions recorded in this date range.",
            },
            {
                "id": "payment_method_breakdown",
                "title": "Payment Methods & Amounts",
                "subtitle": f"Breakdown by payment method for {start_date} to {end_date}",
                "columns": ["Payment Method", "Transactions", "Total Received (NPR)"],
                "rows": method_table_rows,
                "totals_row": ["Total", str(tot_txns), f"{_q2(tot_received):.2f}"] if method_table_rows else None,
                "empty_message": "No payment transactions recorded in this date range.",
            },
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Public Entry Point
# ─────────────────────────────────────────────────────────────────────────────

_BUILDERS = {
    "weekly_collection": _build_weekly_collection_report,
    "monthly_collection": _build_monthly_collection_report,
    "custom_collection": _build_custom_collection_report,
    "payment_summary": _build_payment_summary_report,
}


def build_report(cooperative_id, report_type, start_date, end_date):
    """
    Build a complete, tenant-isolated report dictionary for any of the 4 approved categories.
    """
    if report_type not in _BUILDERS:
        raise ValueError(f"Unsupported report category: {report_type}")

    payload = _BUILDERS[report_type](cooperative_id, start_date, end_date)
    payload["report_type"] = report_type
    payload["period_start"] = start_date
    payload["period_end"] = end_date
    return payload
