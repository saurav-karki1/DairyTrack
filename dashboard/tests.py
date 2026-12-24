"""
DairyTrack automated backend and MySQL integration tests.

Tests cover:
  - Task 1: Future-date restrictions and Asia/Kathmandu local-date handling
            in Daily Milk Collection and Farmer Payment Management.
"""

import datetime
import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.db import NotSupportedError, OperationalError, connection, connections
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase
from django.utils import timezone

from core import db as coredb


_SCHEMA_DDL = [
    """CREATE TABLE IF NOT EXISTS cooperatives (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        name           VARCHAR(255)  NOT NULL,
        contact_number VARCHAR(20)   NOT NULL,
        address        TEXT          NOT NULL,
        status         ENUM('active','inactive') NOT NULL DEFAULT 'active',
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS administrator_accounts (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id INT UNSIGNED  NOT NULL,
        auth_user_id   INT           NOT NULL,
        full_name      VARCHAR(255)  NOT NULL,
        is_active      TINYINT(1)    NOT NULL DEFAULT 1,
        active_coop_id INT UNSIGNED GENERATED ALWAYS AS (IF(is_active = 1, cooperative_id, NULL)) STORED,
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_admin_coop      (cooperative_id),
        UNIQUE KEY uq_active_coop (active_coop_id),
        UNIQUE KEY uq_auth_user   (auth_user_id),
        CONSTRAINT fk_admin_coop FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS farmers (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id INT UNSIGNED  NOT NULL,
        farmer_code    VARCHAR(20)   NOT NULL,
        full_name      VARCHAR(255)  NOT NULL,
        phone          VARCHAR(20)   NOT NULL,
        address        TEXT          NOT NULL,
        created_by     INT UNSIGNED  NOT NULL,
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_farmer_code (cooperative_id, farmer_code),
        CONSTRAINT fk_farmer_coop  FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id),
        CONSTRAINT fk_farmer_admin FOREIGN KEY (created_by) REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS milk_rates (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id INT UNSIGNED  NOT NULL,
        fat_unit_rate  DECIMAL(10,2) NOT NULL,
        snf_unit_rate  DECIMAL(10,2) NOT NULL,
        effective_from DATE          NOT NULL,
        is_active      TINYINT(1)    NOT NULL DEFAULT 1,
        created_by     INT UNSIGNED  NOT NULL,
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_rate_coop  FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id),
        CONSTRAINT fk_rate_admin FOREIGN KEY (created_by) REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS milk_quality_tests (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id INT UNSIGNED  NOT NULL,
        farmer_id      INT UNSIGNED  NOT NULL,
        tested_at      DATETIME      NOT NULL,
        entry_method   ENUM('DIRECT_SNF','LACTO_CALC') NOT NULL,
        fat            DECIMAL(5,2)  NOT NULL,
        snf            DECIMAL(5,2)  NOT NULL,
        clr            DECIMAL(5,2)  NULL,
        recorded_by    INT UNSIGNED  NOT NULL,
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_test_farmer_date (cooperative_id, farmer_id, tested_at),
        CONSTRAINT fk_test_coop   FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id),
        CONSTRAINT fk_test_farmer FOREIGN KEY (farmer_id)      REFERENCES farmers (id),
        CONSTRAINT fk_test_admin  FOREIGN KEY (recorded_by)    REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS milk_collections (
        id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id   INT UNSIGNED  NOT NULL,
        collection_code  VARCHAR(20)   NOT NULL,
        farmer_id        INT UNSIGNED  NOT NULL,
        collection_date  DATE          NOT NULL,
        session          ENUM('Morning','Evening') NOT NULL,
        quantity         DECIMAL(10,2) NOT NULL,
        quality_test_id  INT UNSIGNED  NULL,
        entry_method     ENUM('DIRECT_SNF','LACTO_CALC','MANUAL') NOT NULL DEFAULT 'MANUAL',
        applied_fat      DECIMAL(5,2)  NULL,
        applied_snf      DECIMAL(5,2)  NULL,
        applied_clr      DECIMAL(5,2)  NULL,
        rate_id          INT UNSIGNED  NULL,
        fat_unit_rate    DECIMAL(10,2) NULL,
        snf_unit_rate    DECIMAL(10,2) NULL,
        rate_per_litre   DECIMAL(10,2) NULL,
        total_amount     DECIMAL(10,2) NULL,
        recorded_by      INT UNSIGNED  NOT NULL,
        created_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_collection_code (cooperative_id, collection_code),
        UNIQUE KEY uq_farmer_session  (cooperative_id, farmer_id, collection_date, session),
        CONSTRAINT fk_col_coop   FOREIGN KEY (cooperative_id)  REFERENCES cooperatives (id),
        CONSTRAINT fk_col_farmer FOREIGN KEY (farmer_id)       REFERENCES farmers (id),
        CONSTRAINT fk_col_test   FOREIGN KEY (quality_test_id) REFERENCES milk_quality_tests (id),
        CONSTRAINT fk_col_rate   FOREIGN KEY (rate_id)         REFERENCES milk_rates (id),
        CONSTRAINT fk_col_admin  FOREIGN KEY (recorded_by)     REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS farmer_payments (
        id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id      INT UNSIGNED    NOT NULL,
        farmer_id           INT UNSIGNED    NOT NULL,
        payment_date        DATE            NOT NULL,
        period_start        DATE            NOT NULL,
        period_end          DATE            NOT NULL,
        total_amount        DECIMAL(10,2)   NOT NULL,
        payment_method      ENUM('Cash','Bank Transfer','Cheque','Mobile Payment') NOT NULL DEFAULT 'Cash',
        reference_number    VARCHAR(100)    NULL,
        notes               TEXT            NULL,
        recorded_by         INT UNSIGNED    NOT NULL,
        created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_pay_coop_farmer  (cooperative_id, farmer_id),
        INDEX idx_pay_coop_date    (cooperative_id, payment_date),
        INDEX idx_pay_period       (cooperative_id, period_start, period_end),
        CONSTRAINT fk_pay_coop   FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id),
        CONSTRAINT fk_pay_farmer FOREIGN KEY (farmer_id)      REFERENCES farmers (id),
        CONSTRAINT fk_pay_admin  FOREIGN KEY (recorded_by)    REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS payment_allocations (
        id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        payment_id          INT UNSIGNED    NOT NULL,
        milk_collection_id  INT UNSIGNED    NOT NULL,
        allocated_amount    DECIMAL(10,2)   NOT NULL,
        created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_pay_collection (payment_id, milk_collection_id),
        CONSTRAINT fk_alloc_payment    FOREIGN KEY (payment_id)         REFERENCES farmer_payments (id),
        CONSTRAINT fk_alloc_collection FOREIGN KEY (milk_collection_id) REFERENCES milk_collections (id),
        CONSTRAINT chk_alloc_positive  CHECK (allocated_amount > 0)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS password_reset_tokens (
        id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        auth_user_id    INT             NOT NULL,
        token_hash      CHAR(64)        NOT NULL,
        purpose         ENUM('password_reset','admin_transfer') NOT NULL DEFAULT 'password_reset',
        expires_at      DATETIME        NOT NULL,
        used_at         DATETIME        NULL,
        created_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_reset_token_hash (token_hash),
        INDEX idx_reset_user (auth_user_id),
        CONSTRAINT fk_reset_auth_user FOREIGN KEY (auth_user_id) REFERENCES auth_user (id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
]


class DairyTrackTestCase(TestCase):
    """Base test case that provisions raw SQL business tables in the test database."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.cursor() as cur:
            for ddl in _SCHEMA_DDL:
                cur.execute(ddl)

    def _create_coop_admin(self, username, coop_name):
        user = User.objects.create_user(username=username, password="Password123!")
        coop_id = coredb.create_cooperative(coop_name, "9800000000", "Kavre, Nepal")
        admin_id = coredb.create_admin_account(coop_id, user.id, f"{username} Admin")
        return user, coop_id, admin_id


class DateValidationTests(DairyTrackTestCase):
    """Verify date-validation rules in Milk Collection and Payment Management."""

    def setUp(self):
        super().setUp()
        self.user, self.coop_id, self.admin_id = self._create_coop_admin(
            "coop_date_admin", "Date Check Dairy"
        )
        self.farmer_id, self.farmer_code = coredb.create_farmer(
            self.coop_id, "Ram Bahadur", "9841000001", "Banepa", self.admin_id
        )
        coredb.set_rate(
            self.coop_id, Decimal("7.50"), Decimal("4.50"), "2026-01-01", self.admin_id
        )
        coredb.create_quality_test(
            self.coop_id,
            self.farmer_id,
            "2026-08-01 07:00:00",
            "DIRECT_SNF",
            Decimal("4.00"),
            Decimal("8.00"),
            None,
            self.admin_id,
        )
        self.client = Client(HTTP_HOST="127.0.0.1")
        self.client.force_login(self.user)
        self.today = timezone.localdate()

    def test_timezone_configured_asia_kathmandu(self):
        self.assertEqual(settings.TIME_ZONE, "Asia/Kathmandu")
        # At 2026-11-29 19:00 UTC, Nepal (+05:45) is already 2026-11-30 00:45
        utc_dt = datetime.datetime(2026, 11, 29, 19, 0, tzinfo=datetime.timezone.utc)
        with patch("django.utils.timezone.now", return_value=utc_dt):
            self.assertEqual(timezone.localdate(), datetime.date(2026, 11, 30))

    def test_collection_accepts_past_and_today_rejects_future(self):
        yesterday = (self.today - datetime.timedelta(days=1)).isoformat()
        two_days_ago = (self.today - datetime.timedelta(days=2)).isoformat()
        august_date = datetime.date(self.today.year if self.today.month >= 8 else self.today.year - 1, 8, 15).isoformat()
        today_str = self.today.isoformat()
        tomorrow = (self.today + datetime.timedelta(days=1)).isoformat()
        far_future = (self.today + datetime.timedelta(days=10)).isoformat()

        # 1-4: Accepted dates
        for idx, d_str in enumerate([yesterday, two_days_ago, august_date, today_str]):
            resp = self.client.post(
                "/milk-collection/add/",
                {
                    "farmer_id": self.farmer_id,
                    "collection_date": d_str,
                    "session": "Morning",
                    "quantity": f"{10 + idx}.00",
                },
            )
            self.assertEqual(resp.status_code, 200, f"Expected 200 for {d_str}: {resp.content}")
            self.assertTrue(resp.json()["ok"], f"Expected ok=True for {d_str}")

        count_before = len(coredb.list_collections(self.coop_id))
        self.assertEqual(count_before, 4)

        # 5-7: Rejected future dates (tomorrow, far future) via direct API POST
        for d_str in [tomorrow, far_future]:
            resp = self.client.post(
                "/milk-collection/add/",
                {
                    "farmer_id": self.farmer_id,
                    "collection_date": d_str,
                    "session": "Evening",
                    "quantity": "12.50",
                },
            )
            self.assertEqual(resp.status_code, 400)
            data = resp.json()
            self.assertFalse(data["ok"])
            self.assertEqual(data.get("field"), "collection_date")

        self.assertEqual(len(coredb.list_collections(self.coop_id)), count_before)

        # 8: Editing an existing record to a future date is rejected and leaves DB unchanged
        existing = coredb.list_collections(self.coop_id)[0]
        orig_date = existing["collection_date"].isoformat()
        edit_resp = self.client.post(
            f"/milk-collection/{existing['id']}/edit/",
            {
                "farmer_id": self.farmer_id,
                "collection_date": tomorrow,
                "session": existing["session"],
                "quantity": "99.00",
            },
        )
        self.assertEqual(edit_resp.status_code, 400)
        self.assertFalse(edit_resp.json()["ok"])
        after = coredb.get_collection(self.coop_id, existing["id"])
        self.assertEqual(after["collection_date"].isoformat(), orig_date)
        self.assertEqual(Decimal(str(after["quantity"])), Decimal(str(existing["quantity"])))

    def test_payment_accepts_past_and_today_rejects_future(self):
        # Create an August historical collection worth 100L * (4*7.5 + 8*4.5 = 66) = NPR 6600.00
        august_date = datetime.date(self.today.year if self.today.month >= 8 else self.today.year - 1, 8, 10).isoformat()
        yesterday = (self.today - datetime.timedelta(days=1)).isoformat()
        two_days_ago = (self.today - datetime.timedelta(days=2)).isoformat()
        today_str = self.today.isoformat()
        tomorrow = (self.today + datetime.timedelta(days=1)).isoformat()
        far_future = (self.today + datetime.timedelta(days=7)).isoformat()

        r_col = self.client.post(
            "/milk-collection/add/",
            {
                "farmer_id": self.farmer_id,
                "collection_date": august_date,
                "session": "Morning",
                "quantity": "100.00",
            },
        )
        self.assertTrue(r_col.json()["ok"])

        # 1-4: Yesterday, 2 days ago, August date, and Today accepted
        for pay_dt in [august_date, two_days_ago, yesterday, today_str]:
            resp = self.client.post(
                "/payments-dues/add/",
                {
                    "farmer_id": self.farmer_id,
                    "payment_date": pay_dt,
                    "period_start": august_date,
                    "period_end": today_str,
                    "total_amount": "500.00",
                    "payment_method": "Cash",
                },
            )
            self.assertEqual(resp.status_code, 200, f"Expected 200 for {pay_dt}: {resp.content}")
            self.assertTrue(resp.json()["ok"])

        history_before = coredb.get_payment_history(self.coop_id)
        self.assertEqual(len(history_before), 4)
        total_paid_before = coredb.get_total_payments(self.coop_id)
        self.assertEqual(Decimal(str(total_paid_before)), Decimal("2000.00"))

        # 5-7: Tomorrow & future dates rejected via direct API POST, DB unchanged
        for bad_dt in [tomorrow, far_future]:
            resp = self.client.post(
                "/payments-dues/add/",
                {
                    "farmer_id": self.farmer_id,
                    "payment_date": bad_dt,
                    "period_start": august_date,
                    "period_end": today_str,
                    "total_amount": "500.00",
                    "payment_method": "Bank Transfer",
                },
            )
            self.assertEqual(resp.status_code, 400)
            data = resp.json()
            self.assertFalse(data["ok"])
            self.assertEqual(data.get("field"), "payment_date")

        self.assertEqual(len(coredb.get_payment_history(self.coop_id)), 4)
        self.assertEqual(Decimal(str(coredb.get_total_payments(self.coop_id))), Decimal("2000.00"))

    def test_frontend_inputs_have_max_today(self):
        today_str = self.today.isoformat()
        col_html = self.client.get("/milk-collection/").content.decode("utf-8")
        pay_html = self.client.get("/payments-dues/").content.decode("utf-8")
        self.assertIn(f'id="collectionDate"', col_html)
        self.assertIn(f'max="{today_str}"', col_html)
        self.assertIn(f'id="payDate"', pay_html)
        self.assertIn(f'max="{today_str}"', pay_html)


class ReportsAnalyticsTests(DairyTrackTestCase):
    """Verify all 9 report categories, historical snapshots, payment math, isolation, and exports."""

    def setUp(self):
        super().setUp()
        self.user_a, self.coop_a, self.admin_a = self._create_coop_admin("coop_a_rep", "Coop A Dairy")
        self.user_b, self.coop_b, self.admin_b = self._create_coop_admin("coop_b_rep", "Coop B Secret Dairy")

        # Coop A farmers
        self.f1_id, self.f1_code = coredb.create_farmer(
            self.coop_a, "Sita Maya", "9801111111", "Dhulikhel", self.admin_a
        )
        self.f2_id, self.f2_code = coredb.create_farmer(
            self.coop_a, "Hari Prasad", "9802222222", "Panauti", self.admin_a
        )
        self.f3_id, self.f3_code = coredb.create_farmer(
            self.coop_a, "Gita Devi", "9803333333", "Banepa", self.admin_a
        )

        # Coop B farmer (tenant isolation check)
        self.fb_id, self.fb_code = coredb.create_farmer(
            self.coop_b, "Secret Farmer B", "9899999999", "Pokhara", self.admin_b
        )
        coredb.set_rate(self.coop_b, Decimal("9.00"), Decimal("5.00"), "2026-01-01", self.admin_b)
        coredb.create_quality_test(
            self.coop_b, self.fb_id, "2026-11-10 08:00:00", "DIRECT_SNF", Decimal("5.00"), Decimal("9.00"), None, self.admin_b
        )
        coredb.create_collection(
            self.coop_b, self.fb_id, "2026-11-15", "Morning", Decimal("50.00"),
            None, "DIRECT_SNF", Decimal("5.00"), Decimal("9.00"), None,
            None, Decimal("9.00"), Decimal("5.00"), Decimal("90.00"), Decimal("4500.00"), self.admin_b
        )

        # Coop A initial rate: Fat 7.50, SNF 4.50 -> Fat 4.00 & SNF 8.00 = 30.00 + 36.00 = 66.00 / L
        self.rate1_id = coredb.set_rate(self.coop_a, Decimal("7.50"), Decimal("4.50"), "2026-08-01", self.admin_a)
        self.t1_id = coredb.create_quality_test(
            self.coop_a, self.f1_id, "2026-08-10 07:00:00", "DIRECT_SNF",
            Decimal("4.00"), Decimal("8.00"), None, self.admin_a
        )
        self.t2_id = coredb.create_quality_test(
            self.coop_a, self.f2_id, "2026-11-05 07:30:00", "LACTO_CALC",
            Decimal("5.00"), Decimal("8.41"), Decimal("28.00"), self.admin_a
        )

        self.today = timezone.localdate()
        self.aug_date = "2026-08-15"
        self.nov_d1 = (self.today - datetime.timedelta(days=5)).isoformat()
        self.nov_d2 = self.today.isoformat()

        # Historical August collection for Sita: 10L @ 66.00 = 660.00 (Morning)
        coredb.create_collection(
            self.coop_a, self.f1_id, self.aug_date, "Morning", Decimal("10.00"),
            self.t1_id, "DIRECT_SNF", Decimal("4.00"), Decimal("8.00"), None,
            self.rate1_id, Decimal("7.50"), Decimal("4.50"), Decimal("66.00"), Decimal("660.00"), self.admin_a
        )

        # Now change quality test & active milk rate later (historical August collection must NOT change!)
        self.rate2_id = coredb.set_rate(self.coop_a, Decimal("10.00"), Decimal("6.00"), self.nov_d1, self.admin_a)
        self.t3_id = coredb.create_quality_test(
            self.coop_a, self.f1_id, f"{self.nov_d1} 07:00:00", "DIRECT_SNF",
            Decimal("6.00"), Decimal("9.00"), None, self.admin_a
        )
        # New rate for Sita (t3 + rate2): 6*10 + 9*6 = 114.00 / L
        # Sita nov_d1 Evening: 20L @ 114.00 = 2280.00
        coredb.create_collection(
            self.coop_a, self.f1_id, self.nov_d1, "Evening", Decimal("20.00"),
            self.t3_id, "DIRECT_SNF", Decimal("6.00"), Decimal("9.00"), None,
            self.rate2_id, Decimal("10.00"), Decimal("6.00"), Decimal("114.00"), Decimal("2280.00"), self.admin_a
        )
        # Hari today Morning: 15L @ (5*10 + 8.41*6 = 50 + 50.46 = 100.46) = 1506.90
        coredb.create_collection(
            self.coop_a, self.f2_id, self.nov_d2, "Morning", Decimal("15.00"),
            self.t2_id, "LACTO_CALC", Decimal("5.00"), Decimal("8.41"), Decimal("28.00"),
            self.rate2_id, Decimal("10.00"), Decimal("6.00"), Decimal("100.46"), Decimal("1506.90"), self.admin_a
        )
        # Gita today Evening: 5L @ 100.00 = 500.00
        coredb.create_collection(
            self.coop_a, self.f3_id, self.nov_d2, "Evening", Decimal("5.00"),
            None, "MANUAL", Decimal("4.60"), Decimal("9.00"), None,
            self.rate2_id, Decimal("10.00"), Decimal("6.00"), Decimal("100.00"), Decimal("500.00"), self.admin_a
        )

        # Payments for Coop A:
        # 1. Pre-period partial payment for Sita in August: 300.00 (leaves 360.00 unpaid from Aug)
        coredb.record_farmer_payment(
            self.coop_a, self.f1_id, "2026-08-20", "2026-08-01", "2026-08-31",
            Decimal("300.00"), "Cash", "AUG-01", "Partial aug payment", self.admin_a
        )
        # 2. Current-period payment for Sita: 1000.00 (settles remaining 360.00 of Aug + 640.00 of nov_d1)
        coredb.record_farmer_payment(
            self.coop_a, self.f1_id, self.nov_d2, "2026-08-01", self.nov_d2,
            Decimal("1000.00"), "Bank Transfer", "TXN-99", "Combined payment", self.admin_a
        )
        # 3. Full payment for Gita: 500.00
        coredb.record_farmer_payment(
            self.coop_a, self.f3_id, self.nov_d2, self.nov_d2, self.nov_d2,
            Decimal("500.00"), "Mobile Payment", "ESEWA-1", "Full payment", self.admin_a
        )

        self.client = Client(HTTP_HOST="127.0.0.1")
        self.client.force_login(self.user_a)

    def test_exactly_four_report_categories_accessible(self):
        page_resp = self.client.get("/reports/")
        self.assertEqual(page_resp.status_code, 200)
        html = page_resp.content.decode("utf-8")

        for label in [
            "Weekly Collection Report",
            "Monthly Collection Report",
            "Custom Date Range Report",
            "Payment Summary Report",
        ]:
            self.assertIn(label, html)

        # Removed categories must NOT appear anywhere in the Reports UI
        for removed in [
            "Daily Milk Collection Report",
            "Farmer-wise Collection Statement",
            "Farmer-wise Payment Statement",
            "Outstanding Dues Report",
            "Quality Analysis",
            "Morning vs Evening Comparison",
        ]:
            self.assertNotIn(removed, html)

        self.assertIn("Export CSV", html)
        self.assertIn("Export PDF", html)
        self.assertIn("Print", html)

        approved = [
            "weekly_collection",
            "monthly_collection",
            "custom_collection",
            "payment_summary",
        ]
        for cat in approved:
            resp = self.client.get(
                f"/reports/data/?report={cat}&start=2026-08-01&end={self.nov_d2}"
            )
            self.assertEqual(resp.status_code, 200, f"Failed on category {cat}: {resp.content}")
            data = resp.json()
            self.assertTrue(data["ok"])
            self.assertEqual(data["report"]["report_type"], cat)
            self.assertTrue(len(data["report"]["sections"]) >= 1)

        # Removed categories must be rejected by API
        for removed_code in [
            "daily_collection",
            "farmer_collection",
            "farmer_payment",
            "outstanding_dues",
            "quality_analysis",
        ]:
            bad_resp = self.client.get(
                f"/reports/data/?report={removed_code}&start=2026-08-01&end={self.nov_d2}"
            )
            self.assertEqual(bad_resp.status_code, 400)
            self.assertFalse(bad_resp.json()["ok"])

    def test_weekly_monthly_and_custom_calculations_and_snapshots(self):
        # Weekly report covering [nov_d1 .. nov_d2] -> Sita (20L, 2280) + Hari (15L, 1506.90) + Gita (5L, 500)
        # Total = 40.00 L, NPR 4286.90, 3 entries, Morning 15.00L / Evening 25.00L
        w_resp = self.client.get(
            f"/reports/data/?report=weekly_collection&start={self.nov_d1}&end={self.nov_d2}"
        )
        self.assertEqual(w_resp.status_code, 200)
        w_rep = w_resp.json()["report"]
        w_cards = {c["label"]: c["value"] for c in w_rep["summary_cards"]}
        self.assertEqual(w_cards["Total Milk Collected"], "40.00")
        self.assertEqual(w_cards["Total Payable Amount"], "4286.90")
        self.assertEqual(w_cards["Collection Entries"], "3")
        self.assertEqual(w_cards["Morning / Evening (L)"], "15.00 / 25.00")

        # Historical August custom range preserves old snapshot (4.00% Fat, 8.00% SNF, 10L = 660.00)
        c_resp = self.client.get(
            "/reports/data/?report=custom_collection&start=2026-08-01&end=2026-08-31"
        )
        self.assertEqual(c_resp.status_code, 200)
        c_rep = c_resp.json()["report"]
        c_cards = {c["label"]: c["value"] for c in c_rep["summary_cards"]}
        self.assertEqual(c_cards["Total Quantity"], "10.00")
        self.assertEqual(c_cards["Total Payable"], "660.00")
        self.assertEqual(c_cards["Collection Entries"], "1")
        self.assertEqual(c_cards["Weighted Avg Rate/L"], "66.00")

        # Monthly report for current month
        m_start = self.today.replace(day=1).isoformat()
        m_resp = self.client.get(
            f"/reports/data/?report=monthly_collection&start={m_start}&end={self.nov_d2}"
        )
        self.assertEqual(m_resp.status_code, 200)
        m_rep = m_resp.json()["report"]
        self.assertEqual(len(m_rep["sections"]), 2)  # Daily breakdown + Farmer-wise totals

    def test_payment_summary_includes_previous_unpaid_collections(self):
        # Create an unpaid collection in July before nov_d1 to verify previous unpaid inclusion
        # 5L * 66.00 = 330.00 unpaid
        coredb.create_collection(
            self.coop_a, self.f1_id, "2026-07-15", "Morning", Decimal("5.00"),
            self.t1_id, "DIRECT_SNF", Decimal("4.00"), Decimal("8.00"), None,
            self.rate1_id, Decimal("7.50"), Decimal("4.50"), Decimal("66.00"), Decimal("330.00"), self.admin_a
        )
        # Note: Sita's nov_d2 payment (1000.00) had period_start=2026-08-01 so July (330.00) remains unpaid!
        # Period [nov_d1 .. nov_d2]:
        #   Payments received in period = 1000.00 + 500.00 = 1500.00 (2 txns)
        #   Period payable (nov_d1..nov_d2) = 2280.00 + 1506.90 + 500.00 = 4286.90
        #   Cumulative Outstanding up to nov_d2:
        #     Total collections (July 330 + Aug 660 + nov_d1 2280 + Hari 1506.90 + Gita 500) = 5276.90
        #     Total payments (Aug 300 + nov_d2 1000 + Gita 500) = 1800.00
        #     Outstanding = 5276.90 - 1800.00 = 3476.90 (includes July 330.00!)
        resp = self.client.get(
            f"/reports/data/?report=payment_summary&start={self.nov_d1}&end={self.nov_d2}"
        )
        self.assertEqual(resp.status_code, 200)
        rep = resp.json()["report"]
        cards = {c["label"]: c["value"] for c in rep["summary_cards"]}
        self.assertEqual(cards["Payments Received (Period)"], "1500.00")
        self.assertEqual(cards["Total Payable (Period)"], "4286.90")
        self.assertEqual(cards["Total Outstanding Balance"], "3476.90")
        self.assertEqual(cards["Payment Transactions"], "2")

        # Verify transaction history and method breakdown sections
        sec_ids = [s["id"] for s in rep["sections"]]
        self.assertIn("payment_transaction_history", sec_ids)
        self.assertIn("payment_method_breakdown", sec_ids)

    def test_cooperative_isolation_enforced(self):
        # Coop A reports must never include Coop B's Secret Farmer B or 4500.00
        resp = self.client.get(
            f"/reports/data/?report=custom_collection&start=2026-08-01&end={self.nov_d2}"
        )
        payload_text = json.dumps(resp.json())
        self.assertNotIn("Secret Farmer B", payload_text)
        self.assertNotIn("4500.00", payload_text)

    def test_csv_and_pdf_exports_for_four_categories(self):
        for cat in [
            "weekly_collection",
            "monthly_collection",
            "custom_collection",
            "payment_summary",
        ]:
            csv_resp = self.client.get(
                f"/reports/export/csv/?report={cat}&start=2026-08-01&end={self.nov_d2}"
            )
            self.assertEqual(csv_resp.status_code, 200)
            self.assertIn("text/csv", csv_resp["Content-Type"])
            csv_text = csv_resp.content.decode("utf-8")
            self.assertIn("DairyTrack Cooperative Report", csv_text)
            self.assertIn("Coop A Dairy", csv_text)
            self.assertNotIn("Secret Farmer B", csv_text)

            pdf_resp = self.client.get(
                f"/reports/export/pdf/?report={cat}&start=2026-08-01&end={self.nov_d2}"
            )
            self.assertEqual(pdf_resp.status_code, 200)
            self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
            self.assertTrue(pdf_resp.content.startswith(b"%PDF-1.4"))
            self.assertTrue(pdf_resp.content.rstrip().endswith(b"%%EOF"))


class ProfileAndBrandingTests(DairyTrackTestCase):
    """Verify My Profile page, login/register logo & favicon, and sidebar logo."""

    def setUp(self):
        super().setUp()
        self.user, self.coop_id, self.admin_id = self._create_coop_admin(
            "profile_admin", "Himalayan Dairy Coop"
        )
        self.client = Client(HTTP_HOST="127.0.0.1")

    def test_login_register_logos_and_favicon(self):
        login_html = self.client.get("/login/").content.decode("utf-8")
        reg_html = self.client.get("/register/").content.decode("utf-8")
        # Official logo PNG must appear on auth pages
        self.assertIn("dairytrack-logo.png", login_html)
        self.assertIn("brand-logo-img", login_html)
        self.assertIn("favicon.png", login_html)
        self.assertIn("dairytrack-logo.png", reg_html)
        self.assertIn("brand-logo-img", reg_html)
        self.assertIn("favicon.png", reg_html)

    def test_profile_page_and_sidebar_logo(self):
        self.client.force_login(self.user)
        dash_html = self.client.get("/dashboard/").content.decode("utf-8")
        # Sidebar logo div must be present and use the official logo
        self.assertIn("sidebar-logo", dash_html)
        self.assertIn("dairytrack-logo.png", dash_html)
        self.assertIn("favicon.png", dash_html)
        self.assertIn('href="/profile/"', dash_html)

        prof_resp = self.client.get("/profile/")
        self.assertEqual(prof_resp.status_code, 200)
        prof_html = prof_resp.content.decode("utf-8")
        self.assertIn("profile_admin", prof_html)
        self.assertIn("profile_admin Admin", prof_html)
        self.assertIn("Himalayan Dairy Coop", prof_html)
        self.assertIn("9800000000", prof_html)
        self.assertIn("Kavre, Nepal", prof_html)
        self.assertIn("Transfer Admin", prof_html)
        self.assertIn("Previous Administrators", prof_html)

    def test_admin_transfer_handover_and_history_isolation(self):
        import re
        from django.core import mail

        # Create a second cooperative to verify history isolation
        other_user, other_coop_id, _ = self._create_coop_admin(
            "other_admin", "Valley Dairy Coop"
        )
        # Record a farmer under the outgoing admin to verify FK preservation
        farmer_id, _ = coredb.create_farmer(
            self.coop_id, "Old Admin Farmer", "9841000099", "Banepa", self.admin_id
        )

        # Request 6-digit OTP from profile page
        self.client.force_login(self.user)
        with self.settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            resp = self.client.post("/profile/transfer-otp/")
        self.assertRedirects(resp, "/profile/")
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r"\b(\d{6})\b", mail.outbox[0].body)
        self.assertIsNotNone(match)
        otp = match.group(1)

        # Wrong OTP is rejected on /profile/
        new_email = "newadmin@example.com"
        new_pw = "NewAdmin@123"
        wrong_otp = "000000" if otp != "000000" else "999999"
        bad_resp = self.client.post("/profile/transfer-admin/", {
            "otp": wrong_otp,
            "full_name": "Hari Bahadur Thapa",
            "email": new_email,
            "password": new_pw,
            "confirm_password": new_pw,
        })
        self.assertEqual(bad_resp.status_code, 200)
        self.assertIn("Invalid or expired OTP", bad_resp.content.decode("utf-8"))

        # Valid OTP completes transfer and redirects to /login/
        complete_resp = self.client.post("/profile/transfer-admin/", {
            "otp": otp,
            "full_name": "Hari Bahadur Thapa",
            "email": new_email,
            "password": new_pw,
            "confirm_password": new_pw,
        })
        self.assertRedirects(complete_resp, "/login/")

        # Outgoing admin can no longer log in or access /profile/
        self.assertEqual(self.client.get("/profile/").status_code, 302)
        self.assertIsNone(self.client.post("/login/", {
            "email": self.user.username,
            "password": "password123",
        }).wsgi_request.user.id)

        # Incoming admin can log in and sees outgoing admin in Previous Administrators
        login_resp = self.client.post("/login/", {
            "email": new_email,
            "password": new_pw,
        })
        self.assertRedirects(login_resp, "/dashboard/")
        prof_html = self.client.get("/profile/").content.decode("utf-8")
        self.assertIn("Hari Bahadur Thapa", prof_html)
        self.assertIn(new_email, prof_html)
        self.assertIn("profile_admin Admin", prof_html)
        self.assertIn("Inactive", prof_html)

        # Farmer created by outgoing admin is still intact and linked to outgoing admin_id
        with connection.cursor() as cur:
            cur.execute(
                "SELECT created_by FROM farmers WHERE id = %s AND cooperative_id = %s",
                [farmer_id, self.coop_id],
            )
            self.assertEqual(cur.fetchone()[0], self.admin_id)

        # Other cooperative must NOT see this cooperative's previous admin
        self.client.logout()
        self.client.force_login(other_user)
        other_prof = self.client.get("/profile/").content.decode("utf-8")
        self.assertNotIn("profile_admin Admin", other_prof)

        # Old OTP cannot be reused on another account
        reuse_resp = self.client.post("/profile/transfer-admin/", {
            "otp": otp,
            "full_name": "Another Admin",
            "email": "another@example.com",
            "password": new_pw,
            "confirm_password": new_pw,
        })
        self.assertIn("Invalid or expired OTP", reuse_resp.content.decode("utf-8"))


