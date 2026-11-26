# Database Documentation — DairyTrack

## 1. Database Strategy & Architecture

- **Target DBMS:** MySQL (local instance)
- **Python Driver:** `mysqlclient` (`2.3.2`)
- **Query Method:** **Parameterized Raw SQL only** for all cooperative business data.
- **Django Internal Tables:** Django's built-in authentication/session/admin tables (e.g., `auth_user`, `django_session`) may use Django's standard mechanisms where appropriate.

### Current Configuration Status
- `mysqlclient 2.3.2` is installed in `venv`.
- `config/settings.py` currently retains the default Django `sqlite3` placeholder from `django-admin startproject config .`.
- No MySQL database or SQL tables have been created yet; MySQL setup and DDL implementation are scheduled for **Stage 3**.

---

## 2. Raw SQL & Integrity Rules

1. **No Django ORM for Business Data:** Do not define Django `models.Model` classes or ORM migrations for cooperative domain entities.
2. **Parameterized Queries Only:** All dynamic inputs must be passed via `%s` placeholders (e.g., `cursor.execute(query, [val1, val2])`) to prevent SQL injection.
3. **Decimal Precision:** Store quantities, fat/SNF readings, rates, and NPR monetary amounts using exact `DECIMAL` types (2 decimal places for financial amounts)—never `FLOAT`/`DOUBLE` for money.
4. **Transactions:** Use explicit database transactions (`START TRANSACTION` / `COMMIT` / `ROLLBACK` or `django.db.transaction.atomic`) for multi-step operations such as payment settlements and authorized corrections.
5. **Historical Preservation:** Never overwrite historical quality tests, pricing configurations, collection snapshots, or payment records.

---

## 3. Confirmed vs. Pending Database Decisions

### Confirmed Decisions
- MySQL will be the single relational database engine for DairyTrack.
- All business queries will use parameterized raw SQL.
- Farmers do not have user login accounts in the initial version.
- Milk types are **Cow** and **Buffalo**.
- Collection sessions are **Morning** and **Evening**.
- Fat and SNF are recorded periodically (not daily) and must be stored separately with test dates and historical retention.
- Each `milk_collections` record must preserve/reference the applicable quality test, applied rate, and calculated amount so past collections remain unaffected by newer tests or rate changes.
- Payments support flexible periods (daily, weekly, fortnightly, monthly, custom date ranges), partial payments, multiple payments, and outstanding balance tracking.
- Financial columns use two decimal places (NPR).
- Important modifications must be recorded in `audit_logs`.

### Pending Design Decisions (To Be Finalized in Stage 2)
1. **User & Role Schema (`users` vs `auth_user`):** Decide whether to extend Django's `auth_user` with a linked `user_profiles` / `staff_roles` table or maintain a dedicated `users` table mapped to Django auth.
2. **Session Representation (`collection_sessions`):** Decide whether `collection_sessions` warrants a separate lookup table or an `ENUM('morning', 'evening')` / `CHECK`-constrained column in `milk_collections`.
3. **Milk Rate Chart Structure (`milk_rates`):** Finalize exact pricing formula/chart structure (e.g., rate per fat/SNF unit vs fat+SNF grid ranges vs base rate + adjustments) once the cooperative's rate chart is confirmed.
4. **Quality Test Effective Policy (`milk_testing_schedules` & `milk_quality_tests`):** Confirm exact date-matching rules (e.g., whether a test applies from test date or next day, and whether tests are cooperative-wide, milk-type-specific, or farmer-specific).
5. **Duplicate Collection Rule:** Confirm whether `milk_collections` allows multiple entries per farmer per session/date (e.g., multiple cans) or enforces uniqueness with an explicit override.
6. **Payment-to-Collection Linking:** Confirm whether payments settle a `payment_period` summary, specific `milk_collections` rows, or a running farmer balance ledger to prevent double settlement.

---

## 4. Preliminary Entity Design

> **Status:** Preliminary planning only. No SQL `CREATE TABLE` statements have been finalized or executed yet. Exact column types, lengths, and indexes will be locked in Stage 2/3.

### 4.1 `users` *(or `user_profiles` linked to Django `auth_user` — Pending Decision)*
- **Purpose:** Store cooperative staff accounts, role assignments (`Admin`, `Operator`, `Accountant`), and account status.
- **Proposed Fields:** `id`, `username`, `full_name`, `role`, `phone`, `is_active`, `created_at`, `updated_at` (plus Django auth fields if linked/mapped).
- **Primary Key:** `id`
- **Foreign Keys:** If implemented as a profile table, `user_id` -> `auth_user(id)`.
- **Constraints:** `UNIQUE(username)`, valid role constraint (`Admin`, `Operator`, `Accountant`).

### 4.2 `farmers`
- **Purpose:** Store registered dairy cooperative farmers (suppliers).
- **Proposed Fields:** `id`, `farmer_code` (unique farmer ID), `full_name`, `address`, `phone`, `registration_date`, `status` (`active` / `inactive`), `created_at`, `updated_at`.
- **Primary Key:** `id`
- **Foreign Keys:** None (optionally `created_by` -> `users(id)`).
- **Constraints:** `UNIQUE(farmer_code)`, `NOT NULL` on `farmer_code`, `full_name`, `registration_date`, `status`.

### 4.3 `milk_types`
- **Purpose:** Reference table for supported milk types (`Cow`, `Buffalo`).
- **Proposed Fields:** `id`, `name` (`Cow`, `Buffalo`), `code`, `is_active`.
- **Primary Key:** `id`
- **Foreign Keys:** None.
- **Constraints:** `UNIQUE(name)`, `UNIQUE(code)`.

