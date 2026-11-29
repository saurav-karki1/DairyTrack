# Changelog — DairyTrack

All notable changes to this project will be documented in this file.

## [0.10.3] - 2026-11-29 (Raw SQL Authentication & Explicit PBKDF2 Configuration)

### Changed
- **Native Raw SQL Authentication (`core/db.py`, `accounts/backends.py`, `accounts/views.py`, `config/settings.py`):**
  - Replaced `User.objects.filter(...)` and `User.objects.create_user(...)` in `accounts/views.py` with parameterised raw SQL helpers in `core/db.py` (`auth_user_exists`, `create_auth_user`, `get_auth_user_by_username`, `get_auth_user_by_id`, `update_auth_user_last_login`).
  - Added `accounts.backends.RawSQLAuthBackend` and configured `AUTHENTICATION_BACKENDS` in `config/settings.py` so `authenticate()` and session `get_user()` load `auth_user` rows via parameterised raw SQL while preserving Django's `check_password()` / `make_password()` and `@login_required` sessions.
  - Disconnected Django's default ORM `update_last_login` signal in `accounts/views.py` and updated `last_login` via `coredb.update_auth_user_last_login()`.
- **Explicit Password Hasher (`config/settings.py`):**
  - Explicitly configured `PASSWORD_HASHERS = ['django.contrib.auth.hashers.PBKDF2PasswordHasher']` (PBKDF2-SHA256), preserving full compatibility with existing `auth_user` accounts.
- **Automated Regression Tests (`dashboard/tests.py`):**
  - Added `RawSQLAuthAndWorkflowTests` covering `/register/`, `/login/`, `/logout/`, PBKDF2 hash verification, `last_login` updates, Farmer CRUD, Rate settings, Quality testing (`LACTO_CALC`), Milk Collection auto-calculation, and partial/full FIFO payments.

## [0.10.2] - 2026-11-29 (Official DairyTrack Logo Integration)

### Added
- **Official Logo PNG (`static/img/dairytrack-logo.png`, 1024×1024):** Integrated across the entire application:
  - **Auth pages (Login & Register):** Replaced hand-crafted inline SVG waterdrop with real logo image inside a white rounded card (`.brand-logo-wrap`) displayed on the dark-green brand panel. Uses `object-fit: contain` to preserve original aspect ratio.
  - **Sidebar:** Replaced hand-crafted SVG icon with the logo PNG (36×36, white background, `border-radius: 8px`) inside the existing `.sidebar-logo` container.
- **Favicon PNG (`static/img/favicon.png`, 256×256):** Extracted circular cow emblem from the official logo, linked in both `templates/accounts/base_auth.html` and `templates/base_app.html` as `type="image/png"` replacing the old `favicon.svg`.
- **CSS rules** (`static/css/auth.css`, `static/css/app.css`): Added `.brand-logo-wrap`, `.brand-logo-img`, `.sidebar-logo-img` with responsive breakpoints (900 px tablet, 600 px mobile hidden).
- **Updated tests** (`dashboard/tests.py`): `ProfileAndBrandingTests` updated to assert `dairytrack-logo.png` and `favicon.png` presence instead of old SVG selectors.

### Changed
- `templates/accounts/base_auth.html`: Favicon link → `favicon.png`; brand panel now uses `<img class="brand-logo-img">` inside `.brand-logo-wrap`.
- `templates/base_app.html`: Favicon link → `favicon.png`; sidebar logo div now contains `<img class="sidebar-logo-img">`.

## [0.10.1] - 2026-11-29 (Simplified Reports, My Profile Page & Favicon)

### Changed
- **Simplified Reports & Analytics (`/reports/`):** Streamlined `core/reports.py`, `core/pdf_export.py`, `dashboard/views.py`, `templates/dashboard/reports.html`, and `static/js/reports.js` to **4 approved report categories**:
  1. **Weekly Collection Report** (week selector, date-wise Morning/Evening breakdown, totals)
  2. **Monthly Collection Report** (month/year selectors, daily breakdown, farmer-wise totals, daily trend chart)
  3. **Custom Date Range Report** (historical start/end dates, farmer summary, date-wise details)
  4. **Payment Summary Report** (payment date range, payments received, period payable, cumulative outstanding including previous unpaid collections, transaction history, payment methods breakdown)
