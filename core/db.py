"""
DairyTrack – Raw SQL database helpers.

Rules:
  - ALL queries use %s parameterised placeholders (MySQLdb style).
  - ALL business queries include cooperative_id to enforce tenant isolation.
  - NEVER use Django ORM for business tables.
  - Use django.db.connection so Django manages the connection pool.
"""

import random
import time
from decimal import Decimal, ROUND_HALF_UP

from django.db import IntegrityError, OperationalError, connection, transaction
from django.utils import timezone
from core.calculations import (
    allocate_payment_fifo,
    calculate_rate_per_litre,
    calculate_total_amount,
)


_TRANSIENT_DB_ERR_CODES = {
    1205,  # MySQL lock wait timeout
    1213,  # MySQL deadlock
}


def _db_error_code(exc):
    args = getattr(exc, "args", ())
    if args and isinstance(args[0], int):
        return args[0]
    return None


def _is_transient_db_error(exc):
    return isinstance(exc, OperationalError) and _db_error_code(exc) in _TRANSIENT_DB_ERR_CODES


def _is_duplicate_key_error(exc, key_fragment):
    if not isinstance(exc, IntegrityError):
        return False
    code = _db_error_code(exc)
    msg = str(exc)
    return code == 1062 and key_fragment in msg


def _backoff_sleep(attempt):
    # Bounded exponential backoff with small jitter (seconds)
    time.sleep(min(0.4, 0.03 * (2 ** attempt)) + random.uniform(0.0, 0.02))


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
# Authentication Users (auth_user — Raw Parameterised SQL)
# ─────────────────────────────────────────────────────────────────────────────

def auth_user_exists(identifier):
    cleaned = identifier.strip().lower()
    with connection.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM auth_user WHERE LOWER(email) = %s OR LOWER(username) = %s LIMIT 1",
            [cleaned, cleaned],
        )
        return cur.fetchone() is not None


def create_auth_user(email, password_hash, first_name):
    normalized_email = email.strip().lower()
    now = timezone.now()
    with connection.cursor() as cur:
        cur.execute(
            """
            INSERT INTO auth_user
                (password, last_login, is_superuser, username, first_name,
                 last_name, email, is_staff, is_active, date_joined)
            VALUES (%s, NULL, 0, %s, %s, '', %s, 0, 1, %s)
            """,
            [password_hash, normalized_email, first_name, normalized_email, now],
        )
        return cur.lastrowid


def get_auth_user_by_username(identifier):
    cleaned = identifier.strip().lower()
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT id, password, last_login, is_superuser, username,
                   first_name, last_name, email, is_staff, is_active, date_joined
            FROM auth_user
            WHERE LOWER(email) = %s OR LOWER(username) = %s
            LIMIT 1
            """,
            [cleaned, cleaned],
        )
        return _fetchone_dict(cur)


def get_auth_user_by_id(user_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT id, password, last_login, is_superuser, username,
                   first_name, last_name, email, is_staff, is_active, date_joined
            FROM auth_user
            WHERE id = %s
            LIMIT 1
            """,
            [user_id],
        )
        return _fetchone_dict(cur)


def update_auth_user_last_login(user_id):
    with connection.cursor() as cur:
        cur.execute(
            "UPDATE auth_user SET last_login = %s WHERE id = %s",
            [timezone.now(), user_id],
        )


def create_password_reset_token(auth_user_id, token_hash, expires_at, purpose="password_reset"):
    now = timezone.now()
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(
                "UPDATE password_reset_tokens SET used_at = %s "
                "WHERE auth_user_id = %s AND purpose = %s AND used_at IS NULL",
                [now, auth_user_id, purpose],
            )
            cur.execute(
                """
                INSERT INTO password_reset_tokens (auth_user_id, token_hash, purpose, expires_at, created_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                [auth_user_id, token_hash, purpose, expires_at, now],
            )
            return cur.lastrowid


def get_valid_password_reset_token(token_hash, purpose="password_reset"):
    now = timezone.now()
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT id, auth_user_id, purpose, expires_at, used_at
            FROM password_reset_tokens
            WHERE token_hash = %s AND purpose = %s AND used_at IS NULL AND expires_at > %s
            LIMIT 1
            """,
            [token_hash, purpose, now],
        )
        return _fetchone_dict(cur)


