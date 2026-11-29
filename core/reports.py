"""
DairyTrack – Parameterized Raw SQL Reports & Analytics Engine.

Rules enforced:
  - Parameterized raw SQL (%s placeholders) via django.db.connection only.
  - Strict cooperative_id filtering on every single query.
  - Python Decimal with ROUND_HALF_UP (2 decimal places) for all financial math.
  - Historical accuracy: always reads snapshot values from milk_collections
    (applied_fat, applied_snf, rate_per_litre, total_amount) and actual
    settlements from farmer_payments / payment_allocations.
"""

import datetime
from decimal import Decimal, ROUND_HALF_UP

from django.db import connection

from core import db as coredb

_TWO = Decimal("0.01")
_ZERO = Decimal("0.00")

REPORT_CATEGORIES = [
    ("daily_collection", "Daily Milk Collection Report"),
    ("weekly_collection", "Weekly Collection Report"),
    ("monthly_collection", "Monthly Collection Report"),
    ("custom_collection", "Custom Date Range Report"),
    ("farmer_collection", "Farmer-wise Collection Statement"),
    ("farmer_payment", "Farmer-wise Payment Statement"),
    ("payment_summary", "Payment Summary Report"),
    ("outstanding_dues", "Outstanding Dues Report"),
    ("quality_analysis", "Fat & SNF Quality Analysis"),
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


def _fetchone_dict(cursor):
    columns = [col[0] for col in cursor.description]
    row = cursor.fetchone()
    return dict(zip(columns, row)) if row else None


# ─────────────────────────────────────────────────────────────────────────────
# Shared SQL Building Blocks (Cooperative-Isolated)
# ─────────────────────────────────────────────────────────────────────────────

def get_session_comparison(cooperative_id, start_date, end_date, farmer_id=None):
    """
    Morning vs Evening comparison for [start_date, end_date], optionally scoped to farmer_id.
    Returns structured dict with morning, evening, and total metrics.
    """
    with connection.cursor() as cur:
        sql = """
            SELECT
                mc.session,
                COUNT(mc.id) AS collection_count,
                COALESCE(SUM(mc.quantity), 0) AS total_litres,
                COALESCE(SUM(COALESCE(mc.total_amount, 0)), 0) AS total_payable
            FROM milk_collections mc
            WHERE mc.cooperative_id = %s
              AND mc.collection_date BETWEEN %s AND %s
        """
        params = [cooperative_id, start_date, end_date]
        if farmer_id:
            sql += " AND mc.farmer_id = %s"
            params.append(farmer_id)
        sql += " GROUP BY mc.session"
        cur.execute(sql, params)
        rows = _fetchall_dict(cur)

    by_sess = {
        "Morning": {"count": 0, "litres": _ZERO, "payable": _ZERO},
        "Evening": {"count": 0, "litres": _ZERO, "payable": _ZERO},
    }
    for r in rows:
        sess = r["session"]
        if sess in by_sess:
            by_sess[sess] = {
                "count": int(r["collection_count"] or 0),
                "litres": _q2(r["total_litres"]),
                "payable": _q2(r["total_payable"]),
            }

    tot_count = by_sess["Morning"]["count"] + by_sess["Evening"]["count"]
    tot_litres = _q2(by_sess["Morning"]["litres"] + by_sess["Evening"]["litres"])
    tot_payable = _q2(by_sess["Morning"]["payable"] + by_sess["Evening"]["payable"])

    def _pct(part, whole):
        if whole <= _ZERO:
            return "0.00"
        return f"{((part / whole) * Decimal('100')).quantize(_TWO, rounding=ROUND_HALF_UP):.2f}"

    return {
        "morning": {
            "count": by_sess["Morning"]["count"],
            "litres": float(by_sess["Morning"]["litres"]),
            "litres_str": _fmt2(by_sess["Morning"]["litres"]),
            "payable": float(by_sess["Morning"]["payable"]),
            "payable_str": _fmt2(by_sess["Morning"]["payable"]),
            "share_pct": _pct(by_sess["Morning"]["litres"], tot_litres),
        },
        "evening": {
            "count": by_sess["Evening"]["count"],
            "litres": float(by_sess["Evening"]["litres"]),
            "litres_str": _fmt2(by_sess["Evening"]["litres"]),
            "payable": float(by_sess["Evening"]["payable"]),
            "payable_str": _fmt2(by_sess["Evening"]["payable"]),
            "share_pct": _pct(by_sess["Evening"]["litres"], tot_litres),
        },
        "total": {
            "count": tot_count,
            "litres": float(tot_litres),
            "litres_str": _fmt2(tot_litres),
            "payable": float(tot_payable),
            "payable_str": _fmt2(tot_payable),
            "share_pct": "100.00" if tot_litres > _ZERO else "0.00",
        },
    }


def _query_collection_entries(cooperative_id, start_date, end_date, farmer_id=None):
    with connection.cursor() as cur:
        sql = """
            SELECT
                mc.id,
                mc.collection_code,
                mc.collection_date,
                mc.session,
                mc.quantity,
                mc.applied_fat,
                mc.applied_snf,
                mc.rate_per_litre,
                mc.total_amount,
                f.id AS farmer_id,
                f.farmer_code,
                f.full_name AS farmer_name
            FROM milk_collections mc
            JOIN farmers f
              ON f.id = mc.farmer_id
             AND f.cooperative_id = mc.cooperative_id
            WHERE mc.cooperative_id = %s
              AND mc.collection_date BETWEEN %s AND %s
        """
        params = [cooperative_id, start_date, end_date]
        if farmer_id:
            sql += " AND mc.farmer_id = %s"
            params.append(farmer_id)
        sql += """
            ORDER BY mc.collection_date DESC,
                     CASE WHEN mc.session = 'Morning' THEN 0 ELSE 1 END ASC,
                     f.farmer_code ASC,
                     mc.id DESC
        """
        cur.execute(sql, params)
        return _fetchall_dict(cur)


def _query_daily_breakdown(cooperative_id, start_date, end_date, farmer_id=None):
    with connection.cursor() as cur:
        sql = """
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
        """
        params = [cooperative_id, start_date, end_date]
        if farmer_id:
            sql += " AND mc.farmer_id = %s"
            params.append(farmer_id)
        sql += " GROUP BY mc.collection_date ORDER BY mc.collection_date ASC"
        cur.execute(sql, params)
        return _fetchall_dict(cur)


def _query_farmer_collection_totals(cooperative_id, start_date, end_date, farmer_id=None):
    with connection.cursor() as cur:
        sql = """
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
        """
        params = [cooperative_id, start_date, end_date, cooperative_id]
        if farmer_id:
            sql += " AND f.id = %s"
            params.append(farmer_id)
        sql += """
            GROUP BY f.id, f.farmer_code, f.full_name
            ORDER BY total_litres DESC, f.full_name ASC
        """
        cur.execute(sql, params)
        return _fetchall_dict(cur)


# ─────────────────────────────────────────────────────────────────────────────
# Table / Section Formatters
# ─────────────────────────────────────────────────────────────────────────────

def _entries_section(entries, title="Collection Entries", subtitle="Historical snapshot values preserved"):
    rows = []
    tot_qty = _ZERO
    tot_amt = _ZERO
    for e in entries:
        qty = _q2(e["quantity"])
        amt = _q2(e["total_amount"])
        tot_qty += qty
        tot_amt += amt
        rows.append([
            e["collection_code"],
            _iso(e["collection_date"]),
            f"{e['farmer_name']} ({e['farmer_code']})",
            e["session"],
            f"{qty:.2f}",
            f"{_q2(e['applied_fat']):.2f}%" if e["applied_fat"] is not None else "—",
            f"{_q2(e['applied_snf']):.2f}%" if e["applied_snf"] is not None else "—",
            f"{_q2(e['rate_per_litre']):.2f}" if e["rate_per_litre"] is not None else "—",
            f"{amt:.2f}" if e["total_amount"] is not None else "—",
        ])
    return {
        "id": "collection_entries",
        "title": title,
        "subtitle": subtitle,
        "columns": [
            "Collection ID",
            "Date",
            "Farmer",
            "Session",
            "Quantity (L)",
            "Fat (%)",
            "SNF (%)",
            "Rate/L (NPR)",
            "Total (NPR)",
        ],
        "rows": rows,
        "totals_row": [
            f"Total ({len(rows)} entries)",
            "",
            "",
            "",
            f"{_q2(tot_qty):.2f}",
            "",
            "",
            "",
            f"{_q2(tot_amt):.2f}",
        ] if rows else None,
        "empty_message": "No milk collection records found for the selected criteria.",
    }


def _daily_breakdown_section(daily_rows, title="Date-wise Collection Summary"):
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
    return {
        "id": "daily_summary",
        "title": title,
        "subtitle": "Date-wise litres and NPR payable split by Morning and Evening sessions",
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
        "empty_message": "No daily collection summaries found in this period.",
    }


def _farmer_totals_section(farmer_rows, title="Farmer-wise Collection Totals"):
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
        "subtitle": "Aggregated litres, average snapshot Fat/SNF, and payable amount per farmer",
        "columns": [
            "Farmer ID",
            "Farmer Name",
            "Collections",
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


def _daily_session_chart(daily_rows, title="Morning vs Evening Collection", subtitle="Litres by date"):
    labels = [_iso(d["collection_date"]) for d in daily_rows]
    morning = [float(_q2(d["morning_litres"])) for d in daily_rows]
    evening = [float(_q2(d["evening_litres"])) for d in daily_rows]
    return {
        "type": "bar",
        "title": title,
        "subtitle": subtitle,
        "labels": labels,
        "datasets": [
            {
                "label": "Morning (L)",
                "data": morning,
                "backgroundColor": "rgba(22, 101, 52, 0.80)",
            },
            {
                "label": "Evening (L)",
                "data": evening,
                "backgroundColor": "rgba(79, 70, 229, 0.55)",
            },
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Individual Report Builders (9 Categories)
# ─────────────────────────────────────────────────────────────────────────────

def _build_daily_collection_report(coop_id, start_date, end_date, farmer_id, farmer_obj):
    entries = _query_collection_entries(coop_id, start_date, end_date, farmer_id)
    comp = get_session_comparison(coop_id, start_date, end_date, farmer_id)

    total_litres = _q2(comp["total"]["litres"])
    total_payable = _q2(comp["total"]["payable"])
    avg_rate = _q2(total_payable / total_litres) if total_litres > _ZERO else _ZERO

    return {
        "report_title": "Daily Milk Collection Report",
        "include_comparison": True,
        "comparison": comp,
        "summary_cards": [
            {"label": "Total Collection", "value": _fmt2(total_litres), "unit": "L", "tone": "card-teal"},
            {"label": "Total Payable", "value": _fmt2(total_payable), "currency": "NPR", "tone": "card-green"},
            {"label": "Morning vs Evening", "value": f"{comp['morning']['litres_str']} / {comp['evening']['litres_str']}", "unit": "L", "tone": "card-amber"},
            {"label": "Collection Entries", "value": str(len(entries)), "tone": "card-indigo"},
        ],
        "chart": {
            "type": "bar",
            "title": "Morning vs Evening Comparison",
            "subtitle": f"{start_date} to {end_date} (Litres & Entries)",
            "labels": ["Morning", "Evening"],
            "datasets": [
                {
                    "label": "Quantity (L)",
                    "data": [comp["morning"]["litres"], comp["evening"]["litres"]],
                    "backgroundColor": ["rgba(22, 101, 52, 0.85)", "rgba(79, 70, 229, 0.65)"],
                }
            ],
        },
        "meta_notes": [
            f"Average weighted rate: NPR {_fmt2(avg_rate)} / L" if total_litres > _ZERO else "No milk recorded for this date.",
        ],
        "sections": [
            _entries_section(
                entries,
                title="Daily Milk Collection Entries",
                subtitle="Farmer-wise Morning & Evening entries with Fat%, SNF%, Rate/L, and Payable Amount",
            )
        ],
    }


def _build_weekly_collection_report(coop_id, start_date, end_date, farmer_id, farmer_obj):
    daily_rows = _query_daily_breakdown(coop_id, start_date, end_date, farmer_id)
    comp = get_session_comparison(coop_id, start_date, end_date, farmer_id)
    start_dt = datetime.date.fromisoformat(start_date)
    end_dt = datetime.date.fromisoformat(end_date)
    days_count = max(1, (end_dt - start_dt).days + 1)
    tot_litres = _q2(comp["total"]["litres"])
    avg_daily = _q2(tot_litres / Decimal(days_count))

    return {
        "report_title": "Weekly Collection Report",
        "include_comparison": True,
        "comparison": comp,
        "summary_cards": [
            {"label": "Weekly Total Litres", "value": comp["total"]["litres_str"], "unit": "L", "tone": "card-teal"},
            {"label": "Weekly Total Payable", "value": comp["total"]["payable_str"], "currency": "NPR", "tone": "card-green"},
            {"label": "Average Daily Collection", "value": _fmt2(avg_daily), "unit": "L/day", "tone": "card-amber"},
            {"label": "Total Entries", "value": str(comp["total"]["count"]), "tone": "card-indigo"},
        ],
        "chart": _daily_session_chart(daily_rows, title="Weekly Date-wise Collection (Morning vs Evening)"),
        "meta_notes": [f"Period span: {days_count} day(s) ({start_date} to {end_date})"],
        "sections": [
            _daily_breakdown_section(daily_rows, title="Date-wise Weekly Collection Breakdown"),
        ],
    }


def _build_monthly_collection_report(coop_id, start_date, end_date, farmer_id, farmer_obj):
    daily_rows = _query_daily_breakdown(coop_id, start_date, end_date, farmer_id)
    farmer_rows = _query_farmer_collection_totals(coop_id, start_date, end_date, farmer_id)
    comp = get_session_comparison(coop_id, start_date, end_date, farmer_id)

    start_dt = datetime.date.fromisoformat(start_date)
    end_dt = datetime.date.fromisoformat(end_date)
    days_in_period = max(1, (end_dt - start_dt).days + 1)
    active_days = len(daily_rows)
    tot_litres = _q2(comp["total"]["litres"])
    avg_daily_period = _q2(tot_litres / Decimal(days_in_period))
    avg_active_day = _q2(tot_litres / Decimal(active_days)) if active_days else _ZERO

    return {
        "report_title": "Monthly Collection Report",
        "include_comparison": True,
        "comparison": comp,
        "summary_cards": [
            {"label": "Total Milk Quantity", "value": comp["total"]["litres_str"], "unit": "L", "tone": "card-teal"},
            {"label": "Total Payable Amount", "value": comp["total"]["payable_str"], "currency": "NPR", "tone": "card-green"},
            {"label": "Average Daily Collection", "value": _fmt2(avg_daily_period), "unit": "L/day", "tone": "card-amber"},
            {"label": "Contributing Farmers", "value": str(len(farmer_rows)), "tone": "card-indigo"},
        ],
        "chart": _daily_session_chart(daily_rows, title="Monthly Daily Collection Trend"),
        "meta_notes": [
            f"Average across {days_in_period} calendar day(s): {_fmt2(avg_daily_period)} L/day | Average across {active_days} active collection day(s): {_fmt2(avg_active_day)} L/day",
        ],
        "sections": [
            _daily_breakdown_section(daily_rows, title="Daily Collection Summary"),
            _farmer_totals_section(farmer_rows, title="Farmer-wise Monthly Totals"),
        ],
    }


def _build_custom_collection_report(coop_id, start_date, end_date, farmer_id, farmer_obj):
    daily_rows = _query_daily_breakdown(coop_id, start_date, end_date, farmer_id)
    farmer_rows = _query_farmer_collection_totals(coop_id, start_date, end_date, farmer_id)
    entries = _query_collection_entries(coop_id, start_date, end_date, farmer_id)
    comp = get_session_comparison(coop_id, start_date, end_date, farmer_id)

    start_dt = datetime.date.fromisoformat(start_date)
    end_dt = datetime.date.fromisoformat(end_date)
    days_count = max(1, (end_dt - start_dt).days + 1)
    tot_litres = _q2(comp["total"]["litres"])
    tot_payable = _q2(comp["total"]["payable"])
    avg_rate = _q2(tot_payable / tot_litres) if tot_litres > _ZERO else _ZERO

    return {
        "report_title": "Custom Date Range Collection Report",
        "include_comparison": True,
        "comparison": comp,
        "summary_cards": [
            {"label": "Period Total Quantity", "value": comp["total"]["litres_str"], "unit": "L", "tone": "card-teal"},
            {"label": "Period Total Payable", "value": comp["total"]["payable_str"], "currency": "NPR", "tone": "card-green"},
            {"label": "Weighted Avg Rate/L", "value": _fmt2(avg_rate), "currency": "NPR", "tone": "card-amber"},
            {"label": "Total Entries", "value": str(len(entries)), "tone": "card-indigo"},
        ],
        "chart": _daily_session_chart(daily_rows, title="Custom Period Morning vs Evening Litres"),
        "meta_notes": [f"Historical custom range: {start_date} to {end_date} ({days_count} day(s))"],
        "sections": [
            _farmer_totals_section(farmer_rows, title="Farmer-wise Summary in Range"),
            _daily_breakdown_section(daily_rows, title="Date-wise Summary in Range"),
            _entries_section(entries, title="Detailed Collection Ledger"),
        ],
    }


def _build_farmer_collection_statement(coop_id, start_date, end_date, farmer_id, farmer_obj):
    entries = _query_collection_entries(coop_id, start_date, end_date, farmer_id)
    comp = get_session_comparison(coop_id, start_date, end_date, farmer_id)
    farmer_rows = _query_farmer_collection_totals(coop_id, start_date, end_date, farmer_id)

    tot_litres = _q2(comp["total"]["litres"])
    tot_payable = _q2(comp["total"]["payable"])
    avg_rate = _q2(tot_payable / tot_litres) if tot_litres > _ZERO else _ZERO

    notes = []
    if farmer_obj:
        notes.append(
            f"Farmer: {farmer_obj['full_name']} ({farmer_obj['farmer_code']}) | "
            f"Phone: {farmer_obj['phone']} | Address: {farmer_obj['address']}"
        )
    else:
        notes.append("Showing statements across all registered farmers (select a specific farmer to isolate one statement).")

    daily_rows = _query_daily_breakdown(coop_id, start_date, end_date, farmer_id)

    sections = []
    if not farmer_obj:
        sections.append(_farmer_totals_section(farmer_rows, title="Farmer-wise Summary"))
    sections.append(
        _entries_section(
            entries,
            title="Collection History" + (f" — {farmer_obj['full_name']}" if farmer_obj else ""),
            subtitle="Date, session, quantity, snapshot Fat/SNF, rate/litre, and total payable",
        )
    )

    return {
        "report_title": "Farmer-wise Collection Statement",
        "include_comparison": True,
        "comparison": comp,
        "summary_cards": [
            {"label": "Total Quantity", "value": _fmt2(tot_litres), "unit": "L", "tone": "card-teal"},
            {"label": "Total Payable", "value": _fmt2(tot_payable), "currency": "NPR", "tone": "card-green"},
            {"label": "Avg Rate / Litre", "value": _fmt2(avg_rate), "currency": "NPR", "tone": "card-amber"},
            {"label": "Total Collections", "value": str(len(entries)), "tone": "card-indigo"},
        ],
        "chart": _daily_session_chart(
            daily_rows,
            title="Collection Trend" + (f" — {farmer_obj['full_name']}" if farmer_obj else ""),
        ),
        "meta_notes": notes,
        "sections": sections,
    }


def _query_farmer_payment_statement_metrics(cooperative_id, start_date, end_date, farmer_id=None):
    """
    Compute per-farmer financial statement figures with strict historical & allocation integrity:
      - opening_balance = collections (< start_date) - payments (payment_date < start_date)
      - previous_unpaid_alloc = unpaid portion of collections (< start_date) based on payment_allocations
      - current_earnings = collections in [start_date, end_date]
      - payments_received = payments in [start_date, end_date]
      - remaining_outstanding = total unpaid across collections (<= end_date) based on payment_allocations
    """
    with connection.cursor() as cur:
        farmer_filter_sql = " AND f.id = %s" if farmer_id else ""
        params = [
            cooperative_id, start_date,   # mc_pre
            cooperative_id, start_date,   # fp_pre
            cooperative_id, cooperative_id, start_date,  # mc_prev_unpaid (alloc subquery + mc)
            cooperative_id, start_date, end_date,        # mc_cur
            cooperative_id, start_date, end_date,        # fp_cur
            cooperative_id, cooperative_id, end_date,    # mc_rem (alloc subquery + mc)
            cooperative_id,               # WHERE f.cooperative_id
        ]
        if farmer_id:
            params.append(farmer_id)

        cur.execute(
            f"""
            SELECT
                f.id AS farmer_id,
                f.farmer_code,
                f.full_name AS farmer_name,
                f.phone,
                f.address,
                COALESCE(mc_pre.pre_payable, 0) AS pre_payable,
                COALESCE(fp_pre.pre_paid, 0) AS pre_paid,
                (COALESCE(mc_pre.pre_payable, 0) - COALESCE(fp_pre.pre_paid, 0)) AS opening_balance,
                COALESCE(mc_prev_unpaid.prev_unpaid, 0) AS previous_unpaid,
                COALESCE(mc_cur.cur_litres, 0) AS current_litres,
                COALESCE(mc_cur.cur_earnings, 0) AS current_earnings,
                COALESCE(fp_cur.cur_payments, 0) AS payments_received,
                COALESCE(mc_rem.rem_outstanding, 0) AS remaining_outstanding
            FROM farmers f
            LEFT JOIN (
                SELECT farmer_id, SUM(COALESCE(total_amount, 0)) AS pre_payable
                FROM milk_collections
                WHERE cooperative_id = %s AND collection_date < %s
                GROUP BY farmer_id
            ) mc_pre ON mc_pre.farmer_id = f.id
            LEFT JOIN (
                SELECT farmer_id, SUM(total_amount) AS pre_paid
                FROM farmer_payments
                WHERE cooperative_id = %s AND payment_date < %s
                GROUP BY farmer_id
            ) fp_pre ON fp_pre.farmer_id = f.id
            LEFT JOIN (
                SELECT
                    mc.farmer_id,
                    SUM(COALESCE(mc.total_amount, 0) - COALESCE(pa_sum.paid_amt, 0)) AS prev_unpaid
                FROM milk_collections mc
                LEFT JOIN (
                    SELECT pa.milk_collection_id, SUM(pa.allocated_amount) AS paid_amt
                    FROM payment_allocations pa
                    JOIN milk_collections mc2 ON mc2.id = pa.milk_collection_id
                    WHERE mc2.cooperative_id = %s
                    GROUP BY pa.milk_collection_id
                ) pa_sum ON pa_sum.milk_collection_id = mc.id
                WHERE mc.cooperative_id = %s
                  AND mc.collection_date < %s
                  AND mc.total_amount IS NOT NULL
                GROUP BY mc.farmer_id
            ) mc_prev_unpaid ON mc_prev_unpaid.farmer_id = f.id
            LEFT JOIN (
                SELECT
                    farmer_id,
                    SUM(quantity) AS cur_litres,
                    SUM(COALESCE(total_amount, 0)) AS cur_earnings
                FROM milk_collections
                WHERE cooperative_id = %s AND collection_date BETWEEN %s AND %s
                GROUP BY farmer_id
            ) mc_cur ON mc_cur.farmer_id = f.id
            LEFT JOIN (
                SELECT farmer_id, SUM(total_amount) AS cur_payments
                FROM farmer_payments
                WHERE cooperative_id = %s AND payment_date BETWEEN %s AND %s
                GROUP BY farmer_id
            ) fp_cur ON fp_cur.farmer_id = f.id
            LEFT JOIN (
                SELECT
                    mc.farmer_id,
                    SUM(COALESCE(mc.total_amount, 0) - COALESCE(pa_sum.paid_amt, 0)) AS rem_outstanding
                FROM milk_collections mc
                LEFT JOIN (
                    SELECT pa.milk_collection_id, SUM(pa.allocated_amount) AS paid_amt
                    FROM payment_allocations pa
                    JOIN milk_collections mc2 ON mc2.id = pa.milk_collection_id
                    WHERE mc2.cooperative_id = %s
                    GROUP BY pa.milk_collection_id
                ) pa_sum ON pa_sum.milk_collection_id = mc.id
                WHERE mc.cooperative_id = %s
                  AND mc.collection_date <= %s
                  AND mc.total_amount IS NOT NULL
                GROUP BY mc.farmer_id
            ) mc_rem ON mc_rem.farmer_id = f.id
            WHERE f.cooperative_id = %s
              {farmer_filter_sql}
            ORDER BY remaining_outstanding DESC, f.full_name ASC
            """,
            params,
        )
        return _fetchall_dict(cur)


def _build_farmer_payment_statement(coop_id, start_date, end_date, farmer_id, farmer_obj):
    stmt_rows = _query_farmer_payment_statement_metrics(coop_id, start_date, end_date, farmer_id)
    payments = coredb.get_payment_history(coop_id, farmer_id=farmer_id, start_date=start_date, end_date=end_date)

    tot_opening = _ZERO
    tot_prev_unpaid = _ZERO
    tot_cur_earn = _ZERO
    tot_pay_recv = _ZERO
    tot_rem_out = _ZERO

    ledger_rows = []
    for r in stmt_rows:
        op = _q2(r["opening_balance"])
        pu = _q2(r["previous_unpaid"])
        ce = _q2(r["current_earnings"])
        pr = _q2(r["payments_received"])
        ro = _q2(r["remaining_outstanding"])
        # Filter out completely inactive farmers if showing all farmers
        if not farmer_id and op == _ZERO and pu == _ZERO and ce == _ZERO and pr == _ZERO and ro == _ZERO:
            continue
        tot_opening += op
        tot_prev_unpaid += pu
        tot_cur_earn += ce
        tot_pay_recv += pr
        tot_rem_out += ro
        ledger_rows.append([
            r["farmer_code"],
            r["farmer_name"],
            f"{op:.2f}",
            f"{pu:.2f}",
            f"{ce:.2f}",
            f"{pr:.2f}",
            f"{ro:.2f}",
        ])

    pay_rows = []
    pay_sum = _ZERO
    for p in payments:
        amt = _q2(p["total_amount"])
        pay_sum += amt
        pay_rows.append([
            f"PAY-{int(p['id']):04d}",
            _iso(p["payment_date"]),
            f"{p['farmer_name']} ({p['farmer_code']})",
            f"{_iso(p['period_start'])} to {_iso(p['period_end'])}",
            p["payment_method"],
            p["reference_number"] or "—",
            f"{amt:.2f}",
            p["recorded_by_name"],
        ])

    notes = []
    if farmer_obj:
        notes.append(
            f"Farmer: {farmer_obj['full_name']} ({farmer_obj['farmer_code']}) | "
            f"Phone: {farmer_obj['phone']} | Previous unpaid collections balance (allocation-based): NPR {_fmt2(tot_prev_unpaid)}"
        )
    else:
        notes.append(
            f"Cooperative-wide farmer payment statements | Previous unpaid collections balance (allocation-based): NPR {_fmt2(tot_prev_unpaid)}"
        )

    sections = [
        {
            "id": "farmer_payment_ledger",
            "title": "Payment Statement Summary" + (f" — {farmer_obj['full_name']}" if farmer_obj else ""),
            "subtitle": "Opening balance, previous unpaid allocations, current period milk earnings, payments received, and remaining balance",
            "columns": [
                "Farmer ID",
                "Farmer Name",
                "Opening Bal. (NPR)",
                "Prev. Unpaid (NPR)",
                "Period Earnings (NPR)",
                "Payments Recv. (NPR)",
                "Remaining Bal. (NPR)",
            ],
            "rows": ledger_rows,
            "totals_row": [
                "Total",
                f"{len(ledger_rows)} farmer(s)",
                f"{_q2(tot_opening):.2f}",
                f"{_q2(tot_prev_unpaid):.2f}",
                f"{_q2(tot_cur_earn):.2f}",
                f"{_q2(tot_pay_recv):.2f}",
                f"{_q2(tot_rem_out):.2f}",
            ] if ledger_rows else None,
            "empty_message": "No payment statement activity found for the selected criteria.",
        },
        {
            "id": "payments_received_list",
            "title": "Payments Received in Period",
            "subtitle": f"Payments dated between {start_date} and {end_date}",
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
            "rows": pay_rows,
            "totals_row": [
                f"Total ({len(pay_rows)} txns)",
                "",
                "",
                "",
                "",
                "",
                f"{_q2(pay_sum):.2f}",
                "",
            ] if pay_rows else None,
            "empty_message": "No payments received in the selected date range.",
        },
    ]

    return {
        "report_title": "Farmer-wise Payment Statement",
        "include_comparison": False,
        "comparison": None,
        "summary_cards": [
            {"label": "Opening Balance", "value": _fmt2(tot_opening), "currency": "NPR", "tone": "card-indigo"},
            {"label": "Period Milk Earnings", "value": _fmt2(tot_cur_earn), "currency": "NPR", "tone": "card-teal"},
            {"label": "Payments Received", "value": _fmt2(tot_pay_recv), "currency": "NPR", "tone": "card-emerald"},
            {"label": "Remaining Outstanding", "value": _fmt2(tot_rem_out), "currency": "NPR", "tone": "card-rose"},
        ],
        "chart": {
            "type": "bar",
            "title": "Earnings vs Payments vs Remaining Balance",
            "subtitle": f"Period {start_date} to {end_date} (NPR)",
            "labels": ["Opening Balance", "Period Earnings", "Payments Received", "Remaining Balance"],
            "datasets": [
                {
                    "label": "Amount (NPR)",
                    "data": [
                        float(_q2(tot_opening)),
                        float(_q2(tot_cur_earn)),
                        float(_q2(tot_pay_recv)),
                        float(_q2(tot_rem_out)),
                    ],
                    "backgroundColor": [
                        "rgba(79, 70, 229, 0.70)",
                        "rgba(13, 148, 136, 0.75)",
                        "rgba(5, 150, 105, 0.80)",
                        "rgba(225, 29, 72, 0.75)",
                    ],
                }
            ],
        },
        "meta_notes": notes,
        "sections": sections,
    }


def _build_payment_summary_report(coop_id, start_date, end_date, farmer_id, farmer_obj):
    with connection.cursor() as cur:
        farmer_sql = " AND f.id = %s" if farmer_id else ""
        params = [coop_id, start_date, end_date, coop_id, coop_id]
        if farmer_id:
            params.append(farmer_id)
        cur.execute(
            f"""
            SELECT
                f.id AS farmer_id,
                f.farmer_code,
                f.full_name AS farmer_name,
                COUNT(mc.id) AS collection_count,
                COALESCE(SUM(mc.quantity), 0) AS total_litres,
                COALESCE(SUM(mc.total_amount), 0) AS total_payable,
                COALESCE(SUM(COALESCE(pa_sum.paid_amount, 0)), 0) AS total_paid,
                COALESCE(SUM(COALESCE(mc.total_amount, 0) - COALESCE(pa_sum.paid_amount, 0)), 0) AS outstanding
            FROM farmers f
            JOIN milk_collections mc
              ON mc.farmer_id = f.id
             AND mc.cooperative_id = %s
             AND mc.collection_date BETWEEN %s AND %s
             AND mc.total_amount IS NOT NULL
            LEFT JOIN (
                SELECT pa.milk_collection_id, SUM(pa.allocated_amount) AS paid_amount
                FROM payment_allocations pa
                JOIN milk_collections mc2 ON mc2.id = pa.milk_collection_id
                WHERE mc2.cooperative_id = %s
                GROUP BY pa.milk_collection_id
            ) pa_sum ON pa_sum.milk_collection_id = mc.id
            WHERE f.cooperative_id = %s
              {farmer_sql}
            GROUP BY f.id, f.farmer_code, f.full_name
            ORDER BY outstanding DESC, f.full_name ASC
            """,
            params,
        )
        summary_rows = _fetchall_dict(cur)

        # Method breakdown for payments dated in [start_date, end_date]
        m_sql = """
            SELECT
                fp.payment_method,
                COUNT(fp.id) AS txn_count,
                COALESCE(SUM(fp.total_amount), 0) AS total_received
            FROM farmer_payments fp
            WHERE fp.cooperative_id = %s
              AND fp.payment_date BETWEEN %s AND %s
        """
        m_params = [coop_id, start_date, end_date]
        if farmer_id:
            m_sql += " AND fp.farmer_id = %s"
            m_params.append(farmer_id)
        m_sql += " GROUP BY fp.payment_method ORDER BY total_received DESC"
        cur.execute(m_sql, m_params)
        method_rows = _fetchall_dict(cur)

    tot_payable = _ZERO
    tot_paid_alloc = _ZERO
    tot_out = _ZERO
    tot_litres = _ZERO
    tot_cols = 0

    full_cnt = partial_cnt = unpaid_cnt = 0
    full_amt = partial_paid_amt = partial_out_amt = unpaid_amt = _ZERO

    farmer_table_rows = []
    for r in summary_rows:
        pay = _q2(r["total_payable"])
        paid = _q2(r["total_paid"])
        out = _q2(r["outstanding"])
        lit = _q2(r["total_litres"])
        cnt = int(r["collection_count"] or 0)

        tot_payable += pay
        tot_paid_alloc += paid
        tot_out += out
        tot_litres += lit
        tot_cols += cnt

        if out <= _ZERO:
            status = "Paid"
            full_cnt += 1
            full_amt += paid
        elif paid > _ZERO:
            status = "Partially Paid"
            partial_cnt += 1
            partial_paid_amt += paid
            partial_out_amt += out
        else:
            status = "Unpaid"
            unpaid_cnt += 1
            unpaid_amt += out

        farmer_table_rows.append([
            r["farmer_code"],
            r["farmer_name"],
            str(cnt),
            f"{lit:.2f}",
            f"{pay:.2f}",
            f"{paid:.2f}",
            f"{out:.2f}",
            status,
        ])

    method_table_rows = []
    tot_txns = 0
    tot_received = _ZERO
    for m in method_rows:
        tc = int(m["txn_count"] or 0)
        tr = _q2(m["total_received"])
        tot_txns += tc
        tot_received += tr
        method_table_rows.append([m["payment_method"], str(tc), f"{tr:.2f}"])

    breakdown_rows = [
        ["Paid (Full Settlement)", str(full_cnt), f"{_q2(full_amt):.2f}", "0.00"],
        ["Partially Paid", str(partial_cnt), f"{_q2(partial_paid_amt):.2f}", f"{_q2(partial_out_amt):.2f}"],
        ["Unpaid", str(unpaid_cnt), "0.00", f"{_q2(unpaid_amt):.2f}"],
    ]

    return {
        "report_title": "Payment Summary Report",
        "include_comparison": False,
        "comparison": None,
        "summary_cards": [
            {"label": "Total Payable", "value": _fmt2(tot_payable), "currency": "NPR", "tone": "card-teal"},
            {"label": "Total Paid (Allocated)", "value": _fmt2(tot_paid_alloc), "currency": "NPR", "tone": "card-emerald"},
            {"label": "Total Outstanding", "value": _fmt2(tot_out), "currency": "NPR", "tone": "card-rose"},
            {"label": "Payments Received (In Period)", "value": _fmt2(tot_received), "currency": "NPR", "tone": "card-green"},
        ],
        "chart": {
            "type": "doughnut",
            "title": "Settlement Status Breakdown",
            "subtitle": "Allocated Paid vs Outstanding (NPR)",
            "labels": ["Paid (Settled)", "Outstanding Due"],
            "datasets": [
                {
                    "label": "Amount (NPR)",
                    "data": [float(_q2(tot_paid_alloc)), float(_q2(tot_out))],
                    "backgroundColor": ["rgba(5, 150, 105, 0.85)", "rgba(225, 29, 72, 0.78)"],
                }
            ],
        },
        "meta_notes": [
            f"Settlement Status Count: {full_cnt} Paid, {partial_cnt} Partially Paid, {unpaid_cnt} Unpaid farmer(s).",
            f"Transactions recorded between {start_date} and {end_date}: {tot_txns} payment(s) totalling NPR {_fmt2(tot_received)}.",
        ],
        "sections": [
            {
                "id": "payment_farmer_summary",
                "title": "Farmer-wise Payment Summary",
                "subtitle": f"Collections in {start_date} to {end_date} and their actual payment allocations",
                "columns": [
                    "Farmer ID",
                    "Farmer Name",
                    "Collections",
                    "Quantity (L)",
                    "Total Payable (NPR)",
                    "Total Paid (NPR)",
                    "Outstanding (NPR)",
                    "Status",
                ],
                "rows": farmer_table_rows,
                "totals_row": [
                    "Total",
                    f"{len(farmer_table_rows)} farmer(s)",
                    str(tot_cols),
                    f"{_q2(tot_litres):.2f}",
                    f"{_q2(tot_payable):.2f}",
                    f"{_q2(tot_paid_alloc):.2f}",
                    f"{_q2(tot_out):.2f}",
                    "",
                ] if farmer_table_rows else None,
                "empty_message": "No payable collections found in this period.",
            },
            {
                "id": "settlement_status_breakdown",
                "title": "Full vs Partial Payment Breakdown",
                "subtitle": "Farmer settlement distribution for the selected period",
                "columns": ["Settlement Category", "Farmers", "Paid Amount (NPR)", "Remaining Balance (NPR)"],
                "rows": breakdown_rows,
                "totals_row": [
                    "Total",
                    str(full_cnt + partial_cnt + unpaid_cnt),
                    f"{_q2(tot_paid_alloc):.2f}",
                    f"{_q2(tot_out):.2f}",
                ],
                "empty_message": "No settlement breakdown available.",
            },
            {
                "id": "payment_method_breakdown",
                "title": "Payments Received by Method",
                "subtitle": f"Cash, Bank Transfer, Cheque, and Mobile Payments dated {start_date} to {end_date}",
                "columns": ["Payment Method", "Transactions", "Total Received (NPR)"],
                "rows": method_table_rows,
                "totals_row": ["Total", str(tot_txns), f"{_q2(tot_received):.2f}"] if method_table_rows else None,
                "empty_message": "No payment transactions recorded in this date range.",
            },
        ],
    }


def _build_outstanding_dues_report(coop_id, start_date, end_date, farmer_id, farmer_obj):
    with connection.cursor() as cur:
        farmer_sql = " AND f.id = %s" if farmer_id else ""
        params = [coop_id, end_date, coop_id, coop_id]
        if farmer_id:
            params.append(farmer_id)
        cur.execute(
            f"""
            SELECT
                f.id AS farmer_id,
                f.farmer_code,
                f.full_name AS farmer_name,
                f.phone,
                COUNT(mc.id) AS collection_count,
                COALESCE(SUM(mc.total_amount), 0) AS total_payable,
                COALESCE(SUM(COALESCE(pa_sum.paid_amount, 0)), 0) AS total_paid,
                COALESCE(SUM(COALESCE(mc.total_amount, 0) - COALESCE(pa_sum.paid_amount, 0)), 0) AS remaining_balance,
                MIN(
                    CASE
                        WHEN (COALESCE(mc.total_amount, 0) - COALESCE(pa_sum.paid_amount, 0)) > 0
                        THEN mc.collection_date
                        ELSE NULL
                    END
                ) AS oldest_unpaid_date
            FROM farmers f
            JOIN milk_collections mc
              ON mc.farmer_id = f.id
             AND mc.cooperative_id = %s
             AND mc.collection_date <= %s
             AND mc.total_amount IS NOT NULL
            LEFT JOIN (
                SELECT pa.milk_collection_id, SUM(pa.allocated_amount) AS paid_amount
                FROM payment_allocations pa
                JOIN milk_collections mc2 ON mc2.id = pa.milk_collection_id
                WHERE mc2.cooperative_id = %s
                GROUP BY pa.milk_collection_id
            ) pa_sum ON pa_sum.milk_collection_id = mc.id
            WHERE f.cooperative_id = %s
              {farmer_sql}
            GROUP BY f.id, f.farmer_code, f.full_name, f.phone
            ORDER BY remaining_balance DESC, oldest_unpaid_date ASC, f.full_name ASC
            """,
            params,
        )
        rows = _fetchall_dict(cur)

    tot_payable = _ZERO
    tot_paid = _ZERO
    tot_rem = _ZERO
    awaiting_farmers = 0
    table_rows = []
    chart_labels = []
    chart_vals = []

    for r in rows:
        pay = _q2(r["total_payable"])
        paid = _q2(r["total_paid"])
        rem = _q2(r["remaining_balance"])
        tot_payable += pay
        tot_paid += paid
        tot_rem += rem

        if rem <= _ZERO:
            status = "Paid"
        elif paid > _ZERO:
            status = "Partially Paid"
            awaiting_farmers += 1
        else:
            status = "Unpaid"
            awaiting_farmers += 1

        if rem > _ZERO and len(chart_labels) < 10:
            chart_labels.append(f"{r['farmer_name']} ({r['farmer_code']})")
            chart_vals.append(float(rem))

        table_rows.append([
            r["farmer_code"],
            r["farmer_name"],
            r["phone"],
            _iso(r["oldest_unpaid_date"]),
            f"{pay:.2f}",
            f"{paid:.2f}",
            f"{rem:.2f}",
            status,
        ])

    return {
        "report_title": "Outstanding Dues Report",
        "include_comparison": False,
        "comparison": None,
        "summary_cards": [
            {"label": "Total Remaining Dues", "value": _fmt2(tot_rem), "currency": "NPR", "tone": "card-rose"},
            {"label": "Farmers Awaiting Payment", "value": str(awaiting_farmers), "tone": "card-amber"},
            {"label": "Cumulative Payable", "value": _fmt2(tot_payable), "currency": "NPR", "tone": "card-teal"},
            {"label": "Cumulative Paid", "value": _fmt2(tot_paid), "currency": "NPR", "tone": "card-emerald"},
        ],
        "chart": {
            "type": "bar",
            "title": "Top Outstanding Farmer Balances",
            "subtitle": f"Cumulative dues up to {end_date} (NPR)",
            "labels": chart_labels if chart_labels else ["No Dues"],
            "datasets": [
                {
                    "label": "Remaining Balance (NPR)",
                    "data": chart_vals if chart_vals else [0],
                    "backgroundColor": "rgba(225, 29, 72, 0.78)",
                }
            ],
        },
        "meta_notes": [
            f"Cumulative balances computed from actual payment allocations for all priced collections dated up to {end_date}.",
        ],
        "sections": [
            {
                "id": "outstanding_dues_table",
                "title": "Farmer Outstanding Dues Breakdown",
                "subtitle": "Sorted by highest remaining balance and oldest unpaid collection date",
                "columns": [
                    "Farmer ID",
                    "Farmer Name",
                    "Phone",
                    "Oldest Unpaid Date",
                    "Total Payable (NPR)",
                    "Total Paid (NPR)",
                    "Remaining Balance (NPR)",
                    "Status",
                ],
                "rows": table_rows,
                "totals_row": [
                    "Total",
                    f"{len(table_rows)} farmer(s)",
                    "",
                    "",
                    f"{_q2(tot_payable):.2f}",
                    f"{_q2(tot_paid):.2f}",
                    f"{_q2(tot_rem):.2f}",
                    "",
                ] if table_rows else None,
                "empty_message": "No priced collections found up to the selected end date.",
            }
        ],
    }


def _build_quality_analysis_report(coop_id, start_date, end_date, farmer_id, farmer_obj):
    with connection.cursor() as cur:
        farmer_filter = " AND t.farmer_id = %s" if farmer_id else ""
        base_params = [coop_id, start_date, end_date]
        if farmer_id:
            base_params.append(farmer_id)

        # 1. Trend over period (date-wise averages)
        cur.execute(
            f"""
            SELECT
                DATE(t.tested_at) AS test_date,
                COUNT(t.id) AS test_count,
                ROUND(AVG(t.fat), 2) AS avg_fat,
                ROUND(AVG(t.snf), 2) AS avg_snf,
                ROUND(AVG(t.clr), 2) AS avg_clr
            FROM milk_quality_tests t
            WHERE t.cooperative_id = %s
              AND DATE(t.tested_at) BETWEEN %s AND %s
              {farmer_filter}
            GROUP BY DATE(t.tested_at)
            ORDER BY test_date ASC
            """,
            base_params,
        )
        trend_rows = _fetchall_dict(cur)

        # 2. Farmer-wise summary
        f_params = [coop_id, start_date, end_date, coop_id]
        f_sql = " AND f.id = %s" if farmer_id else ""
        if farmer_id:
            f_params.append(farmer_id)
        cur.execute(
            f"""
            SELECT
                f.id AS farmer_id,
                f.farmer_code,
                f.full_name AS farmer_name,
                COUNT(t.id) AS test_count,
                ROUND(AVG(t.fat), 2) AS avg_fat,
                ROUND(AVG(t.snf), 2) AS avg_snf,
                MIN(t.fat) AS min_fat,
                MAX(t.fat) AS max_fat,
                MIN(t.snf) AS min_snf,
                MAX(t.snf) AS max_snf,
                MAX(t.tested_at) AS latest_test_at
            FROM farmers f
            JOIN milk_quality_tests t
              ON t.farmer_id = f.id
             AND t.cooperative_id = %s
             AND DATE(t.tested_at) BETWEEN %s AND %s
            WHERE f.cooperative_id = %s
              {f_sql}
            GROUP BY f.id, f.farmer_code, f.full_name
            ORDER BY avg_fat DESC, f.full_name ASC
            """,
            f_params,
        )
        farmer_summary_rows = _fetchall_dict(cur)

        # 3. Detailed quality history
        cur.execute(
            f"""
            SELECT
                t.*,
                f.farmer_code,
                f.full_name AS farmer_name
            FROM milk_quality_tests t
            JOIN farmers f
              ON f.id = t.farmer_id
             AND f.cooperative_id = t.cooperative_id
            WHERE t.cooperative_id = %s
              AND DATE(t.tested_at) BETWEEN %s AND %s
              {farmer_filter}
            ORDER BY t.tested_at DESC, t.id DESC
            """,
            base_params,
        )
        history_rows = _fetchall_dict(cur)

    total_tests = len(history_rows)
    if total_tests > 0:
        avg_fat = _q2(sum((_d(h["fat"]) for h in history_rows), _ZERO) / Decimal(total_tests))
        avg_snf = _q2(sum((_d(h["snf"]) for h in history_rows), _ZERO) / Decimal(total_tests))
        clr_vals = [_d(h["clr"]) for h in history_rows if h["clr"] is not None]
        avg_clr = _q2(sum(clr_vals, _ZERO) / Decimal(len(clr_vals))) if clr_vals else None
    else:
        avg_fat = _ZERO
        avg_snf = _ZERO
        avg_clr = None

    farmer_table = [
        [
            r["farmer_code"],
            r["farmer_name"],
            str(int(r["test_count"] or 0)),
            f"{_q2(r['avg_fat']):.2f}%",
            f"{_q2(r['min_fat']):.2f}% - {_q2(r['max_fat']):.2f}%",
            f"{_q2(r['avg_snf']):.2f}%",
            f"{_q2(r['min_snf']):.2f}% - {_q2(r['max_snf']):.2f}%",
            _iso(r["latest_test_at"]),
        ]
        for r in farmer_summary_rows
    ]

    trend_table = [
        [
            _iso(tr["test_date"]),
            str(int(tr["test_count"] or 0)),
            f"{_q2(tr['avg_fat']):.2f}%",
            f"{_q2(tr['avg_snf']):.2f}%",
            f"{_q2(tr['avg_clr']):.2f}" if tr["avg_clr"] is not None else "—",
        ]
        for tr in trend_rows
    ]

    history_table = [
        [
            _iso(h["tested_at"]),
            f"{h['farmer_name']} ({h['farmer_code']})",
            "Manual Lactometer" if h["entry_method"] == "LACTO_CALC" else "Digital Analyzer",
            f"{_q2(h['fat']):.2f}%",
            f"{_q2(h['snf']):.2f}%",
            f"{_q2(h['clr']):.2f}" if h["clr"] is not None else "—",
        ]
        for h in history_rows
    ]

    return {
        "report_title": "Fat & SNF Quality Analysis",
        "include_comparison": False,
        "comparison": None,
        "summary_cards": [
            {"label": "Total Quality Tests", "value": str(total_tests), "tone": "card-indigo"},
            {"label": "Average Fat (%)", "value": _fmt2(avg_fat), "unit": "%", "tone": "card-amber"},
            {"label": "Average SNF (%)", "value": _fmt2(avg_snf), "unit": "%", "tone": "card-teal"},
            {"label": "Average CLR", "value": _fmt2(avg_clr) if avg_clr is not None else "—", "tone": "card-green"},
        ],
        "chart": {
            "type": "line",
            "title": "Fat & SNF Quality Trend",
            "subtitle": f"Date-wise average Fat% and SNF% ({start_date} to {end_date})",
            "labels": [_iso(tr["test_date"]) for tr in trend_rows],
            "datasets": [
                {
                    "label": "Avg Fat (%)",
                    "data": [float(_q2(tr["avg_fat"])) for tr in trend_rows],
                    "borderColor": "#d97706",
                    "backgroundColor": "rgba(217, 119, 6, 0.15)",
                    "tension": 0.25,
                },
                {
                    "label": "Avg SNF (%)",
                    "data": [float(_q2(tr["avg_snf"])) for tr in trend_rows],
                    "borderColor": "#0d9488",
                    "backgroundColor": "rgba(13, 148, 136, 0.15)",
                    "tension": 0.25,
                },
            ],
        },
        "meta_notes": [
            "Quality history reflects recorded lab readings (Digital Analyzer and Manual Lactometer) without altering past records.",
        ],
        "sections": [
            {
                "id": "quality_farmer_summary",
                "title": "Farmer-wise Quality Averages",
                "subtitle": "Average, minimum, and maximum Fat% and SNF% per farmer",
                "columns": [
                    "Farmer ID",
                    "Farmer Name",
                    "Tests",
                    "Avg Fat",
                    "Fat Range",
                    "Avg SNF",
                    "SNF Range",
                    "Latest Test",
                ],
                "rows": farmer_table,
                "totals_row": [
                    "Overall",
                    f"{len(farmer_table)} farmer(s)",
                    str(total_tests),
                    f"{_fmt2(avg_fat)}%",
                    "",
                    f"{_fmt2(avg_snf)}%",
                    "",
                    "",
                ] if farmer_table else None,
                "empty_message": "No quality tests found in the selected period.",
            },
            {
                "id": "quality_trend_table",
                "title": "Date-wise Quality Trends",
                "subtitle": "Daily average Fat%, SNF%, and CLR across tested samples",
                "columns": ["Test Date", "Tests", "Avg Fat (%)", "Avg SNF (%)", "Avg CLR"],
                "rows": trend_table,
                "totals_row": [
                    f"Total ({len(trend_table)} days)",
                    str(total_tests),
                    f"{_fmt2(avg_fat)}%",
                    f"{_fmt2(avg_snf)}%",
                    f"{_fmt2(avg_clr)}" if avg_clr is not None else "—",
                ] if trend_table else None,
                "empty_message": "No quality trends available for this period.",
            },
            {
                "id": "quality_history_table",
                "title": "Detailed Quality Testing History",
                "subtitle": "Individual recorded quality tests ordered newest first",
                "columns": ["Tested At", "Farmer", "Method", "Fat (%)", "SNF (%)", "CLR"],
                "rows": history_table,
                "totals_row": None,
                "empty_message": "No quality test records found in this period.",
            },
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Public Entry Point
# ─────────────────────────────────────────────────────────────────────────────

_BUILDERS = {
    "daily_collection": _build_daily_collection_report,
    "weekly_collection": _build_weekly_collection_report,
    "monthly_collection": _build_monthly_collection_report,
    "custom_collection": _build_custom_collection_report,
    "farmer_collection": _build_farmer_collection_statement,
    "farmer_payment": _build_farmer_payment_statement,
    "payment_summary": _build_payment_summary_report,
    "outstanding_dues": _build_outstanding_dues_report,
    "quality_analysis": _build_quality_analysis_report,
}


def build_report(cooperative_id, report_type, start_date, end_date, farmer_id=None):
    """
    Build a complete, tenant-isolated report dictionary for any of the 9 categories.
    """
    if report_type not in _BUILDERS:
        raise ValueError(f"Unsupported report category: {report_type}")

    farmer_obj = None
    if farmer_id is not None:
        farmer_obj = coredb.get_farmer(cooperative_id, farmer_id)
        if not farmer_obj:
            raise ValueError("Selected farmer was not found in your cooperative.")

    payload = _BUILDERS[report_type](cooperative_id, start_date, end_date, farmer_id, farmer_obj)
    payload["report_type"] = report_type
    payload["period_start"] = start_date
    payload["period_end"] = end_date
    payload["farmer"] = (
        {
            "id": farmer_obj["id"],
            "farmer_code": farmer_obj["farmer_code"],
            "full_name": farmer_obj["full_name"],
            "phone": farmer_obj["phone"],
            "address": farmer_obj["address"],
        }
        if farmer_obj
        else None
    )
    return payload