- **Removed** unused report categories (`daily_collection`, `farmer_collection`, `farmer_payment`, `outstanding_dues`, `quality_analysis`) and separate Morning vs Evening Comparison card.

### Added
- **Administrator Profile Page (`/profile/`):** Added `get_administrator_profile()` in `core/db.py`, `profile_view()` in `dashboard/views.py`, `templates/dashboard/profile.html`, and linked top-right `My Profile` menu item in `templates/base_app.html` to display registered administrator and cooperative details.
- **Browser Favicon:** Added `static/img/favicon.svg` and linked it in both `templates/accounts/base_auth.html` and `templates/base_app.html`.

## [0.10.0] - 2026-11-29 (Date Validation & Reports & Analytics Module)

### Added
- **Timezone & Future-Date Validation:**
  - Configured `TIME_ZONE = 'Asia/Kathmandu'` in `config/settings.py` and updated views to use `timezone.localdate()` / `timezone.localtime()`.
  - Added server-side `_validate_not_future_date()` in `dashboard/views.py` rejecting tomorrow and future dates across `collection_add`, `collection_edit`, and `payment_add` while allowing today and all historical backdated entries.
  - Added frontend `max="{{ today_date }}"` attributes and JS validation in `templates/dashboard/milk_collection.html`, `static/js/milk_collection.js`, `templates/dashboard/payments.html`, and `static/js/payments.js`.
- **Reports & Analytics Module (`/reports/`):**
  - Implemented `core/reports.py` using parameterized raw SQL (`%s`), `Decimal` + `ROUND_HALF_UP`, strict `cooperative_id` isolation, `milk_collections` snapshot preservation, and `payment_allocations` settlement math across all 9 categories: Daily Milk Collection, Weekly Collection, Monthly Collection, Custom Date Range, Farmer-wise Collection Statement, Farmer-wise Payment Statement, Payment Summary, Outstanding Dues, and Fat & SNF Quality Analysis, plus Morning vs Evening comparison.
  - Added dependency-free Landscape A4 PDF generator (`core/pdf_export.py`), UTF-8 BOM CSV export (`/reports/export/csv/`), JSON API (`/reports/data/`), and responsive UI (`templates/dashboard/reports.html`, `static/js/reports.js`) with Chart.js visualizations and `@media print` layout (`static/css/app.css`).
- **Automated Test Suite (`dashboard/tests.py`):**
  - Added 9 Django/MySQL integration tests covering Task 1 date validation (including UTC/NPT boundary) and Task 2 reports, historical snapshots, payment ledger accuracy, tenant isolation, and CSV/PDF exports.

## [0.9.0] - 2026-11-28 (Farmer Payment Management Module)

### Added
- Created `farmer_payments` and `payment_allocations` MySQL tables in `sql/schema.sql` and `sql/create_tables.py` supporting one-to-many payment settlements and multiple partial payments per collection with `CHECK (allocated_amount > 0)` and `UNIQUE(payment_id, milk_collection_id)`.
- Added `allocate_payment_fifo()` in `core/calculations.py` (`Decimal` + `ROUND_HALF_UP`) to settle oldest unpaid collections first and prevent overpayment.
- Added parameterized raw SQL helpers in `core/db.py` (`record_farmer_payment`, `get_farmer_unpaid_collections`, `get_payment_summary`, `get_payment`, `get_payment_allocations`, `get_payment_history`, `get_total_payments`, `get_total_outstanding`, `get_recent_payments`, `get_collection_paid_amount`) using `transaction.atomic()` and `FOR UPDATE` row locking.
- Added payment endpoints in `dashboard/views.py` and `dashboard/urls.py`: `/payments-dues/`, `/payments-dues/summary/`, `/payments-dues/farmer/<id>/payable/`, `/payments-dues/add/`, `/payments-dues/<id>/detail/`, and `/payments-dues/history/`.
- Created `templates/dashboard/payments.html` and `static/js/payments.js` with Daily, Weekly, Fortnightly, Monthly, and Custom Date Range selectors, farmer payable summary table, unpaid collections preview, Cash/Bank Transfer/Cheque/Mobile Payment methods, non-deletable payment history, and allocation receipt modal.

### Changed
- Updated `dashboard_view` in `dashboard/views.py` and `templates/dashboard/dashboard.html` to show live monthly payments, total outstanding dues, and recent payment activity from MySQL.
- Added safeguards in `collection_edit` and `collection_delete` to protect collections that already have allocated payments.