def complete_password_reset(token_id, auth_user_id, new_password_hash):
    now = timezone.now()
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(
                "UPDATE auth_user SET password = %s WHERE id = %s",
                [new_password_hash, auth_user_id],
            )
            cur.execute(
                "UPDATE password_reset_tokens SET used_at = %s "
                "WHERE auth_user_id = %s AND purpose = 'password_reset' AND used_at IS NULL",
                [now, auth_user_id],
            )
            return cur.rowcount


def invalidate_admin_transfer_tokens(auth_user_id):
    with connection.cursor() as cur:
        cur.execute(
            "UPDATE password_reset_tokens SET used_at = %s "
            "WHERE auth_user_id = %s AND purpose = 'admin_transfer' AND used_at IS NULL",
            [timezone.now(), auth_user_id],
        )
        return cur.rowcount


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


def get_administrator_profile(auth_user_id):
    """Return full administrator and cooperative registration details for My Profile."""
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                a.id AS admin_id,
                a.full_name,
                a.is_active,
                a.created_at AS admin_created_at,
                c.id AS cooperative_id,
                c.name AS cooperative_name,
                c.contact_number,
                c.address AS cooperative_address,
                c.status AS cooperative_status,
                c.created_at AS cooperative_created_at
            FROM administrator_accounts a
            JOIN cooperatives c ON c.id = a.cooperative_id
            WHERE a.auth_user_id = %s AND a.is_active = 1
            """,
            [auth_user_id],
        )
        return _fetchone_dict(cur)


def get_previous_administrators(cooperative_id):
    """Return deactivated (historical) administrators for a cooperative."""
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                a.id AS admin_id,
                a.full_name,
                a.created_at AS admin_created_at,
                a.updated_at AS deactivated_at,
                u.email,
                u.username,
                u.last_login,
                u.date_joined
            FROM administrator_accounts a
            JOIN auth_user u ON u.id = a.auth_user_id
            WHERE a.cooperative_id = %s AND a.is_active = 0
            ORDER BY a.updated_at DESC, a.id DESC
            """,
            [cooperative_id],
        )
        return _fetchall_dict(cur)


def complete_admin_transfer(token_id, old_auth_user_id, new_full_name, new_email, new_password_hash):
    """Atomically deactivate the current admin and create the new active admin."""
    now = timezone.now()
    normalized_email = new_email.strip().lower()
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(
                """
                SELECT id, auth_user_id
                FROM password_reset_tokens
                WHERE id = %s AND auth_user_id = %s AND purpose = 'admin_transfer'
                  AND used_at IS NULL AND expires_at > %s
                FOR UPDATE
                """,
                [token_id, old_auth_user_id, now],
            )
            if not cur.fetchone():
                raise ValueError("This transfer link is invalid or has expired.")

            cur.execute(
                "SELECT id, cooperative_id FROM administrator_accounts "
                "WHERE auth_user_id = %s AND is_active = 1 FOR UPDATE",
                [old_auth_user_id],
            )
            old_admin = _fetchone_dict(cur)
            if not old_admin:
                raise ValueError("The current administrator account is no longer active.")

            cur.execute(
                "SELECT 1 FROM auth_user WHERE LOWER(email) = %s OR LOWER(username) = %s LIMIT 1",
                [normalized_email, normalized_email],
            )
            if cur.fetchone():
                raise ValueError("This email is already registered.")

            # Invalidate all open reset/transfer tokens for the outgoing admin
            cur.execute(
                "UPDATE password_reset_tokens SET used_at = %s WHERE auth_user_id = %s AND used_at IS NULL",
                [now, old_auth_user_id],
            )
            # Deactivate outgoing admin (preserves row & all historical FK references)
            cur.execute(
                "UPDATE administrator_accounts SET is_active = 0, updated_at = %s "
                "WHERE id = %s AND cooperative_id = %s AND is_active = 1",
                [now, old_admin["id"], old_admin["cooperative_id"]],
            )
            cur.execute(
                "UPDATE auth_user SET is_active = 0 WHERE id = %s",
                [old_auth_user_id],
            )
            # Create incoming admin for the same cooperative
            new_auth_user_id = create_auth_user(normalized_email, new_password_hash, new_full_name)
            new_admin_id = create_admin_account(old_admin["cooperative_id"], new_auth_user_id, new_full_name)
            return new_admin_id, new_auth_user_id


