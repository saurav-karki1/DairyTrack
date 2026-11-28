"""
DairyTrack – Raw SQL database helpers.

Rules:
  - ALL queries use %s parameterised placeholders (MySQLdb style).
  - ALL business queries include cooperative_id to enforce tenant isolation.
  - NEVER use Django ORM for business tables.
  - Use django.db.connection so Django manages the connection pool.
"""

from django.db import connection


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _fetchall_dict(cursor):
    """Return all rows as a list of dicts."""
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _fetchone_dict(cursor):
    """Return one row as a dict or None."""
    columns = [col[0] for col in cursor.description]
    row = cursor.fetchone()
    return dict(zip(columns, row)) if row else None


# ─────────────────────────────────────────────────────────────────────────────
# Cooperatives
# ─────────────────────────────────────────────────────────────────────────────

def create_cooperative(name, contact_number, address):
    with connection.cursor() as cur:
        cur.execute(
            """
            INSERT INTO cooperatives (name, contact_number, address, status)
            VALUES (%s, %s, %s, 'active')
            """,
            [name, contact_number, address],
        )
        return cur.lastrowid


def get_cooperative(cooperative_id):
    with connection.cursor() as cur:
        cur.execute(
            "SELECT * FROM cooperatives WHERE id = %s",
            [cooperative_id],
        )
        return _fetchone_dict(cur)


# ─────────────────────────────────────────────────────────────────────────────
# Administrator Accounts
# ─────────────────────────────────────────────────────────────────────────────

def create_admin_account(cooperative_id, auth_user_id, full_name):
    with connection.cursor() as cur:
        cur.execute(
            """
            INSERT INTO administrator_accounts (cooperative_id, auth_user_id, full_name)
            VALUES (%s, %s, %s)
            """,
            [cooperative_id, auth_user_id, full_name],
        )
        return cur.lastrowid


def get_admin_by_auth_user(auth_user_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT a.*, c.name AS cooperative_name
            FROM administrator_accounts a
            JOIN cooperatives c ON c.id = a.cooperative_id
            WHERE a.auth_user_id = %s AND a.is_active = 1
            """,
            [auth_user_id],
        )
        return _fetchone_dict(cur)


# ─────────────────────────────────────────────────────────────────────────────
# Farmers
# ─────────────────────────────────────────────────────────────────────────────

def _next_farmer_code(cooperative_id, cur):
    cur.execute(
        "SELECT COUNT(*) FROM farmers WHERE cooperative_id = %s",
        [cooperative_id],
    )
    count = cur.fetchone()[0]
    return "F-{:03d}".format(count + 1)


def list_farmers(cooperative_id, search=None):
    with connection.cursor() as cur:
        if search:
            like = f"%{search}%"
            cur.execute(
                """
                SELECT id, farmer_code, full_name, phone, address
                FROM farmers
                WHERE cooperative_id = %s
                  AND (full_name LIKE %s OR phone LIKE %s)
                ORDER BY farmer_code
                """,
                [cooperative_id, like, like],
            )
        else:
            cur.execute(
                """
                SELECT id, farmer_code, full_name, phone, address
                FROM farmers
                WHERE cooperative_id = %s
                ORDER BY farmer_code
                """,
                [cooperative_id],
            )
        return _fetchall_dict(cur)


def get_farmer(cooperative_id, farmer_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT id, farmer_code, full_name, phone, address
            FROM farmers
            WHERE cooperative_id = %s AND id = %s
            """,
            [cooperative_id, farmer_id],
        )
        return _fetchone_dict(cur)


def create_farmer(cooperative_id, full_name, phone, address, admin_id):
    with connection.cursor() as cur:
        code = _next_farmer_code(cooperative_id, cur)
        cur.execute(
            """
            INSERT INTO farmers (cooperative_id, farmer_code, full_name, phone, address, created_by)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            [cooperative_id, code, full_name, phone, address, admin_id],
        )
        return cur.lastrowid, code


def update_farmer(cooperative_id, farmer_id, full_name, phone, address):
    with connection.cursor() as cur:
        cur.execute(
            """
            UPDATE farmers
            SET full_name = %s, phone = %s, address = %s
            WHERE cooperative_id = %s AND id = %s
            """,
            [full_name, phone, address, cooperative_id, farmer_id],
        )
        return cur.rowcount


def delete_farmer(cooperative_id, farmer_id):
    with connection.cursor() as cur:
        cur.execute(
            "DELETE FROM farmers WHERE cooperative_id = %s AND id = %s",
            [cooperative_id, farmer_id],
        )
        return cur.rowcount


def count_farmers(cooperative_id):
    with connection.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM farmers WHERE cooperative_id = %s",
            [cooperative_id],
        )
        return cur.fetchone()[0]


# ─────────────────────────────────────────────────────────────────────────────
# Milk Rates
# ─────────────────────────────────────────────────────────────────────────────

def get_active_rate(cooperative_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT * FROM milk_rates
            WHERE cooperative_id = %s AND is_active = 1
            ORDER BY effective_from DESC
            LIMIT 1
            """,
            [cooperative_id],
        )
        return _fetchone_dict(cur)