## [0.8.0] - 2026-11-28 (MySQL Schema & Full Raw SQL Backend)

### Added
- Configured MySQL (`dairytrack_db`) via `.env` environment variables in `config/settings.py` and added `.env.example` and `.gitignore`.
- Created `sql/schema.sql` and `sql/create_tables.py` with the 6 business tables (`cooperatives`, `administrator_accounts`, `farmers`, `milk_rates`, `milk_quality_tests`, `milk_collections`).
- Added `core/db.py` (parameterized `%s` raw SQL with `cooperative_id` tenant isolation) and `core/calculations.py` (`Decimal` + `ROUND_HALF_UP` SNF and pricing formulas).
- Implemented Fat & SNF Quality Testing + Rate Settings UI (`templates/dashboard/fat_snf.html`, `static/js/fat_snf.js`) supporting Digital Analyzer (`DIRECT_SNF`) and Manual Lactometer (`LACTO_CALC`).

### Changed
- Connected `accounts/views.py`, `static/js/auth.js`, `templates/accounts/login.html`, and `templates/accounts/register.html` to Django auth + raw SQL cooperative/admin creation.
- Connected `dashboard/views.py`, `static/js/farmers.js`, and `static/js/milk_collection.js` to live MySQL CRUD endpoints and snapshot pricing calculations.
- Updated `templates/base_app.html` and `templates/dashboard/dashboard.html` to display live cooperative/admin details and real database metrics.

## [0.7.0] - 2026-11-28 (Daily Milk Collection UI — Frontend Only)