# ─────────────────────────────────────────────────────────────────────────────
# Farmers
# ─────────────────────────────────────────────────────────────────────────────

def _next_farmer_code(cooperative_id, cur, offset=0):
    cur.execute(
        """
        SELECT COALESCE(MAX(CAST(SUBSTRING(farmer_code, 3) AS UNSIGNED)), 0)
        FROM farmers
        WHERE cooperative_id = %s
          AND farmer_code REGEXP '^F-[0-9]+$'
        """,
        [cooperative_id],
    )
    max_num = int(cur.fetchone()[0] or 0)
    return "F-{:03d}".format(max_num + 1 + offset)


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


def farmer_phone_exists(cooperative_id, phone, exclude_farmer_id=None, cur=None):
    """Return True if another farmer in the same cooperative already uses this phone number."""
    cleaned = phone.strip()
    sql = "SELECT 1 FROM farmers WHERE cooperative_id = %s AND phone = %s"
    params = [cooperative_id, cleaned]
    if exclude_farmer_id is not None:
        sql += " AND id != %s"
        params.append(exclude_farmer_id)
    sql += " LIMIT 1"
    if cur is not None:
        cur.execute(sql, params)
        return cur.fetchone() is not None
    with connection.cursor() as local_cur:
        local_cur.execute(sql, params)
        return local_cur.fetchone() is not None