def list_rates(cooperative_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT r.*, a.full_name AS created_by_name
            FROM milk_rates r
            JOIN administrator_accounts a ON a.id = r.created_by
            WHERE r.cooperative_id = %s
            ORDER BY r.effective_from DESC
            """,
            [cooperative_id],
        )
        return _fetchall_dict(cur)


def set_rate(cooperative_id, fat_unit_rate, snf_unit_rate, effective_from, admin_id):
    """Deactivate all existing rates, then insert a new active one."""
    with connection.cursor() as cur:
        cur.execute(
            "UPDATE milk_rates SET is_active = 0 WHERE cooperative_id = %s",
            [cooperative_id],
        )
        cur.execute(
            """
            INSERT INTO milk_rates
                (cooperative_id, fat_unit_rate, snf_unit_rate, effective_from, is_active, created_by)
            VALUES (%s, %s, %s, %s, 1, %s)
            """,
            [cooperative_id, fat_unit_rate, snf_unit_rate, effective_from, admin_id],
        )
        return cur.lastrowid


# ─────────────────────────────────────────────────────────────────────────────
# Milk Quality Tests
# ─────────────────────────────────────────────────────────────────────────────

def list_quality_tests(cooperative_id, farmer_id=None):
    with connection.cursor() as cur:
        if farmer_id:
            cur.execute(
                """
                SELECT t.*, f.full_name AS farmer_name, f.farmer_code
                FROM milk_quality_tests t
                JOIN farmers f ON f.id = t.farmer_id
                WHERE t.cooperative_id = %s AND t.farmer_id = %s
                ORDER BY t.tested_at DESC
                """,
                [cooperative_id, farmer_id],
            )
        else:
            cur.execute(
                """
                SELECT t.*, f.full_name AS farmer_name, f.farmer_code
                FROM milk_quality_tests t
                JOIN farmers f ON f.id = t.farmer_id
                WHERE t.cooperative_id = %s
                ORDER BY t.tested_at DESC
                """,
                [cooperative_id],
            )
        return _fetchall_dict(cur)


def get_quality_test(cooperative_id, test_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT t.*, f.full_name AS farmer_name, f.farmer_code
            FROM milk_quality_tests t
            JOIN farmers f ON f.id = t.farmer_id
            WHERE t.cooperative_id = %s AND t.id = %s
            """,
            [cooperative_id, test_id],
        )
        return _fetchone_dict(cur)


