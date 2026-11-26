# Database Documentation — DairyTrack

## 1. Multi-Tenant Database Architecture

- **Target DBMS:** MySQL (local instance)
- **Python Driver:** `mysqlclient` (`2.3.2`)
- **Query Method:** **Parameterized Raw SQL only** (`%s` placeholders) for all cooperative business data.
- **Django Framework Tables:** Django's built-in authentication/session tables (`auth_user`, `django_session`, etc.) may use Django's standard mechanisms where appropriate.
- **Tenant Isolation Model:** Shared database, shared schema with **`cooperative_id` foreign keys** on every business table. Every business query must filter by the authenticated user's `cooperative_id` on the server side.

### Current Configuration Status
- `mysqlclient 2.3.2` is installed in `venv`.
- `config/settings.py` retains the default Django `sqlite3` placeholder from initialization.
- **No MySQL tables or Django migrations have been created yet.** Schema implementation is scheduled for Stage 3 after Stage 2 design sign-off.

---

## 2. Raw SQL & Data Integrity Guidelines

1. **No Django ORM for Business Data:** Do not create Django `models.Model` classes or ORM queries/migrations for cooperative business entities.
2. **Parameterized Queries Only:** Always pass dynamic parameters safely via `%s` placeholders to prevent SQL injection.
3. **Mandatory Tenant Filtering:** All `SELECT`, `UPDATE`, and `DELETE` queries on cooperative data must include `cooperative_id = %s` in the `WHERE` clause (never rely solely on record `id`).
4. **Explicit Transactions:** Wrap cooperative registration (`cooperatives` + initial admin user), payment settlements, and authorized corrections in atomic transactions (`START TRANSACTION` / `COMMIT` / `ROLLBACK` or `django.db.transaction.atomic`).
5. **Decimal Precision:** Use `DECIMAL` columns (2 decimal places for NPR financial totals and rates) rather than `FLOAT`/`DOUBLE`.
6. **Historical Preservation:** Never overwrite past quality tests, pricing rules, collection snapshots, or payment transactions.

---

## 3. Decision Status Overview

### APPROVED Decisions
- Multi-tenant architecture: independent `cooperatives` with strict server-side `cooperative_id` isolation.
- Single-administrator-per-cooperative authentication: one login system (username or email + password) and one transactional registration flow creating a cooperative and its initial Administrator.
- Each administrator account belongs to **exactly one** cooperative; employees and farmers do not have login accounts in the initial version (no role-based authentication required).
- One common milk product for pricing purposes (**cow/buffalo-specific pricing is NOT required**).
- Both **rate-chart** and **mathematical-formula** pricing methods are approved and must be configurable without modifying source code.
- Quality testing is **manually initiated** on flexible intervals and can establish a new pricing period.
- Collection sessions are `Morning` and `Evening`.
- Financial amounts use NPR with two decimal places, supporting flexible payment periods, full/partial/multiple payments, and audit logs.

### PENDING Decisions (To Be Finalized in Stage 2)
1. **Administrator Auth & Employee Record Schema:** Confirm how the cooperative Administrator account links to Django's `auth_user` (supporting unique username/email login and `cooperative_id`) and define the `employees` table for non-login cooperative staff records.
2. **Quality-Testing Inputs & Validity Rules:** Clarify exact laboratory columns (`fat_percentage`, `snf_percentage`, `lactometer_reading`), any derived calculation formula, and how a test establishes/closes a pricing or validity period.
3. **Rate-Chart & Mathematical-Formula Schema:** Design the exact tables/columns needed to store both rate-chart grids/tiers and formula coefficients/parameters without code changes.
4. **`collection_sessions` Representation:** Decide whether `collection_sessions` requires a dedicated lookup table or an `ENUM('Morning', 'Evening')` / `CHECK`-constrained column in `milk_collections`.
5. **Duplicate Collection Rule:** Confirm whether multiple entries per farmer per date/session are allowed or constrained.
6. **Payment-to-Collection Linking:** Confirm how `farmer_payments` links to `payment_periods` and/or `milk_collections` to prevent double settlement cleanly.

### FUTURE Enhancements (Out of Initial Schema Scope)
- Farmer portal / login credentials table.
- Online payment gateway transaction references.
- Multi-branch or inter-cooperative federation tables.

---

## 4. Proposed Multi-Tenant Entities *(Preliminary — No SQL Tables Created Yet)*

### 4.1 `cooperatives` *(APPROVED Core Tenant Entity)*
- **Purpose:** Store registered dairy cooperatives (tenants).
- **Proposed Fields:** `id`, `name`, `registration_number` *(optional/TBD)*, `address`, `phone`, `email`, `status` (`active` / `inactive`), `created_at`, `updated_at`.
- **Primary Key:** `id`
- **Foreign Keys:** None.
- **Constraints:** `NOT NULL` on `name`, `status`; unique identifier constraints TBD.

### 4.2 `users` / `administrator_accounts` *(Linked to Django `auth_user` — Exact Integration PENDING)*
- **Purpose:** Associate each cooperative's Administrator login account with **exactly one** cooperative, supporting username or email login and active/inactive status. *(Non-login cooperative staff will be stored separately as `employees` records managed by the Administrator.)*
- **Proposed Fields:** `id`, `auth_user_id` *(if extending `auth_user`)*, `cooperative_id`, `full_name`, `phone`, `is_active`, `created_at`, `updated_at` (with `username`, `email`, hashed `password` in `auth_user`).
- **Primary Key:** `id`
- **Foreign Keys:** `cooperative_id` -> `cooperatives(id)`, `auth_user_id` -> `auth_user(id)` *(if profile pattern is chosen)*.
- **Constraints:** `UNIQUE(username)`, `UNIQUE(email)` *(for unambiguous username/email login)*, `UNIQUE(cooperative_id)` *(single-administrator-per-cooperative)*, `NOT NULL` on `cooperative_id`.