def create_farmer(cooperative_id, full_name, phone, address, admin_id, max_attempts=5):
    cleaned_phone = phone.strip()
    for attempt in range(max_attempts):
        try:
            with transaction.atomic():
                with connection.cursor() as cur:
                    # Serialize per-cooperative code generation even when farmers table is empty
                    cur.execute(
                        "SELECT id FROM cooperatives WHERE id = %s FOR UPDATE",
                        [cooperative_id],
                    )
                    if farmer_phone_exists(cooperative_id, cleaned_phone, cur=cur):
                        raise ValueError("A farmer with this phone number is already registered.")
                    code = _next_farmer_code(cooperative_id, cur)
                    cur.execute(
                        """
                        INSERT INTO farmers (cooperative_id, farmer_code, full_name, phone, address, created_by)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        [cooperative_id, code, full_name, cleaned_phone, address, admin_id],
                    )
                    return cur.lastrowid, code
        except IntegrityError as exc:
            if _is_duplicate_key_error(exc, "uq_farmer_code") and attempt < max_attempts - 1:
                _backoff_sleep(attempt)
                continue
            raise
        except OperationalError as exc:
            if _is_transient_db_error(exc) and attempt < max_attempts - 1:
                _backoff_sleep(attempt)
                continue
            raise
    raise RuntimeError("Could not generate a unique farmer code after concurrent retries.")


def update_farmer(cooperative_id, farmer_id, full_name, phone, address):
    cleaned_phone = phone.strip()
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(
                "SELECT id FROM cooperatives WHERE id = %s FOR UPDATE",
                [cooperative_id],
            )
            if farmer_phone_exists(cooperative_id, cleaned_phone, exclude_farmer_id=farmer_id, cur=cur):
                raise ValueError("A farmer with this phone number is already registered.")
            cur.execute(
                """
                UPDATE farmers
                SET full_name = %s, phone = %s, address = %s
                WHERE cooperative_id = %s AND id = %s
                """,
                [full_name, cleaned_phone, address, cooperative_id, farmer_id],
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


def backfill_unpriced_collections_for_farmer(
    cooperative_id, farmer_id, quality_test_id, entry_method, fat, snf, clr, active_rate
):
    """
    Fill quality snapshot (and rate/total when an active rate exists) ONLY on
    earlier unpriced collections for this farmer that have no quality test and
    no total amount yet. Never overwrites already-priced or paid records.
    """
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(
                """
                SELECT id, quantity
                FROM milk_collections
                WHERE cooperative_id = %s
                  AND farmer_id = %s
                  AND quality_test_id IS NULL
                  AND total_amount IS NULL
                FOR UPDATE
                """,
                [cooperative_id, farmer_id],
            )
            rows = _fetchall_dict(cur)
            if not rows:
                return 0

            rate_id = fat_ur = snf_ur = rate_pl = None
            if active_rate:
                rate_id = active_rate["id"]
                fat_ur = Decimal(str(active_rate["fat_unit_rate"]))
                snf_ur = Decimal(str(active_rate["snf_unit_rate"]))
                rate_pl = calculate_rate_per_litre(fat, snf, fat_ur, snf_ur)

            updated = 0
            for row in rows:
                total_amt = (
                    calculate_total_amount(rate_pl, row["quantity"])
                    if rate_pl is not None else None
                )
                cur.execute(
                    """
                    UPDATE milk_collections
                    SET quality_test_id = %s,
                        entry_method    = %s,
                        applied_fat     = %s,
                        applied_snf     = %s,
                        applied_clr     = %s,
                        rate_id         = %s,
                        fat_unit_rate   = %s,
                        snf_unit_rate   = %s,
                        rate_per_litre  = %s,
                        total_amount    = %s
                    WHERE id = %s
                      AND cooperative_id = %s
                      AND quality_test_id IS NULL
                      AND total_amount IS NULL
                    """,
                    [
                        quality_test_id,
                        entry_method,
                        fat,
                        snf,
                        clr,
                        rate_id,
                        fat_ur,
                        snf_ur,
                        rate_pl,
                        total_amt,
                        row["id"],
                        cooperative_id,
                    ],
                )
                updated += cur.rowcount
            return updated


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

def _next_collection_code(cooperative_id, cur, offset=0):
    cur.execute(
        """
        SELECT COALESCE(MAX(CAST(SUBSTRING(collection_code, 4) AS UNSIGNED)), 0)
        FROM milk_collections
        WHERE cooperative_id = %s
          AND collection_code REGEXP '^MC-[0-9]+$'
        """,
        [cooperative_id],
    )
    max_num = int(cur.fetchone()[0] or 0)
    return "MC-{:04d}".format(max_num + 1 + offset)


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
                      rate_per_litre, total_amount, admin_id, max_attempts=5):
    for attempt in range(max_attempts):
        try:
            with transaction.atomic():
                with connection.cursor() as cur:
                    # Serialize per-cooperative collection code generation
                    cur.execute(
                        "SELECT id FROM cooperatives WHERE id = %s FOR UPDATE",
                        [cooperative_id],
                    )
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
        except IntegrityError as exc:
            # Retry ONLY on collection_code collision; never retry duplicate farmer+date+session
            if _is_duplicate_key_error(exc, "uq_collection_code") and attempt < max_attempts - 1:
                _backoff_sleep(attempt)
                continue
            raise
        except OperationalError as exc:
            if _is_transient_db_error(exc) and attempt < max_attempts - 1:
                _backoff_sleep(attempt)
                continue
            raise
    raise RuntimeError("Could not generate a unique collection code after concurrent retries.")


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


def get_collection_paid_amount(collection_id, cooperative_id=None):
    """Return total allocated payment amount for a single milk collection."""
    with connection.cursor() as cur:
        if cooperative_id is not None:
            cur.execute(
                """
                SELECT COALESCE(SUM(pa.allocated_amount), 0)
                FROM payment_allocations pa
                JOIN milk_collections mc ON mc.id = pa.milk_collection_id
                WHERE pa.milk_collection_id = %s AND mc.cooperative_id = %s
                """,
                [collection_id, cooperative_id],
            )
        else:
            cur.execute(
                "SELECT COALESCE(SUM(allocated_amount), 0) FROM payment_allocations WHERE milk_collection_id = %s",
                [collection_id],
            )
        return cur.fetchone()[0]


# ─────────────────────────────────────────────────────────────────────────────
# Farmer Payments & Allocations
# ─────────────────────────────────────────────────────────────────────────────

def get_farmer_unpaid_collections(cooperative_id, farmer_id, period_start, period_end):
    """
    Return unpaid or partially-paid collections for a farmer in [period_start, period_end],
    ordered oldest first (collection_date ASC, Morning before Evening, id ASC).
    """
    with connection.cursor() as cur:
        cur.execute(
            """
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
                COALESCE(pa_sum.paid_amount, 0) AS paid_amount,
                (mc.total_amount - COALESCE(pa_sum.paid_amount, 0)) AS outstanding
            FROM milk_collections mc
            LEFT JOIN (
                SELECT milk_collection_id, SUM(allocated_amount) AS paid_amount
                FROM payment_allocations
                GROUP BY milk_collection_id
            ) pa_sum ON pa_sum.milk_collection_id = mc.id
            WHERE mc.cooperative_id = %s
              AND mc.farmer_id = %s
              AND mc.collection_date BETWEEN %s AND %s
              AND mc.total_amount IS NOT NULL
              AND (mc.total_amount - COALESCE(pa_sum.paid_amount, 0)) > 0
            ORDER BY mc.collection_date ASC,
                     CASE WHEN mc.session = 'Morning' THEN 0 ELSE 1 END ASC,
                     mc.id ASC
            """,
            [cooperative_id, farmer_id, period_start, period_end],
        )
        return _fetchall_dict(cur)


def record_farmer_payment(
    cooperative_id,
    farmer_id,
    payment_date,
    period_start,
    period_end,
    total_amount,
    payment_method,
    reference_number,
    notes,
    admin_id,
    max_attempts=4,
):
    """
    Atomically record a farmer payment and allocate it FIFO across unpaid collections
    in [period_start, period_end]. Retries the entire transaction on transient
    deadlocks / lock timeouts / write conflicts. Returns (payment_id, allocations_list).
    """
    amount_dec = Decimal(str(total_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount_dec <= Decimal("0.00"):
        raise ValueError("Payment amount must be greater than zero.")

    for attempt in range(max_attempts):
        try:
            with transaction.atomic():
                with connection.cursor() as cur:
                    # 1. Lock the farmer row first to serialize concurrent payments for this farmer
                    #    across overlapping periods and prevent lock-order deadlocks.
                    cur.execute(
                        """
                        SELECT id FROM farmers
                        WHERE cooperative_id = %s AND id = %s
                        FOR UPDATE
                        """,
                        [cooperative_id, farmer_id],
                    )
                    if cur.fetchone() is None:
                        raise ValueError("Invalid farmer selected.")

                    # 2. Lock the farmer's collections in deterministic ID order.
                    cur.execute(
                        """
                        SELECT id FROM milk_collections
                        WHERE cooperative_id = %s
                          AND farmer_id = %s
                          AND collection_date BETWEEN %s AND %s
                          AND total_amount IS NOT NULL
                        ORDER BY id ASC
                        FOR UPDATE
                        """,
                        [cooperative_id, farmer_id, period_start, period_end],
                    )

                    unpaid = get_farmer_unpaid_collections(
                        cooperative_id, farmer_id, period_start, period_end
                    )
                    if not unpaid:
                        raise ValueError("No unpaid collections found for this farmer in the selected period.")

                    allocations = allocate_payment_fifo(amount_dec, unpaid)

                    cur.execute(
                        """
                        INSERT INTO farmer_payments
                            (cooperative_id, farmer_id, payment_date, period_start, period_end,
                             total_amount, payment_method, reference_number, notes, recorded_by)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        [
                            cooperative_id,
                            farmer_id,
                            payment_date,
                            period_start,
                            period_end,
                            amount_dec,
                            payment_method,
                            reference_number or None,
                            notes or None,
                            admin_id,
                        ],
                    )
                    payment_id = cur.lastrowid

                    for collection_id, alloc_amount in allocations:
                        alloc_dec = Decimal(str(alloc_amount)).quantize(
                            Decimal("0.01"), rounding=ROUND_HALF_UP
                        )
                        # Enforce strict positivity in app logic alongside DB CHECK constraint
                        if alloc_dec <= Decimal("0.00"):
                            raise ValueError("Allocated amount must be greater than zero.")
                        cur.execute(
                            """
                            INSERT INTO payment_allocations
                                (payment_id, milk_collection_id, allocated_amount)
                            VALUES (%s, %s, %s)
                            """,
                            [payment_id, collection_id, alloc_dec],
                        )

                    return payment_id, allocations
        except OperationalError as exc:
            if _is_transient_db_error(exc) and attempt < max_attempts - 1:
                _backoff_sleep(attempt)
                continue
            if _is_transient_db_error(exc):
                raise RuntimeError(
                    "Payment could not be recorded due to concurrent database activity. Please try again."
                ) from exc
            raise


