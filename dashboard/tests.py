"""
DairyTrack automated backend and MySQL integration tests.

Tests cover:
  - Task 1: Future-date restrictions and Asia/Kathmandu local-date handling
            in Daily Milk Collection and Farmer Payment Management.
"""

import datetime
import json
from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.db import connection
from django.test import Client, TestCase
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
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_coop      (cooperative_id),
        UNIQUE KEY uq_auth_user (auth_user_id),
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

    def test_reports_page_renders_and_all_nine_categories_succeed(self):
        page_resp = self.client.get("/reports/")
        self.assertEqual(page_resp.status_code, 200)
        html = page_resp.content.decode("utf-8")
        for label in [
            "Daily Milk Collection Report",
            "Weekly Collection Report",
            "Monthly Collection Report",
            "Custom Date Range Report",
            "Farmer-wise Collection Statement",
            "Farmer-wise Payment Statement",
            "Payment Summary Report",
            "Outstanding Dues Report",
            "Fat &amp; SNF Quality Analysis",
        ]:
            self.assertIn(label, html)
        self.assertIn("Export CSV", html)
        self.assertIn("Export PDF", html)
        self.assertIn("Print", html)

        categories = [
            "daily_collection",
            "weekly_collection",
            "monthly_collection",
            "custom_collection",
            "farmer_collection",
            "farmer_payment",
            "payment_summary",
            "outstanding_dues",
            "quality_analysis",
        ]
        for cat in categories:
            resp = self.client.get(
                f"/reports/data/?report={cat}&start=2026-08-01&end={self.nov_d2}"
            )
            self.assertEqual(resp.status_code, 200, f"Failed on category {cat}: {resp.content}")
            data = resp.json()
            self.assertTrue(data["ok"])
            self.assertEqual(data["report"]["report_type"], cat)
            self.assertTrue(len(data["report"]["sections"]) >= 1)

    def test_historical_snapshot_and_morning_evening_comparison(self):
        # Verify August custom range preserves old snapshot (4.00% Fat, 8.00% SNF, 66.00 Rate/L, 660.00 Total)
        resp = self.client.get(
            f"/reports/data/?report=custom_collection&start=2026-08-01&end=2026-08-31&farmer_id={self.f1_id}"
        )
        self.assertEqual(resp.status_code, 200)
        rep = resp.json()["report"]
        entries_sec = [s for s in rep["sections"] if s["id"] == "collection_entries"][0]
        self.assertEqual(len(entries_sec["rows"]), 1)
        row = entries_sec["rows"][0]
        self.assertEqual(row[4], "10.00")
        self.assertEqual(row[5], "4.00%")
        self.assertEqual(row[6], "8.00%")
        self.assertEqual(row[7], "66.00")
        self.assertEqual(row[8], "660.00")

        # Morning vs Evening across all dates:
        # Morning: Sita Aug (10L, 660) + Hari today (15L, 1506.90) = 25.00 L, 2 entries, NPR 2166.90
        # Evening: Sita nov_d1 (20L, 2280) + Gita today (5L, 500) = 25.00 L, 2 entries, NPR 2780.00
        resp_all = self.client.get(
            f"/reports/data/?report=custom_collection&start=2026-08-01&end={self.nov_d2}"
        )
        comp = resp_all.json()["report"]["comparison"]
        self.assertEqual(comp["morning"]["count"], 2)
        self.assertEqual(comp["morning"]["litres_str"], "25.00")
        self.assertEqual(comp["morning"]["payable_str"], "2166.90")
        self.assertEqual(comp["evening"]["count"], 2)
        self.assertEqual(comp["evening"]["litres_str"], "25.00")
        self.assertEqual(comp["evening"]["payable_str"], "2780.00")
        self.assertEqual(comp["total"]["litres_str"], "50.00")
        self.assertEqual(comp["total"]["payable_str"], "4946.90")

    def test_payment_statement_and_outstanding_dues_accuracy(self):
        # Sita's payment statement for [nov_d1 .. nov_d2]:
        # Opening before nov_d1: Aug collection (660.00) - Aug payment (300.00) = 360.00
        # Current earnings [nov_d1..nov_d2]: 2280.00
        # Payments received in [nov_d1..nov_d2]: 1000.00
        # Remaining outstanding across all collections <= nov_d2: 660 + 2280 - (300 + 1000) = 1640.00
        resp = self.client.get(
            f"/reports/data/?report=farmer_payment&start={self.nov_d1}&end={self.nov_d2}&farmer_id={self.f1_id}"
        )
        self.assertEqual(resp.status_code, 200)
        rep = resp.json()["report"]
        ledger = [s for s in rep["sections"] if s["id"] == "farmer_payment_ledger"][0]
        self.assertEqual(len(ledger["rows"]), 1)
        r = ledger["rows"][0]
        self.assertEqual(r[2], "360.00")   # Opening balance
        self.assertEqual(r[3], "0.00")     # Prev unpaid after Aug was settled by nov_d2 combined payment
        self.assertEqual(r[4], "2280.00")  # Period earnings
        self.assertEqual(r[5], "1000.00")  # Payments received
        self.assertEqual(r[6], "1640.00")  # Remaining outstanding

        # Outstanding dues report: Paid (Gita 0 due), Partially Paid (Sita 1640 due), Unpaid (Hari 1506.90 due)
        dues_resp = self.client.get(
            f"/reports/data/?report=outstanding_dues&start=2026-08-01&end={self.nov_d2}"
        )
        dues_sec = dues_resp.json()["report"]["sections"][0]
        by_name = {row[1]: row for row in dues_sec["rows"]}
        self.assertEqual(by_name["Sita Maya"][6], "1640.00")
        self.assertEqual(by_name["Sita Maya"][7], "Partially Paid")
        self.assertEqual(by_name["Sita Maya"][3], self.nov_d1)  # Oldest unpaid is nov_d1 since Aug is paid!
        self.assertEqual(by_name["Hari Prasad"][6], "1506.90")
        self.assertEqual(by_name["Hari Prasad"][7], "Unpaid")
        self.assertEqual(by_name["Hari Prasad"][3], self.nov_d2)
        self.assertEqual(by_name["Gita Devi"][6], "0.00")
        self.assertEqual(by_name["Gita Devi"][7], "Paid")

    def test_cooperative_isolation_enforced(self):
        # Coop A reports must never include Coop B's Secret Farmer B or 4500.00
        resp = self.client.get(
            f"/reports/data/?report=outstanding_dues&start=2026-08-01&end={self.nov_d2}"
        )
        payload_text = json.dumps(resp.json())
        self.assertNotIn("Secret Farmer B", payload_text)
        self.assertNotIn("4500.00", payload_text)

        # Passing Coop B's farmer_id must be rejected with 400
        bad_resp = self.client.get(
            f"/reports/data/?report=farmer_collection&start=2026-08-01&end={self.nov_d2}&farmer_id={self.fb_id}"
        )
        self.assertEqual(bad_resp.status_code, 400)
        self.assertFalse(bad_resp.json()["ok"])

    def test_csv_and_pdf_exports_for_all_categories(self):
        for cat in [
            "daily_collection",
            "weekly_collection",
            "monthly_collection",
            "custom_collection",
            "farmer_collection",
            "farmer_payment",
            "payment_summary",
            "outstanding_dues",
            "quality_analysis",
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