def create_quality_test(cooperative_id, farmer_id, tested_at, entry_method,
                        fat, snf, clr, admin_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            INSERT INTO milk_quality_tests
                (cooperative_id, farmer_id, tested_at, entry_method, fat, snf, clr, recorded_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [cooperative_id, farmer_id, tested_at, entry_method, fat, snf, clr, admin_id],
        )
        return cur.lastrowid


def delete_quality_test(cooperative_id, test_id):
    with connection.cursor() as cur:
        cur.execute(
            "DELETE FROM milk_quality_tests WHERE cooperative_id = %s AND id = %s",
            [cooperative_id, test_id],
        )
        return cur.rowcount


def get_latest_test_for_farmer(cooperative_id, farmer_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT * FROM milk_quality_tests
            WHERE cooperative_id = %s AND farmer_id = %s
            ORDER BY tested_at DESC
            LIMIT 1
            """,
            [cooperative_id, farmer_id],
        )
        return _fetchone_dict(cur)


# ─────────────────────────────────────────────────────────────────────────────
# Milk Collections
# ─────────────────────────────────────────────────────────────────────────────

def _next_collection_code(cooperative_id, cur):
    cur.execute(
        "SELECT COUNT(*) FROM milk_collections WHERE cooperative_id = %s",
        [cooperative_id],
    )
    count = cur.fetchone()[0]
    return "MC-{:04d}".format(count + 1)


def list_collections(cooperative_id, date_filter=None, session_filter=None, search=None):
    with connection.cursor() as cur:
        sql = """
            SELECT mc.*, f.full_name AS farmer_name, f.farmer_code
            FROM milk_collections mc
            JOIN farmers f ON f.id = mc.farmer_id
            WHERE mc.cooperative_id = %s
        """
        params = [cooperative_id]
        if date_filter:
            sql += " AND mc.collection_date = %s"
            params.append(date_filter)
        if session_filter:
            sql += " AND mc.session = %s"
            params.append(session_filter)
        if search:
            sql += " AND f.full_name LIKE %s"
            params.append(f"%{search}%")
        sql += " ORDER BY mc.collection_date DESC, mc.session, f.full_name"
        cur.execute(sql, params)
        return _fetchall_dict(cur)


def get_collection(cooperative_id, collection_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT mc.*, f.full_name AS farmer_name, f.farmer_code
            FROM milk_collections mc
            JOIN farmers f ON f.id = mc.farmer_id
            WHERE mc.cooperative_id = %s AND mc.id = %s
            """,
            [cooperative_id, collection_id],
        )
        return _fetchone_dict(cur)


def today_summary(cooperative_id, today):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                COALESCE(SUM(quantity), 0) AS total,
                COALESCE(SUM(CASE WHEN session='Morning' THEN quantity ELSE 0 END), 0) AS morning,
                COALESCE(SUM(CASE WHEN session='Evening' THEN quantity ELSE 0 END), 0) AS evening
            FROM milk_collections
            WHERE cooperative_id = %s AND collection_date = %s
            """,
            [cooperative_id, today],
        )
        row = cur.fetchone()
        return {"total": row[0], "morning": row[1], "evening": row[2]}


def create_collection(cooperative_id, farmer_id, collection_date, session,
                      quantity, quality_test_id, entry_method,
                      applied_fat, applied_snf, applied_clr,
                      rate_id, fat_unit_rate, snf_unit_rate,
                      rate_per_litre, total_amount, admin_id):
    with connection.cursor() as cur:
        code = _next_collection_code(cooperative_id, cur)
        cur.execute(
            """
            INSERT INTO milk_collections
                (cooperative_id, collection_code, farmer_id, collection_date, session,
                 quantity, quality_test_id, entry_method, applied_fat, applied_snf, applied_clr,
                 rate_id, fat_unit_rate, snf_unit_rate, rate_per_litre, total_amount, recorded_by)
            VALUES (%s,%s,%s,%s,%s, %s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s,%s)
            """,
            [cooperative_id, code, farmer_id, collection_date, session,
             quantity, quality_test_id, entry_method, applied_fat, applied_snf, applied_clr,
             rate_id, fat_unit_rate, snf_unit_rate, rate_per_litre, total_amount, admin_id],
        )
        return cur.lastrowid, code


def update_collection(cooperative_id, collection_id, farmer_id, collection_date,
                      session, quantity, quality_test_id, entry_method,
                      applied_fat, applied_snf, applied_clr,
                      rate_id, fat_unit_rate, snf_unit_rate,
                      rate_per_litre, total_amount):
    with connection.cursor() as cur:
        cur.execute(
            """
            UPDATE milk_collections SET
                farmer_id=%s, collection_date=%s, session=%s, quantity=%s,
                quality_test_id=%s, entry_method=%s,
                applied_fat=%s, applied_snf=%s, applied_clr=%s,
                rate_id=%s, fat_unit_rate=%s, snf_unit_rate=%s,
                rate_per_litre=%s, total_amount=%s
            WHERE cooperative_id=%s AND id=%s
            """,
            [farmer_id, collection_date, session, quantity,
             quality_test_id, entry_method,
             applied_fat, applied_snf, applied_clr,
             rate_id, fat_unit_rate, snf_unit_rate,
             rate_per_litre, total_amount,
             cooperative_id, collection_id],
        )
        return cur.rowcount


def delete_collection(cooperative_id, collection_id):
    with connection.cursor() as cur:
        cur.execute(
            "DELETE FROM milk_collections WHERE cooperative_id = %s AND id = %s",
            [cooperative_id, collection_id],
        )
        return cur.rowcount