def get_payment_summary(cooperative_id, period_start, period_end):
    """
    Return per-farmer payable, paid, and outstanding totals for collections
    within [period_start, period_end].
    """
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                f.id AS farmer_id,
                f.farmer_code,
                f.full_name AS farmer_name,
                f.phone,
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
                SELECT milk_collection_id, SUM(allocated_amount) AS paid_amount
                FROM payment_allocations
                GROUP BY milk_collection_id
            ) pa_sum ON pa_sum.milk_collection_id = mc.id
            WHERE f.cooperative_id = %s
            GROUP BY f.id, f.farmer_code, f.full_name, f.phone
            ORDER BY outstanding DESC, f.full_name ASC
            """,
            [cooperative_id, period_start, period_end, cooperative_id],
        )
        return _fetchall_dict(cur)


def get_payment(cooperative_id, payment_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                fp.*,
                f.farmer_code,
                f.full_name AS farmer_name,
                f.phone AS farmer_phone,
                a.full_name AS recorded_by_name
            FROM farmer_payments fp
            JOIN farmers f ON f.id = fp.farmer_id
            JOIN administrator_accounts a ON a.id = fp.recorded_by
            WHERE fp.cooperative_id = %s AND fp.id = %s
            """,
            [cooperative_id, payment_id],
        )
        return _fetchone_dict(cur)


