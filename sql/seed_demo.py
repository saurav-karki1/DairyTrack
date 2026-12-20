"""
Seed a ready-to-present DairyTrack demo cooperative (idempotent).

Runs only when SEED_DEMO_DATA is true AND DEMO_ADMIN_EMAIL /
DEMO_ADMIN_PASSWORD are set (Railway Variables). The password is never
committed to Git. If the demo admin already exists, this exits without
changing anything, so redeploys are safe.

Creates: 1 cooperative + admin, an active milk rate, 6 farmers, a week of
fat/SNF tests and morning/evening collections (priced with the app's own
formulas), and partial payments for the first three farmers so the
payments/dues and reports pages have real numbers on day one.
"""
import os
import sys
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth.hashers import make_password  # noqa: E402
from django.db import transaction  # noqa: E402
from django.utils import timezone  # noqa: E402

from core import db as coredb  # noqa: E402
from core.calculations import calculate_rate_per_litre, calculate_total_amount  # noqa: E402

FAT_UNIT_RATE = Decimal("9.00")
SNF_UNIT_RATE = Decimal("4.00")

# name, phone, address, base morning litres, fat %, snf %
FARMERS = [
    ("Ram Bahadur Tamang", "9841001001", "Banepa, Kavre", "12.50", "4.20", "8.10"),
    ("Sita Devi Sharma", "9841001002", "Panauti, Kavre", "9.00", "4.00", "8.00"),
    ("Krishna Prasad Adhikari", "9841001003", "Dhulikhel, Kavre", "15.00", "4.40", "8.30"),
    ("Maya Gurung", "9841001004", "Namobuddha, Kavre", "7.50", "3.90", "7.90"),
    ("Bikash Shrestha", "9841001005", "Banepa, Kavre", "11.00", "4.10", "8.20"),
    ("Anita Karki", "9841001006", "Panchkhal, Kavre", "8.50", "4.30", "8.10"),
]


def main():
    if os.environ.get("SEED_DEMO_DATA", "").strip().lower() not in ("1", "true", "yes"):
        print("SEED_DEMO_DATA not enabled; skipping demo seed.")
        return
    email = os.environ.get("DEMO_ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("DEMO_ADMIN_PASSWORD", "")
    if not email or not password:
        print("DEMO_ADMIN_EMAIL / DEMO_ADMIN_PASSWORD not set; skipping demo seed.")
        return
    if coredb.auth_user_exists(email):
        print(f"Demo admin {email} already exists; skipping demo seed.")
        return

    today = timezone.localdate()
    start = today - timedelta(days=6)

    with transaction.atomic():
        auth_user_id = coredb.create_auth_user(
            email, make_password(password), "Demo Admin"
        )
        coop_id = coredb.create_cooperative(
            "Himalaya Dairy Cooperative (Demo)", "011-660123", "Banepa, Kavre, Nepal"
        )
        admin_id = coredb.create_admin_account(coop_id, auth_user_id, "Demo Admin")
        rate_id = coredb.set_rate(
            coop_id, FAT_UNIT_RATE, SNF_UNIT_RATE, start.isoformat(), admin_id
        )

        farmer_ids = []
        totals = {}  # farmer_id -> total amount of collections up to 2 days ago
        for idx, (name, phone, address, base_qty, fat_s, snf_s) in enumerate(FARMERS):
            farmer_id, _code = coredb.create_farmer(
                coop_id, name, phone, address, admin_id
            )
            farmer_ids.append(farmer_id)
            totals[farmer_id] = Decimal("0.00")
            fat, snf = Decimal(fat_s), Decimal(snf_s)
            rate_per_litre = calculate_rate_per_litre(
                fat, snf, FAT_UNIT_RATE, SNF_UNIT_RATE
            )
            for day_offset in range(7):
                day = start + timedelta(days=day_offset)
                # Small deterministic day-to-day variation, no randomness.
                wobble = Decimal((day_offset + idx) % 3 - 1) * Decimal("0.50")
                test_id = coredb.create_quality_test(
                    coop_id,
                    farmer_id,
                    f"{day.isoformat()} 06:30:00",
                    "DIRECT_SNF",
                    fat,
                    snf,
                    None,
                    admin_id,
                )
                sessions = [("Morning", Decimal(base_qty) + wobble)]
                if (day_offset + idx) % 2 == 0:
                    sessions.append(
                        ("Evening", (Decimal(base_qty) * Decimal("0.60")).quantize(Decimal("0.01")))
                    )
                for session, qty in sessions:
                    total = calculate_total_amount(rate_per_litre, qty)
                    coredb.create_collection(
                        coop_id, farmer_id, day.isoformat(), session,
                        qty, test_id, "DIRECT_SNF",
                        fat, snf, None,
                        rate_id, FAT_UNIT_RATE, SNF_UNIT_RATE,
                        rate_per_litre, total, admin_id,
                    )
                    if day <= today - timedelta(days=2):
                        totals[farmer_id] += total

    # Partial payments (outside the seed transaction; each payment is its
    # own atomic FIFO allocation) so dues/reports show paid + outstanding.
    pay_period_end = today - timedelta(days=2)
    for farmer_id in farmer_ids[:3]:
        amount = (totals[farmer_id] * Decimal("0.60")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if amount > 0:
            coredb.record_farmer_payment(
                coop_id, farmer_id, pay_period_end.isoformat(),
                start.isoformat(), pay_period_end.isoformat(),
                amount, "Bank Transfer", "DEMO-PAY", "Demo seed payment", admin_id,
            )

    print(
        f"Demo seed complete: cooperative={coop_id}, farmers={len(farmer_ids)}, "
        f"login email={email} (password from DEMO_ADMIN_PASSWORD)."
    )


if __name__ == "__main__":
    main()