### Added
- Implemented the **Daily Milk Collection UI** (`templates/dashboard/milk_collection.html`, `static/js/milk_collection.js`, and new styles in `static/css/app.css`) at `/milk-collection/`:
  - Page header with `Daily Milk Collection` title, today's date badge, and `Add Collection` button.
  - Today's summary cards (`Today's Total Collection`, `Morning Collection`, `Evening Collection` in Litres) recalculated dynamically in the UI preview.
  - Collection filters toolbar with search by farmer name, filter by date, filter by session (`All Sessions`, `Morning`, `Evening`), and reset button.
  - Responsive collection records table (`Collection ID`, `Farmer Name`, `Date`, `Session`, `Quantity (Litres)`, and `Actions`: `View`, `Edit`, `Delete`).
  - Add/Edit Milk Collection modal strictly limited to the 4 confirmed fields (`Farmer` searchable dropdown, `Collection Date`, `Session` Morning/Evening, `Quantity (Litres)`) with **no** Cow/Buffalo or Milk Type field.
  - View Collection Details modal and Delete Confirmation modal.
  - Clear UI-only preview notice; initial rows and farmer options come from `DUMMY_DATA` in `dashboard/views.py`.

### Changed
- Updated `dashboard/views.py` (`milk_collection_view` + `_build_dummy_collections`) to render `dashboard/milk_collection.html` instead of the placeholder template.
- Bumped `app.css` cache-buster to `?v=3` in `templates/base_app.html` (sidebar and top navbar remain unchanged).
- Updated `README.md`, `docs/PLAN.md`, `docs/SPEC.md`, and `docs/TASKS.md` to record Daily Milk Collection UI completion while keeping MySQL persistence, fat/SNF, pricing, and payment calculations clearly marked as pending.

## [0.6.0] - 2026-11-28 (Farmer Management UI — Frontend Only)

### Added
- Implemented the **Farmer Management UI** (`templates/dashboard/farmers.html`, `static/js/farmers.js`, and new sections in `static/css/app.css`) at `/farmers/`:
  - Page header with title, short description, live Total Farmers count, and `Add Farmer` button.
  - Search input filtering by farmer name or phone number with clear button and empty-state feedback.
  - Responsive farmer listing table displaying `Farmer ID`, `Full Name`, `Phone Number`, `Address`, and `Actions` (`View`, `Edit`, `Delete`).
  - Accessible Add/Edit Farmer modal strictly limited to the three confirmed required fields (`Full Name`, `Phone Number`, `Address`) with client-side validation.
  - View Farmer Details modal and Delete Confirmation modal.
  - Clear UI-only preview notice; all initial records come from `DUMMY_FARMERS` in `dashboard/views.py`.

### Changed
- Updated `dashboard/views.py` (`farmers_view`) to render `dashboard/farmers.html` instead of the placeholder template.
- Added `?v=2` cache-busting parameter to `app.css` in `templates/base_app.html` (sidebar and top navbar remain unchanged).
- Updated `README.md`, `docs/PLAN.md`, `docs/SPEC.md`, and `docs/TASKS.md` to record Farmer Management UI completion and keep MySQL parameterized raw SQL CRUD clearly marked as pending Stage 3 database readiness.

## [0.5.1] - 2026-11-26 (Authentication UI Refinement — Frontend Only)

### Changed
- Simplified the shared green left branding panel (`templates/accounts/base_auth.html`, `static/css/auth.css`) to display only the DairyTrack logo, name, and one short tagline across both Login and Registration pages.
- Streamlined the Registration page (`templates/accounts/register.html`) with the matching split-screen layout and updated fields under **Organization Details** (`Dairy / Collection Center Name`, `Contact Number`, `Address`) and **Administrator Details** (`Full Name`, `Username`, `Password`, `Confirm Password`), removing Registration Number, Cooperative Email Address, and Administrator Email Address.
- Updated `static/js/auth.js` client-side validation to match the refined registration fields while preserving password visibility toggles and login validation.

## [0.5.0] - 2026-11-26 (Dashboard & Main Navigation UI — Frontend Only)

### Added
- Implemented frontend-only Dashboard & Main Navigation UI using Django Templates, HTML5, CSS3, and Vanilla JavaScript:
  - `dashboard/__init__.py`, `dashboard/views.py`, `dashboard/urls.py` — 6 views (dashboard + 5 module placeholders) with clearly labeled `DUMMY_DATA` (summary cards, recent collection rows, recent payment rows, 7-day chart data) for later MySQL replacement.
  - `templates/base_app.html` — shared administrator layout: fixed sidebar (DairyTrack SVG logo, 6 nav items with inline SVG icons, active/hover states, collapse button), topnav (breadcrumb, profile dropdown with My Profile + Logout — UI only), and `{% block content %}` area.
  - `templates/dashboard/dashboard.html` — 6 summary cards (Total Farmers, Today's Milk Collection, Morning Collection, Evening Collection, Total Payments, Outstanding Dues), morning vs evening bar chart and today's split doughnut via Chart.js CDN, recent milk collection table, recent payment activity table.
  - `templates/dashboard/placeholder.html` — reusable "Planned — Backend implementation coming soon" page for Farmers, Daily Milk Collection, Fat & SNF Test, Payments & Dues, and Reports modules.
  - `static/css/app.css` — full responsive application stylesheet: sidebar (fixed 260px desktop, collapsed 72px, off-canvas mobile drawer), topnav (60px sticky), 6-card grid, charts, tables, status badges, placeholder page, breakpoints at ≤900px and ≤600px. Reuses `auth.css` brand tokens (`--brand-primary: #166534`).
  - `static/js/app.js` — sidebar collapse/expand (desktop, persisted to `localStorage`), mobile off-canvas drawer with overlay, profile dropdown toggle (Escape key support), active nav detection by URL path.
- Registered 6 named URL routes: `dashboard` (`/dashboard/`), `farmers` (`/farmers/`), `milk_collection` (`/milk-collection/`), `fat_snf_test` (`/fat-snf-test/`), `payments_dues` (`/payments-dues/`), `reports` (`/reports/`).
- Wired `dashboard.urls` into `config/urls.py` (preserving `/login/`, `/register/`, and `/` → login redirect).

### Changed
- Updated `docs/PLAN.md` to mark Stage 4B (Dashboard & Navigation UI) as Completed and renamed the backend stage to 4C.
- Updated `docs/TASKS.md` with completed Stage 4B checklist and new Stage 4C pending tasks.
- Updated `README.md` to reflect current development status and project structure.

## [0.4.0] - 2026-11-26 (Authentication UI — Frontend Only)

### Added
- Implemented frontend-only Authentication UI pages using Django Templates, HTML5, CSS3, and Vanilla JavaScript:
  - `accounts/views.py`, `accounts/urls.py`, `accounts/__init__.py` (template-rendering views for `/login/` and `/register/`, with `/` redirecting to `/login/`).
  - `templates/accounts/base_auth.html`, `templates/accounts/login.html`, `templates/accounts/register.html`.
  - `static/css/auth.css` (responsive desktop/tablet/mobile layout, accessible controls, subtle transitions).
  - `static/js/auth.js` (password visibility toggles, required/email/phone/username/password-confirmation client-side validation, non-misleading frontend validation feedback).