### 4.3 `farmers`
- **Purpose:** Store farmer records isolated per cooperative.
- **Proposed Fields:** `id`, `cooperative_id`, `farmer_code`, `full_name`, `address`, `phone`, `registration_date`, `status` (`active` / `inactive`), `created_by`, `created_at`, `updated_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `cooperative_id` -> `cooperatives(id)`, `created_by` -> `users(id)`.
- **Constraints:** `UNIQUE(cooperative_id, farmer_code)` (farmer IDs unique within each cooperative).

### 4.4 `milk_quality_tests` *(Exact Lab Fields & Validity Rules PENDING DESIGN)*
- **Purpose:** Store manually initiated, historical quality test readings per cooperative without overwriting past records.
- **Proposed Fields:** `id`, `cooperative_id`, `farmer_id` *(if farmer-specific, TBD)*, `test_date`, `fat_reading`, `snf_reading`, `lactometer_reading` *(PENDING)*, `pricing_period_effective_from` *(PENDING)*, `notes`, `recorded_by`, `created_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `cooperative_id` -> `cooperatives(id)`, `farmer_id` -> `farmers(id)` *(TBD)*, `recorded_by` -> `users(id)`.
- **Constraints:** Non-negative/valid lab measurement checks (exact ranges PENDING DESIGN); append/audit policy preserving history.

### 4.5 `milk_rates` / Pricing Configurations *(Exact Chart & Formula Schema PENDING DESIGN)*
- **Purpose:** Store cooperative-specific pricing configurations for the single common milk product, supporting both rate-chart and mathematical-formula methods with historical preservation.
- **Proposed Fields:** `id`, `cooperative_id`, `config_name`, `pricing_method` (`rate_chart` / `formula`), `configuration_details` *(chart entries or formula parameters — PENDING)*, `effective_from`, `effective_to`, `is_active`, `created_by`, `created_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `cooperative_id` -> `cooperatives(id)`, `created_by` -> `users(id)`.
- **Constraints:** Valid `pricing_method`, non-negative pricing values, valid effective date ranges. *(Note: `milk_types` is not required for pricing since cow/buffalo-specific pricing is not required.)*

### 4.6 `collection_sessions` *(Conditional — Pending Justification)*
- **Purpose:** Optional lookup table for `Morning` and `Evening` sessions if metadata/cutoffs are needed; otherwise modeled as a constrained column on `milk_collections`.
- **Proposed Fields (if used):** `id`, `name` (`Morning`, `Evening`), `display_order`.
- **Primary Key / Constraints:** `id`, `UNIQUE(name)`.

### 4.7 `milk_collections`
- **Purpose:** Record cooperative-scoped milk collections for the common milk product while preserving applied quality readings, applied rate, and calculated NPR amount.
- **Proposed Fields:** `id`, `cooperative_id`, `farmer_id`, `collection_date`, `session` (`Morning` / `Evening`), `quantity`, `quality_test_id` *(nullable/traceable TBD)*, `applied_fat`, `applied_snf`, `rate_config_id`, `applied_rate`, `total_amount` (`DECIMAL(10,2)`), `recorded_by`, `created_at`, `updated_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `cooperative_id` -> `cooperatives(id)`, `farmer_id` -> `farmers(id)`, `quality_test_id` -> `milk_quality_tests(id)`, `rate_config_id` -> `milk_rates(id)`, `recorded_by` -> `users(id)`.
- **Constraints:** `quantity > 0`, `applied_rate >= 0`, `total_amount >= 0`, matching `cooperative_id` integrity across referenced farmer/test/rate records.

### 4.8 `payment_periods`
- **Purpose:** Define cooperative-scoped flexible settlement periods (daily, weekly, fortnightly, monthly, custom start/end dates).
- **Proposed Fields:** `id`, `cooperative_id`, `period_name`, `period_type`, `start_date`, `end_date`, `status` (`open`, `closed`, `settled`), `created_by`, `created_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `cooperative_id` -> `cooperatives(id)`, `created_by` -> `users(id)`.
- **Constraints:** `start_date <= end_date`, `NOT NULL` on `cooperative_id`, `start_date`, `end_date`, `status`.

### 4.9 `farmer_payments`
- **Purpose:** Record cooperative-scoped full, partial, and multiple farmer payment transactions and remaining outstanding balances.
- **Proposed Fields:** `id`, `cooperative_id`, `farmer_id`, `payment_period_id`, `total_earned` (`DECIMAL(10,2)`), `amount_paid` (`DECIMAL(10,2)`), `outstanding_balance` (`DECIMAL(10,2)`), `payment_date`, `payment_method`, `reference_note`, `recorded_by`, `created_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `cooperative_id` -> `cooperatives(id)`, `farmer_id` -> `farmers(id)`, `payment_period_id` -> `payment_periods(id)`, `recorded_by` -> `users(id)`.
- **Constraints:** `amount_paid > 0`, `outstanding_balance >= 0`, transactional safeguards preventing overpayment or duplicate settlement.

### 4.10 `audit_logs`
- **Purpose:** Record important cooperative actions, pricing/test changes, and authorized record corrections per tenant.
- **Proposed Fields:** `id`, `cooperative_id`, `user_id`, `action_type`, `target_table`, `target_record_id`, `old_values`, `new_values`, `reason`, `performed_at`.
- **Primary Key:** `id`
- **Foreign Keys:** `cooperative_id` -> `cooperatives(id)`, `user_id` -> `users(id)`.
- **Constraints:** `NOT NULL` on `cooperative_id`, `user_id`, `action_type`, `target_table`, `performed_at`; append-only history.