def get_payment_allocations(cooperative_id, payment_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                pa.id,
                pa.milk_collection_id,
                pa.allocated_amount,
                mc.collection_code,
                mc.collection_date,
                mc.session,
                mc.quantity,
                mc.rate_per_litre,
                mc.total_amount AS collection_total
            FROM payment_allocations pa
            JOIN milk_collections mc ON mc.id = pa.milk_collection_id
            WHERE pa.payment_id = %s AND mc.cooperative_id = %s
            ORDER BY mc.collection_date ASC,
                     CASE WHEN mc.session = 'Morning' THEN 0 ELSE 1 END ASC,
                     mc.id ASC
            """,
            [payment_id, cooperative_id],
        )
        return _fetchall_dict(cur)


def get_payment_history(cooperative_id, farmer_id=None, start_date=None, end_date=None):
    with connection.cursor() as cur:
        sql = """
            SELECT
                fp.*,
                f.farmer_code,
                f.full_name AS farmer_name,
                a.full_name AS recorded_by_name
            FROM farmer_payments fp
            JOIN farmers f ON f.id = fp.farmer_id
            JOIN administrator_accounts a ON a.id = fp.recorded_by
            WHERE fp.cooperative_id = %s
        """
        params = [cooperative_id]
        if farmer_id:
            sql += " AND fp.farmer_id = %s"
            params.append(farmer_id)
        if start_date:
            sql += " AND fp.payment_date >= %s"
            params.append(start_date)
        if end_date:
            sql += " AND fp.payment_date <= %s"
            params.append(end_date)
        sql += " ORDER BY fp.payment_date DESC, fp.id DESC"
        cur.execute(sql, params)
        return _fetchall_dict(cur)


def get_total_payments(cooperative_id, start_date=None, end_date=None):
    with connection.cursor() as cur:
        sql = "SELECT COALESCE(SUM(total_amount), 0) FROM farmer_payments WHERE cooperative_id = %s"
        params = [cooperative_id]
        if start_date and end_date:
            sql += " AND payment_date BETWEEN %s AND %s"
            params.extend([start_date, end_date])
        cur.execute(sql, params)
        return cur.fetchone()[0]


def get_total_outstanding(cooperative_id):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT COALESCE(SUM(COALESCE(mc.total_amount, 0) - COALESCE(pa_sum.paid_amount, 0)), 0)
            FROM milk_collections mc
            LEFT JOIN (
                SELECT milk_collection_id, SUM(allocated_amount) AS paid_amount
                FROM payment_allocations
                GROUP BY milk_collection_id
            ) pa_sum ON pa_sum.milk_collection_id = mc.id
            WHERE mc.cooperative_id = %s
              AND mc.total_amount IS NOT NULL
            """,
            [cooperative_id],
        )
        return cur.fetchone()[0]


def get_recent_payments(cooperative_id, limit=5):
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                fp.id,
                fp.payment_date,
                fp.period_start,
                fp.period_end,
                fp.total_amount,
                fp.payment_method,
                f.farmer_code,
                f.full_name AS farmer_name
            FROM farmer_payments fp
            JOIN farmers f ON f.id = fp.farmer_id
            WHERE fp.cooperative_id = %s
            ORDER BY fp.payment_date DESC, fp.id DESC
            LIMIT %s
            """,
            [cooperative_id, limit],
        )
        return _fetchall_dict(cur)