- Updated `config/settings.py` (`TEMPLATES['DIRS']`, `STATICFILES_DIRS`) and `config/urls.py` to serve the authentication templates and static assets.

### Changed
- Aligned documentation (`AGENTS.md`, `README.md`, `docs/PLAN.md`, `docs/SPEC.md`, `docs/TASKS.md`, `docs/DATABASE.md`) with the confirmed **single-administrator-per-cooperative** authentication model (one cooperative account, one initial Administrator login; no employee or farmer logins; no separate role-based authentication).
- Explicitly recorded that **backend authentication, session persistence, password hashing, and MySQL cooperative registration remain PENDING**.

## [0.3.0] - 2026-11-26 (Multi-Tenant Architecture & Requirements Synchronization)

### Changed
- **Multi-Tenant Scope:** Updated project architecture across all documentation from single-cooperative to a **multi-tenant dairy cooperative management system** where multiple independent cooperatives share one deployment with strict server-side data isolation (`cooperative_id`).
- **Authentication Architecture:** Finalized **one common authentication system**:
  - One common login page accepting username **or** email and password, with role-based dashboard redirection.
  - One common cooperative registration page that atomically creates a new cooperative and its initial Administrator in a database transaction.
  - One-cooperative-per-user rule, Administrator-managed employee accounts, Django password hashing/sessions/CSRF, password changes, and account activation/deactivation.
- **Milk Pricing Scope:** Simplified milk pricing to **one common milk product** (removed cow/buffalo-specific pricing requirement) and approved both **rate-chart** and **mathematical-formula** pricing methods configurable without source code changes.
- **Quality Testing:** Clarified that quality testing is **manually initiated** by the cooperative at flexible intervals (daily, every few days, weekly, every 15 days, monthly, or whenever required) and can establish new pricing periods; marked exact lab inputs (`Fat`, `SNF`, lactometer reading), calculation method, and validity handling as **PENDING DESIGN**.
- **RBAC:** Kept the three roles (`Administrator`, `Milk Collection Operator`, `Accountant`) and marked their detailed permission matrix as **PENDING DESIGN**.
- **Database Planning:** Updated `docs/DATABASE.md` with the proposed `cooperatives` tenant entity, `cooperative_id` scoping across all proposed tables, removal of `milk_types` from pricing requirements, and clear separation of **APPROVED**, **PENDING**, and **FUTURE** decisions.

## [0.2.0] - 2026-11-26 (Requirements & Documentation Baseline)

### Updated
- Expanded project documentation across all seven files to establish a complete BCA 4th Semester requirements and design baseline without modifying Django code or settings:
  - `README.md`: Added Nepal village dairy cooperative context, NPR currency, detailed stack rules, all 8 functional modules, and updated status.
  - `AGENTS.md`: Added role-based access control, two-decimal NPR financial precision, periodic quality testing, historical preservation, and raw SQL transaction rules.
  - `docs/PLAN.md`: Updated roadmap to the 8-stage development plan from initialization through academic packaging.
  - `docs/SPEC.md`: Documented all 3 user roles, 8 functional modules, periodic (non-daily) fat/SNF testing rules, flexible partial-payment settlement rules, 13 business rules, non-functional requirements, and out-of-scope boundaries.
  - `docs/TASKS.md`: Aligned checklist with all 8 development stages, keeping Stage 2–8 tasks pending.
  - `docs/DATABASE.md`: Added preliminary design for all 11 proposed entities, relationships, constraints, confirmed vs. pending database decisions, and raw SQL guidelines.

## [0.1.0] - 2026-11-26 (Project Initialization)

### Added
- Created Python virtual environment (`venv`) and installed `Django 6.1.3` and `mysqlclient 2.3.2`.
- Initialized Django project (`django-admin startproject config .`) and verified with `python manage.py check`.
- Initialized Git repository on the `main` branch.
- Added initial project documentation:
  - `README.md`
  - `AGENTS.md`
  - `docs/PLAN.md`
  - `docs/SPEC.md`
  - `docs/TASKS.md`
  - `docs/DATABASE.md`
  - `docs/CHANGELOG.md`