class RawSQLAuthAndWorkflowTests(DairyTrackTestCase):
    """End-to-end regression tests for Raw SQL Auth, PBKDF2, and core workflows."""

    def setUp(self):
        super().setUp()
        self.client = Client(HTTP_HOST="127.0.0.1")

    def test_register_login_logout_and_pbkdf2_raw_sql(self):
        # 0. Reject invalid email and weak passwords on registration
        bad_email_resp = self.client.post("/register/", {
            "org_name": "RawSQL Test Coop",
            "contact_number": "9811111111",
            "address": "Lalitpur, Nepal",
            "full_name": "Sita Gurung",
            "email": "not-an-email",
            "password": "StrongPass123!",
            "confirm_password": "StrongPass123!",
        })
        self.assertIn("valid email address", bad_email_resp.content.decode("utf-8"))

        for weak_pw in ("weakpass1!", "WEAKPASS1!", "WeakPass!", "WeakPass12", "Wp1!"):
            weak_resp = self.client.post("/register/", {
                "org_name": "RawSQL Test Coop",
                "contact_number": "9811111111",
                "address": "Lalitpur, Nepal",
                "full_name": "Sita Gurung",
                "email": "sita@example.com",
                "password": weak_pw,
                "confirm_password": weak_pw,
            })
            self.assertEqual(weak_resp.status_code, 200)
            self.assertNotIn("Registration successful!", weak_resp.content.decode("utf-8"))

        # 1. Register new cooperative + admin using email
        resp = self.client.post("/register/", {
            "org_name": "RawSQL Test Coop",
            "contact_number": "9811111111",
            "address": "Lalitpur, Nepal",
            "full_name": "Sita Gurung",
            "email": "Sita.Admin@Example.com",
            "password": "StrongPass123!",
            "confirm_password": "StrongPass123!",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Registration successful!", resp.content.decode("utf-8"))

        # 2. Verify PBKDF2-SHA256 hash & normalized email in auth_user via raw SQL
        row = coredb.get_auth_user_by_username("sita.admin@example.com")
        self.assertIsNotNone(row)
        self.assertEqual(row["email"], "sita.admin@example.com")
        self.assertTrue(row["password"].startswith("pbkdf2_sha256$"))
        self.assertNotEqual(row["password"], "StrongPass123!")
        self.assertIsNone(row["last_login"])

        # 3. Duplicate email rejected (case-insensitive)
        dup_resp = self.client.post("/register/", {
            "org_name": "Another Coop",
            "contact_number": "9822222222",
            "address": "Pokhara",
            "full_name": "Ram",
            "email": "sita.admin@example.com",
            "password": "StrongPass123!",
            "confirm_password": "StrongPass123!",
        })
        self.assertIn("already registered", dup_resp.content.decode("utf-8"))

        # 4. Invalid password rejected
        bad_login = self.client.post("/login/", {
            "email": "sita.admin@example.com",
            "password": "WrongPassword",
        })
        self.assertEqual(bad_login.status_code, 200)
        self.assertIn("Invalid email or password", bad_login.content.decode("utf-8"))

        # 5. Valid email login succeeds, sets session, updates last_login
        good_login = self.client.post("/login/", {
            "email": "Sita.Admin@Example.com",
            "password": "StrongPass123!",
        })
        self.assertEqual(good_login.status_code, 302)
        self.assertEqual(good_login["Location"], "/dashboard/")

        updated_row = coredb.get_auth_user_by_username("sita.admin@example.com")
        self.assertIsNotNone(updated_row["last_login"])

        # 6. Authenticated session accesses dashboard
        dash_resp = self.client.get("/dashboard/")
        self.assertEqual(dash_resp.status_code, 200)
        self.assertIn("RawSQL Test Coop", dash_resp.content.decode("utf-8"))

        # 7. Logout clears session
        logout_resp = self.client.get("/logout/")
        self.assertEqual(logout_resp.status_code, 302)
        anon_dash = self.client.get("/dashboard/")
        self.assertEqual(anon_dash.status_code, 302)
        self.assertIn("/login/", anon_dash["Location"])

    def test_forgot_and_reset_password_flow(self):
        from django.core import mail
        import re

        # Login page displays Forgot password link
        login_html = self.client.get("/login/").content.decode("utf-8")
        self.assertIn("/forgot-password/", login_html)

        # Register an admin with email
        self.client.post("/register/", {
            "org_name": "Reset Coop",
            "contact_number": "9812345678",
            "address": "Dhulikhel",
            "full_name": "Gita Lama",
            "email": "gita@example.com",
            "password": "OldPassword1!",
            "confirm_password": "OldPassword1!",
        })

        # Request reset for unknown email still shows generic confirmation and sends 0 emails
        unknown_resp = self.client.post("/forgot-password/", {"email": "nobody@example.com"})
        self.assertEqual(unknown_resp.status_code, 200)
        self.assertIn("Check your inbox", unknown_resp.content.decode("utf-8"))
        self.assertEqual(len(mail.outbox), 0)

        # Request reset for registered email sends email with reset link
        forgot_resp = self.client.post("/forgot-password/", {"email": "gita@example.com"})
        self.assertEqual(forgot_resp.status_code, 200)
        self.assertIn("Check your inbox", forgot_resp.content.decode("utf-8"))
        self.assertEqual(len(mail.outbox), 1)

        match = re.search(r"/reset-password/([^/\s]+)/", mail.outbox[0].body)
        self.assertIsNotNone(match)
        reset_path = match.group(0)

        # Weak password rejected on reset
        weak_reset = self.client.post(reset_path, {
            "password": "weak",
            "confirm_password": "weak",
        })
        self.assertEqual(weak_reset.status_code, 200)
        self.assertNotIn("Password updated!", weak_reset.content.decode("utf-8"))

        # Valid password complexity succeeds
        ok_reset = self.client.post(reset_path, {
            "password": "NewStrong99@",
            "confirm_password": "NewStrong99@",
        })
        self.assertEqual(ok_reset.status_code, 200)
        self.assertIn("Password updated!", ok_reset.content.decode("utf-8"))

        # Token cannot be reused
        reuse_resp = self.client.get(reset_path)
        self.assertIn("invalid or has expired", reuse_resp.content.decode("utf-8"))

        # Old password fails, new password logs in
        old_login = self.client.post("/login/", {"email": "gita@example.com", "password": "OldPassword1!"})
        self.assertEqual(old_login.status_code, 200)
        new_login = self.client.post("/login/", {"email": "gita@example.com", "password": "NewStrong99@"})
        self.assertEqual(new_login.status_code, 302)
        self.assertEqual(new_login["Location"], "/dashboard/")

    def test_farmer_crud_quality_rate_collection_and_payments(self):
        self._create_coop_admin("wf_admin", "Workflow Coop")
        login_resp = self.client.post("/login/", {
            "username": "wf_admin",
            "password": "Password123!",
        })
        self.assertEqual(login_resp.status_code, 302)

        # 1. Farmer CRUD
        add_f = self.client.post("/farmers/add/", {
            "full_name": "Hari Maya",
            "phone": "9801234567",
            "address": "Banepa",
        }).json()
        self.assertTrue(add_f["ok"])
        f_id = add_f["farmer_id"]

        det_f = self.client.get(f"/farmers/{f_id}/detail/").json()
        self.assertTrue(det_f["ok"])
        self.assertEqual(det_f["farmer"]["full_name"], "Hari Maya")

        edit_f = self.client.post(f"/farmers/{f_id}/edit/", {
            "full_name": "Hari Maya Tamang",
            "phone": "9801234568",
            "address": "Dhulikhel",
        }).json()
        self.assertTrue(edit_f["ok"])

        # 2. Set active rate (Fat=10.00, SNF=5.00)
        rate_resp = self.client.post("/rates/set/", {
            "fat_unit_rate": "10.00",
            "snf_unit_rate": "5.00",
            "effective_from": "2026-11-01",
        }).json()
        self.assertTrue(rate_resp["ok"])

        # 3. Record quality test (LACTO_CALC: Fat=4.0, CLR=28.0 -> SNF = 28/4 + 0.21*4 + 0.36 = 7 + 0.84 + 0.36 = 8.20)
        qt_resp = self.client.post("/fat-snf-test/add/", {
            "farmer_id": str(f_id),
            "tested_at": "2026-11-28T07:00",
            "entry_method": "LACTO_CALC",
            "fat": "4.0",
            "clr": "28.0",
        }).json()
        self.assertTrue(qt_resp["ok"])
        self.assertEqual(qt_resp["snf"], 8.20)

        # 4. Record milk collection (10L -> rate = 4*10 + 8.20*5 = 40 + 41 = 81.00, total = 810.00)
        today_str = timezone.localdate().isoformat()
        col_resp = self.client.post("/milk-collection/add/", {
            "farmer_id": str(f_id),
            "collection_date": today_str,
            "session": "Morning",
            "quantity": "10.00",
        }).json()
        self.assertTrue(col_resp["ok"])
        self.assertEqual(col_resp["rate_per_litre"], 81.00)
        self.assertEqual(col_resp["total_amount"], 810.00)

        # 5. Partial payment (500.00) + remaining (310.00) + overpayment rejection
        p1 = self.client.post("/payments-dues/add/", {
            "farmer_id": str(f_id),
            "payment_date": today_str,
            "period_start": today_str,
            "period_end": today_str,
            "total_amount": "500.00",
            "payment_method": "Cash",
        }).json()
        self.assertTrue(p1["ok"])

        over = self.client.post("/payments-dues/add/", {
            "farmer_id": str(f_id),
            "payment_date": today_str,
            "period_start": today_str,
            "period_end": today_str,
            "total_amount": "400.00",
            "payment_method": "Cash",
        }).json()
        self.assertFalse(over["ok"])

        p2 = self.client.post("/payments-dues/add/", {
            "farmer_id": str(f_id),
            "payment_date": today_str,
            "period_start": today_str,
            "period_end": today_str,
            "total_amount": "310.00",
            "payment_method": "Bank Transfer",
        }).json()
        self.assertTrue(p2["ok"])

        # 6. Delete farmer with collections is blocked by FK, so test delete on a fresh farmer
        add_f2 = self.client.post("/farmers/add/", {
            "full_name": "Temp Farmer",
            "phone": "9800000001",
            "address": "Test",
        }).json()
        del_f2 = self.client.post(f"/farmers/{add_f2['farmer_id']}/delete/").json()
        self.assertTrue(del_f2["ok"])


class ConcurrencyAndHardeningTests(TransactionTestCase):
    """
    Real multi-threaded concurrency and constraint-hardening tests against local MySQL.
    Uses TransactionTestCase so worker threads observe committed rows and acquire
    real InnoDB row locks without touching production data.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.cursor() as cur:
            for ddl in _SCHEMA_DDL:
                cur.execute(ddl)

    def setUp(self):
        super().setUp()
        # Clean business tables in FK-safe reverse order before each test
        with connection.cursor() as cur:
            for tbl in (
                "payment_allocations",
                "farmer_payments",
                "milk_collections",
                "milk_quality_tests",
                "milk_rates",
                "farmers",
                "administrator_accounts",
                "cooperatives",
            ):
                cur.execute(f"DELETE FROM {tbl}")
            cur.execute("DELETE FROM auth_user")

        from django.contrib.auth.hashers import make_password
        uid = coredb.create_auth_user("conc_admin", make_password("Password123!"), "Conc Admin")
        self.coop_id = coredb.create_cooperative("Concurrency Dairy", "9800000000", "Kavre")
        self.admin_id = coredb.create_admin_account(self.coop_id, uid, "Conc Admin")

        uid2 = coredb.create_auth_user("conc_other", make_password("Password123!"), "Other Admin")
        self.other_coop_id = coredb.create_cooperative("Other Dairy", "9800000001", "Lalitpur")
        self.other_admin_id = coredb.create_admin_account(self.other_coop_id, uid2, "Other Admin")

    def tearDown(self):
        connections.close_all()
        super().tearDown()

    def test_farmer_code_after_deletion_and_concurrent_creation(self):
        # Create F-001, F-002, F-003 then delete F-002
        _, c1 = coredb.create_farmer(self.coop_id, "Farmer 1", "9801", "Addr 1", self.admin_id)
        f2_id, c2 = coredb.create_farmer(self.coop_id, "Farmer 2", "9802", "Addr 2", self.admin_id)
        _, c3 = coredb.create_farmer(self.coop_id, "Farmer 3", "9803", "Addr 3", self.admin_id)
        self.assertEqual([c1, c2, c3], ["F-001", "F-002", "F-003"])

        coredb.delete_farmer(self.coop_id, f2_id)
        _, c4 = coredb.create_farmer(self.coop_id, "Farmer 4", "9804", "Addr 4", self.admin_id)
        self.assertEqual(c4, "F-004")

        # 8 simultaneous farmer creations
        def _worker(idx):
            try:
                return coredb.create_farmer(
                    self.coop_id, f"Concurrent {idx}", f"981{idx:04d}", "Addr", self.admin_id
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(_worker, range(8)))

        codes = [code for _, code in results]
        self.assertEqual(len(codes), 8)
        self.assertEqual(len(set(codes)), 8)
        db_farmers = coredb.list_farmers(self.coop_id)
        self.assertEqual(len(db_farmers), 11)  # 3 remaining + 8 new

    def test_collection_code_after_deletion_and_concurrent_creation(self):
        farmers = [
            coredb.create_farmer(self.coop_id, f"CFarmer {i}", f"982{i:04d}", "Addr", self.admin_id)[0]
            for i in range(9)
        ]
        today_str = timezone.localdate().isoformat()
        _, mc1 = coredb.create_collection(
            self.coop_id, farmers[0], today_str, "Morning", Decimal("5.00"),
            None, "MANUAL", None, None, None, None, None, None, Decimal("50.00"), Decimal("250.00"), self.admin_id
        )
        mc2_id, mc2 = coredb.create_collection(
            self.coop_id, farmers[1], today_str, "Morning", Decimal("5.00"),
            None, "MANUAL", None, None, None, None, None, None, Decimal("50.00"), Decimal("250.00"), self.admin_id
        )
        _, mc3 = coredb.create_collection(
            self.coop_id, farmers[2], today_str, "Morning", Decimal("5.00"),
            None, "MANUAL", None, None, None, None, None, None, Decimal("50.00"), Decimal("250.00"), self.admin_id
        )
        self.assertEqual([mc1, mc2, mc3], ["MC-0001", "MC-0002", "MC-0003"])

        coredb.delete_collection(self.coop_id, mc2_id)

        def _col_worker(fid):
            try:
                return coredb.create_collection(
                    self.coop_id, fid, today_str, "Morning", Decimal("4.00"),
                    None, "MANUAL", None, None, None, None, None, None, Decimal("50.00"), Decimal("200.00"), self.admin_id
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(_col_worker, farmers[3:]))

        codes = [code for _, code in results]
        self.assertEqual(len(codes), 6)
        self.assertEqual(len(set(codes)), 6)
        self.assertNotIn("MC-0003", codes)

    def test_concurrent_payment_allocation_prevents_overpayment(self):
        fid, _ = coredb.create_farmer(self.coop_id, "Pay Farmer", "9809999999", "Kavre", self.admin_id)
        today = timezone.localdate()
        d1 = (today - datetime.timedelta(days=1)).isoformat()
        d2 = today.isoformat()

        # Two collections totaling NPR 1000.00 (500.00 + 500.00)
        c1_id, _ = coredb.create_collection(
            self.coop_id, fid, d1, "Morning", Decimal("10.00"),
            None, "MANUAL", None, None, None, None, None, None, Decimal("50.00"), Decimal("500.00"), self.admin_id
        )
        c2_id, _ = coredb.create_collection(
            self.coop_id, fid, d2, "Morning", Decimal("10.00"),
            None, "MANUAL", None, None, None, None, None, None, Decimal("50.00"), Decimal("500.00"), self.admin_id
        )

        # 4 simultaneous attempts to pay NPR 600.00 each (only 1 can succeed!)
        def _pay_worker(_):
            try:
                pid, allocs = coredb.record_farmer_payment(
                    cooperative_id=self.coop_id,
                    farmer_id=fid,
                    payment_date=d2,
                    period_start=d1,
                    period_end=d2,
                    total_amount=Decimal("600.00"),
                    payment_method="Cash",
                    reference_number="",
                    notes="concurrent",
                    admin_id=self.admin_id,
                )
                return ("OK", pid, allocs)
            except ValueError as exc:
                return ("REJECTED", str(exc))
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(_pay_worker, range(4)))

        successes = [o for o in outcomes if o[0] == "OK"]
        rejections = [o for o in outcomes if o[0] == "REJECTED"]
        self.assertEqual(len(successes), 1)
        self.assertEqual(len(rejections), 3)

        # Verify actual MySQL totals and FIFO ordering (500 on c1, 100 on c2)
        self.assertEqual(coredb.get_collection_paid_amount(c1_id, self.coop_id), Decimal("500.00"))
        self.assertEqual(coredb.get_collection_paid_amount(c2_id, self.coop_id), Decimal("100.00"))
        self.assertEqual(coredb.get_total_outstanding(self.coop_id), Decimal("400.00"))

    def test_payment_retry_on_transient_deadlock_and_idempotency(self):
        fid, _ = coredb.create_farmer(self.coop_id, "Retry Farmer", "9808888888", "Kavre", self.admin_id)
        today_str = timezone.localdate().isoformat()
        coredb.create_collection(
            self.coop_id, fid, today_str, "Morning", Decimal("10.00"),
            None, "MANUAL", None, None, None, None, None, None, Decimal("100.00"), Decimal("1000.00"), self.admin_id
        )

        # Verify full-transaction retry on simulated MySQL 1213 deadlock
        orig_alloc = coredb.allocate_payment_fifo
        calls = {"n": 0}

        def _flaky_alloc(amount, unpaid):
            calls["n"] += 1
            if calls["n"] == 1:
                raise OperationalError(1213, "Deadlock found when trying to get lock; try restarting transaction")
            return orig_alloc(amount, unpaid)

        with patch.object(coredb, "allocate_payment_fifo", side_effect=_flaky_alloc):
            pid, _ = coredb.record_farmer_payment(
                self.coop_id, fid, today_str, today_str, today_str,
                Decimal("200.00"), "Cash", "", "", self.admin_id
            )
        self.assertIsNotNone(pid)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(coredb.get_total_outstanding(self.coop_id), Decimal("800.00"))

        # Verify positive allocation guard & idempotency via HTTP endpoint
        with self.assertRaises(ValueError):
            coredb.record_farmer_payment(
                self.coop_id, fid, today_str, today_str, today_str,
                Decimal("0.00"), "Cash", "", "", self.admin_id
            )

        client = Client(HTTP_HOST="127.0.0.1")
        client.post("/login/", {"username": "conc_admin", "password": "Password123!"})

        # Same idempotency_key posted twice -> only 1 payment recorded
        idem_payload = {
            "farmer_id": str(fid),
            "payment_date": today_str,
            "period_start": today_str,
            "period_end": today_str,
            "total_amount": "300.00",
            "payment_method": "Cash",
            "idempotency_key": "idem-key-001",
        }
        r1 = client.post("/payments-dues/add/", idem_payload).json()
        r2 = client.post("/payments-dues/add/", idem_payload).json()
        self.assertTrue(r1["ok"])
        self.assertTrue(r2["ok"])
        self.assertTrue(r2.get("deduplicated"))
        self.assertEqual(r1["payment"]["db_id"], r2["payment"]["db_id"])
        self.assertEqual(coredb.get_total_outstanding(self.coop_id), Decimal("500.00"))

        # Cross-tenant guard on quality test_add: conc_admin cannot create test for other_coop's farmer
        other_fid, _ = coredb.create_farmer(
            self.other_coop_id, "Foreign Farmer", "9807777777", "Lalitpur", self.other_admin_id
        )
        qt_cross = client.post("/fat-snf-test/add/", {
            "farmer_id": str(other_fid),
            "tested_at": f"{today_str}T08:00",
            "entry_method": "DIRECT_SNF",
            "fat": "4.5",
            "snf": "8.5",
        })
        self.assertEqual(qt_cross.status_code, 400)
        self.assertFalse(qt_cross.json()["ok"])

    def test_quality_test_backfills_only_unpriced_collections(self):
        fid, _ = coredb.create_farmer(self.coop_id, "Backfill Farmer", "9806666666", "Banepa", self.admin_id)
        other_fid, _ = coredb.create_farmer(
            self.other_coop_id, "Other Coop Farmer", "9805555555", "Bhaktapur", self.other_admin_id
        )
        today_str = timezone.localdate().isoformat()
        yesterday_str = (timezone.localdate() - datetime.timedelta(days=1)).isoformat()

        # Set active rate: Fat=8.00, SNF=5.00 => at 4% Fat & 8% SNF => NPR 72.00/L
        coredb.set_rate(self.coop_id, Decimal("8.00"), Decimal("5.00"), today_str, self.admin_id)

        # 1) Collection recorded BEFORE any quality test -> unpriced (NULL)
        unpriced_col_id, _ = coredb.create_collection(
            self.coop_id, fid, today_str, "Morning", Decimal("10.00"),
            None, "MANUAL", None, None, None, None, None, None, None, None, self.admin_id
        )
        # 2) Already-priced collection -> must NOT be overwritten
        priced_col_id, _ = coredb.create_collection(
            self.coop_id, fid, yesterday_str, "Morning", Decimal("5.00"),
            None, "DIRECT_SNF", Decimal("3.50"), Decimal("7.50"), None,
            None, Decimal("8.00"), Decimal("5.00"), Decimal("65.50"), Decimal("327.50"), self.admin_id
        )
        # 3) Other cooperative's unpriced collection -> must NOT be touched (tenant isolation)
        other_col_id, _ = coredb.create_collection(
            self.other_coop_id, other_fid, today_str, "Morning", Decimal("8.00"),
            None, "MANUAL", None, None, None, None, None, None, None, None, self.other_admin_id
        )

        # Before quality test: only the already-priced collection appears in payment summary
        before_summary = coredb.get_payment_summary(self.coop_id, yesterday_str, today_str)
        self.assertEqual(len(before_summary), 1)
        self.assertEqual(Decimal(str(before_summary[0]["total_payable"])), Decimal("327.50"))

        # Record quality test via endpoint
        client = Client(HTTP_HOST="127.0.0.1")
        client.post("/login/", {"username": "conc_admin", "password": "Password123!"})
        resp = client.post("/fat-snf-test/add/", {
            "farmer_id": str(fid),
            "tested_at": f"{today_str}T10:00",
            "entry_method": "DIRECT_SNF",
            "fat": "4.00",
            "snf": "8.00",
        })
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["updated_collections"], 1)

        # Unpriced collection is now priced at 72.00/L * 10L = 720.00
        col_after = coredb.get_collection(self.coop_id, unpriced_col_id)
        self.assertEqual(col_after["quality_test_id"], data["test_id"])
        self.assertEqual(Decimal(str(col_after["rate_per_litre"])), Decimal("72.00"))
        self.assertEqual(Decimal(str(col_after["total_amount"])), Decimal("720.00"))

        # Already-priced collection stayed untouched
        priced_after = coredb.get_collection(self.coop_id, priced_col_id)
        self.assertEqual(Decimal(str(priced_after["rate_per_litre"])), Decimal("65.50"))
        self.assertEqual(Decimal(str(priced_after["total_amount"])), Decimal("327.50"))

        # Other cooperative's unpriced collection stayed NULL
        other_after = coredb.get_collection(self.other_coop_id, other_col_id)
        self.assertIsNone(other_after["total_amount"])

        # Payment summary now includes both collections: 327.50 + 720.00 = 1047.50
        after_summary = coredb.get_payment_summary(self.coop_id, yesterday_str, today_str)
        self.assertEqual(Decimal(str(after_summary[0]["total_payable"])), Decimal("1047.50"))

    def test_farmer_phone_unique_per_cooperative(self):
        client = Client(HTTP_HOST="127.0.0.1")
        client.post("/login/", {"username": "conc_admin", "password": "Password123!"})

        # Non-10-digit phone numbers -> blocked on add and edit
        for bad_phone in ("984346784", "98434678455", "+9779843467845", "98434abc45"):
            rb = client.post("/farmers/add/", {
                "full_name": "Bad Phone",
                "phone": bad_phone,
                "address": "Banepa",
            }).json()
            self.assertFalse(rb["ok"])
            self.assertIn("10 digits", rb["error"])

        # First farmer succeeds
        r1 = client.post("/farmers/add/", {
            "full_name": "Saurav",
            "phone": "9843467845",
            "address": "Mahendra Highway",
        }).json()
        self.assertTrue(r1["ok"])
        f1_id = r1["farmer_id"]

        # Same name + same address + SAME phone in same coop -> blocked
        r_dup = client.post("/farmers/add/", {
            "full_name": "Saurav",
            "phone": "9843467845",
            "address": "Mahendra Highway",
        }).json()
        self.assertFalse(r_dup["ok"])
        self.assertIn("phone number", r_dup["error"].lower())

        # Same name + same address + DIFFERENT phone -> allowed
        r2 = client.post("/farmers/add/", {
            "full_name": "Saurav",
            "phone": "9843467846",
            "address": "Mahendra Highway",
        }).json()
        self.assertTrue(r2["ok"])
        f2_id = r2["farmer_id"]

        # Editing f2 to use f1's phone -> blocked
        r_edit_dup = client.post(f"/farmers/{f2_id}/edit/", {
            "full_name": "Saurav",
            "phone": "9843467845",
            "address": "Mahendra Highway",
        }).json()
        self.assertFalse(r_edit_dup["ok"])
        self.assertIn("phone number", r_edit_dup["error"].lower())

        # Editing f1 while keeping its own phone -> allowed
        r_edit_same = client.post(f"/farmers/{f1_id}/edit/", {
            "full_name": "Saurav Karki",
            "phone": "9843467845",
            "address": "Mahendra Highway",
        }).json()
        self.assertTrue(r_edit_same["ok"])

        # Same phone in a DIFFERENT cooperative -> allowed (tenant isolation)
        other_fid, _ = coredb.create_farmer(
            self.other_coop_id, "Saurav", "9843467845", "Mahendra Highway", self.other_admin_id
        )
        self.assertIsNotNone(other_fid)






