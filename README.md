# DairyTrack

**DairyTrack** is a multi-tenant, web-based dairy cooperative management system developed as a **BCA 4th Semester** academic project for village-level dairy cooperatives in Nepal. It allows multiple independent dairy cooperatives to register and operate on a single deployed application with strict tenant data isolation, replacing manual paper registers and hand calculations.

## Purpose

Village-level dairy cooperatives manage daily milk collection, farmer accounts, periodic milk quality testing, rate calculation, farmer payments (in NPR), and financial reporting. DairyTrack digitizes these workflows with a clean, explainable architecture suited for a BCA project—prioritizing correctness, simplicity, and data isolation over unnecessary infrastructure.

## Technology Stack

- **Programming Language:** Python 3.14
- **Backend Framework:** Django 6.1.3 (routing, authentication, sessions, CSRF security, templates)
- **Database:** MySQL (via `mysqlclient` 2.3.2)
- **Database Operations:** Parameterized Raw SQL for all business data (no Django ORM for business-data queries; Django's internal auth/framework tables may use built-in Django mechanisms where appropriate)
- **Frontend:** HTML5, CSS3, and JavaScript
- **Currency:** Nepalese Rupees (NPR / Rs.) with two-decimal precision
- **IDE & Version Control:** Antigravity, Git, and GitHub

## Key Architectural Highlights

- **Multi-Tenant Isolation:** Multiple independent cooperatives share the application while keeping farmers, collections, quality tests, pricing configurations, payments, reports, and employee accounts strictly isolated per cooperative on the server side.
- **Authentication & Cooperative Onboarding:**
  - Single-administrator-per-cooperative model: each cooperative has one cooperative account, one initial Administrator account, and one administrator login managing all modules (employees and farmers do not have login accounts).
  - Single login page supporting **username or email** and password, and a single cooperative registration page (creating the cooperative and initial Administrator in a database transaction once backend is connected).
  - *Frontend UI (`/login/`, `/register/`) is implemented; backend authentication remains pending.*
- **Milk Collection & Pricing:** One common milk product for pricing (cow/buffalo-specific pricing is not required), morning and evening sessions, fat/SNF quality measurements, and source-code-free pricing configuration supporting both rate-chart and mathematical-formula methods.
- **Flexible Quality Testing:** Manually initiated by the cooperative at flexible intervals (daily, every few days, weekly, every 15 days, monthly, or as needed), capable of establishing new pricing periods.

## Main Functional Modules

1. **Authentication & Cooperative Onboarding** — Common Login (`/login/`) and Cooperative Registration (`/register/`) with Django auth, password hashing, sessions, CSRF protection, and atomic cooperative/admin MySQL creation.
2. **Farmer Management** — `/farmers/` CRUD using parameterized raw SQL scoped by `cooperative_id`, live search, View details, and Delete confirmation.
3. **Milk Collection Management** — `/milk-collection/` CRUD with Morning/Evening sessions, searchable farmer dropdown, Rate/L & Total snapshots, payment-allocation protection on edit/delete, and Asia/Kathmandu future-date prevention (today and historical backdated entries permitted).
4. **Quality Testing Management** — `/fat-snf-test/` manually initiated quality testing supporting Digital Analyzer (`DIRECT_SNF`) and Manual Lactometer (`LACTO_CALC`) with historical retention and calculated Rate/L preview.
5. **Milk Pricing & Rate Management** — `/rates/set/` active Fat and SNF unit rate configuration preserving historical rate snapshots.
6. **Payment Management** — `/payments-dues/` flexible payment periods (Daily, Weekly, Fortnightly, Monthly, Custom Range), FIFO auto-allocation, full/partial/multiple settlements, non-deletable payment audit history, and Asia/Kathmandu future-date prevention.
7. **Dashboard & Reports** — `/dashboard/` live metrics & 7-day charts, `/profile/` Administrator & Cooperative profile page, plus `/reports/` Reports & Analytics with 4 core categories (Weekly Collection, Monthly Collection, Custom Date Range Collection, Payment Summary), Chart.js graphs, Print layout, CSV export, and PDF export.

## Current Development Status

- **Completed:**
  - Python 3.14 virtual environment (`venv`), `Django 6.1.3`, `mysqlclient 2.3.2`, and `tzdata 2026.6` installed.
  - MySQL schema (`sql/schema.sql`, `sql/create_tables.py`) with 8 tenant-isolated tables (`cooperatives`, `administrator_accounts`, `farmers`, `milk_rates`, `milk_quality_tests`, `milk_collections`, `farmer_payments`, `payment_allocations`).
  - Parameterized raw SQL data layer (`core/db.py`, `core/reports.py`), `Decimal` calculations (`core/calculations.py`), and dependency-free PDF generator (`core/pdf_export.py`).
  - Full backend + frontend implementation of Authentication, Dashboard, Farmer Management, Daily Milk Collection, Fat & SNF Testing & Rates, Farmer Payment Management, and Reports & Analytics (with CSV, PDF, and Print support).
  - Automated backend and MySQL integration tests (`dashboard/tests.py`).

## Project Structure

```text
DairyTrack/
├── AGENTS.md              # Mandatory rules and architectural constraints for AI agents
├── README.md              # Project overview, stack, architecture, and status
├── manage.py              # Django management utility
├── accounts/              # Frontend-only authentication views and URL routes
├── dashboard/             # Dashboard, Farmers UI, Milk Collection UI, and placeholder views/URLs
├── config/                # Django project settings and root URL routing
├── static/
│   ├── css/
│   │   ├── auth.css       # Authentication pages stylesheet
│   │   └── app.css        # Main application stylesheet (sidebar, dashboard, farmers, collection, responsive)
│   └── js/
│       ├── auth.js        # Authentication pages JS (validation, password toggle)
│       ├── app.js         # Application JS (sidebar, mobile drawer, profile dropdown)
│       ├── farmers.js     # Farmer Management UI interactions (search, modals, validation)
│       └── milk_collection.js # Daily Milk Collection UI (searchable farmer select, filters, modals)
├── templates/
│   ├── base_app.html      # Shared admin layout: sidebar + topnav + content block
│   ├── accounts/          # login.html, register.html, base_auth.html
│   └── dashboard/         # dashboard.html, farmers.html, milk_collection.html, placeholder.html
└── docs/                  # Planning, specifications, database architecture, tasks, changelog
    ├── CHANGELOG.md
    ├── DATABASE.md
    ├── PLAN.md
    ├── SPEC.md
    └── TASKS.md
```

*(A local `venv/` directory and `.git/` repository also exist at the project root.)*

## Setup & Verification

1. **Activate the virtual environment** (Windows PowerShell):
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
2. **Verify Django baseline**:
   ```powershell
   python manage.py check
   ```
3. **Run local server** (during development):
   ```powershell
   python manage.py runserver
   ```

*(MySQL database creation and configuration instructions will be added in Stage 3.)*

## Documentation Index

- [AGENTS.md](AGENTS.md) — Coding rules, tenant isolation, and raw SQL requirements
- [docs/PLAN.md](docs/PLAN.md) — Project objectives and 8-stage roadmap
- [docs/SPEC.md](docs/SPEC.md) — Approved requirements, pending design items, and future scope
- [docs/TASKS.md](docs/TASKS.md) — Completed decisions, pending design tasks, and implementation checklist
- [docs/DATABASE.md](docs/DATABASE.md) — Multi-tenant database architecture and pending schema decisions
- [docs/CHANGELOG.md](docs/CHANGELOG.md) — History of requirements and architectural changes