### 4.4 `collection_sessions` *(Conditional — Pending Justification)*
- **Purpose:** Reference table for collection sessions (`Morning`, `Evening`) **only if** a separate table is justified (e.g., storing configurable cutoff times or display order); otherwise handled via a constrained column on `milk_collections`.
- **Proposed Fields (if used):** `id`, `name` (`Morning`, `Evening`), `code`, `display_order`.
- **Primary Key:** `id`
- **Foreign Keys:** None.
- **Constraints:** `UNIQUE(name)`, `UNIQUE(code)`.

### 4.5 `milk_testing_schedules`
- **Purpose:** Store administrator-configured periodic quality testing schedules (weekly, 15-day, monthly, or custom intervals) with effective dates.
- **Proposed Fields:** `id`, `schedule_name`, `schedule_type` (`weekly`, `biweekly`/`15_days`, `monthly`, `custom`), `interval_days`, `effective_from`, `effective_to`, `is_active`, `configured_by`, `created_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `configured_by` -> `users(id)`.
- **Constraints:** `interval_days > 0`, `effective_from <= effective_to` (when `effective_to` is set).

### 4.6 `milk_quality_tests`
- **Purpose:** Store historical periodic fat and SNF test results without overwriting past records. *(Scope—farmer-level vs milk-type-level vs batch—pending Stage 2 confirmation.)*
- **Proposed Fields:** `id`, `farmer_id` *(if farmer-specific, TBD)*, `milk_type_id`, `schedule_id`, `test_date`, `fat_percentage`, `snf_percentage`, `effective_from`, `effective_to`, `recorded_by`, `remarks`, `created_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `farmer_id` -> `farmers(id)` *(TBD)*, `milk_type_id` -> `milk_types(id)`, `schedule_id` -> `milk_testing_schedules(id)`, `recorded_by` -> `users(id)`.
- **Constraints:** `fat_percentage > 0`, `snf_percentage > 0`, non-negative/valid date range, immutable history policy (corrections audited).

### 4.7 `milk_rates`
- **Purpose:** Store configurable and historical milk pricing rules based on fat and SNF, separated by milk type where required.
- **Proposed Fields:** `id`, `milk_type_id`, `rate_name`, `pricing_rule_details` *(exact fields such as base/fat/SNF rates or min/max ranges pending Stage 2 rate-chart confirmation)*, `effective_from`, `effective_to`, `is_active`, `created_by`, `created_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `milk_type_id` -> `milk_types(id)`, `created_by` -> `users(id)`.
- **Constraints:** Non-negative rate values, valid `effective_from` / `effective_to` date range.

### 4.8 `milk_collections`
- **Purpose:** Record individual milk collection entries while preserving traceable snapshots of the applicable quality test, rate, and calculated NPR amount.
- **Proposed Fields:** `id`, `farmer_id`, `collection_date`, `session_id` (or `session` enum), `milk_type_id`, `quantity_litres`, `quality_test_id`, `applicable_fat`, `applicable_snf`, `rate_id`, `applied_rate`, `total_amount`, `recorded_by`, `payment_period_id` *(nullable until settled, TBD)*, `created_at`, `updated_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `farmer_id` -> `farmers(id)`, `milk_type_id` -> `milk_types(id)`, `quality_test_id` -> `milk_quality_tests(id)`, `rate_id` -> `milk_rates(id)`, `recorded_by` -> `users(id)` (plus `session_id` -> `collection_sessions(id)` if used).
- **Constraints:** `quantity_litres > 0`, `applied_rate >= 0`, `total_amount >= 0` (`DECIMAL(10,2)`), `NOT NULL` on core reference fields. *(Duplicate-entry constraint pending Stage 2 workflow validation.)*

### 4.9 `payment_periods`
- **Purpose:** Define flexible settlement periods (daily, weekly, fortnightly, monthly, or custom date ranges) for calculating and settling farmer earnings.
- **Proposed Fields:** `id`, `period_name`, `period_type` (`daily`, `weekly`, `fortnightly`, `monthly`, `custom`), `start_date`, `end_date`, `status` (`open`, `closed`, `settled`), `created_by`, `created_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `created_by` -> `users(id)`.
- **Constraints:** `start_date <= end_date`, `NOT NULL` on dates and `status`.

### 4.10 `farmer_payments`
- **Purpose:** Record full, partial, and multiple payment transactions made to farmers and track balances without overwriting prior transactions.
- **Proposed Fields:** `id`, `farmer_id`, `payment_period_id`, `total_earned_amount`, `amount_paid`, `balance_after_payment`, `payment_date`, `payment_method`, `reference_note`, `recorded_by`, `created_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `farmer_id` -> `farmers(id)`, `payment_period_id` -> `payment_periods(id)`, `recorded_by` -> `users(id)`.
- **Constraints:** `amount_paid > 0`, `balance_after_payment >= 0`, two-decimal `DECIMAL` precision, application/DB safeguards preventing overpayment or duplicate settlement.

### 4.11 `audit_logs`
- **Purpose:** Maintain an immutable audit trail of important actions, configuration updates, and authorized corrections to protected records.
- **Proposed Fields:** `id`, `user_id`, `action_type`, `target_table`, `target_record_id`, `old_values`, `new_values`, `reason`, `performed_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `user_id` -> `users(id)`.
- **Constraints:** `NOT NULL` on `user_id`, `action_type`, `target_table`, `performed_at`; append-only (no updates or deletes).
