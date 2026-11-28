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

1. **Authentication & Cooperative Onboarding** — Common Login and Cooperative Registration **frontend UI completed** (`/login/`, `/register/`). Backend authentication, sessions, password hashing, logout, password changes, and MySQL persistence remain **pending**.
2. **Farmer Management** *(Frontend UI Completed / Backend Pending)* — `/farmers/` UI implemented with total farmer count, search by name/phone, farmer listing table (`Farmer ID`, `Full Name`, `Phone Number`, `Address`, `Actions`), Add/Edit form strictly using the three confirmed fields (`Full Name`, `Phone Number`, `Address`), View details, and Delete confirmation using `DUMMY_DATA`. MySQL raw SQL persistence remains **pending**.
3. **Milk Collection Management** *(Frontend UI Completed / Backend Pending)* — `/milk-collection/` UI implemented with today's collection summary cards, search/date/session filters, collection table (`Collection ID`, `Farmer Name`, `Date`, `Session`, `Quantity (Litres)`, `Actions`), searchable farmer dropdown, and Add/Edit form limited to `Farmer`, `Collection Date`, `Session` (`Morning`/`Evening`), and `Quantity (Litres)` (single milk category, no Cow/Buffalo distinction). MySQL persistence and quality/rate/payment calculations remain **pending**.
4. **Quality Testing Management** *(Planned)* — Manually initiated testing with flexible intervals and historical record retention (exact lab inputs and validity rules pending design).
5. **Milk Pricing & Rate Management** *(Planned)* — Configurable rate-chart and mathematical-formula pricing for a single common milk product, preserving historical rates.
6. **Payment Management** *(Planned)* — Flexible payment periods, full and partial payments, multiple payments, outstanding balance tracking, statements, and double-settlement prevention.
7. **Dashboard & Reports** *(Planned)* — Tenant-isolated cooperative metrics, collection summaries, quality reports, payment statements, outstanding balances, and financial reports (with print/PDF support where appropriate).

## Current Development Status

- **Completed:**
  - Python 3.14 virtual environment (`venv`), `Django 6.1.3`, and `mysqlclient 2.3.2` installed.
  - Django project initialized (`django-admin startproject config .`); `python manage.py check` passes.
  - Git repository initialized on `main`.
  - Project documentation baseline established.
  - **Authentication UI (Frontend Only):** Responsive Login (`/login/`) and Cooperative Registration (`/register/`) pages with Django templates, HTML5, CSS3, and Vanilla JS.
  - **Dashboard & Navigation UI (Frontend Only):** Full administrator dashboard layout with sidebar navigation, 6 summary cards, morning/evening collection chart (Chart.js CDN), and recent activity tables — all using clearly labeled `DUMMY_DATA` pending MySQL integration. Placeholder pages implemented for remaining unbuilt modules.
  - **Farmer Management UI (Frontend Only):** Responsive `/farmers/` page with total farmer count, search by name/phone, farmer listing table (`Farmer ID`, `Full Name`, `Phone Number`, `Address`, `Actions`), Add/Edit modal limited to the 3 confirmed fields (`Full Name`, `Phone Number`, `Address`), View details modal, and Delete confirmation modal using `DUMMY_DATA`.
  - **Daily Milk Collection UI (Frontend Only):** Responsive `/milk-collection/` page with today's collection summary cards (`Today's Total`, `Morning`, `Evening`), farmer search, date/session filters, collection table, searchable farmer dropdown, and Add/Edit modal limited to `Farmer`, `Collection Date`, `Session`, and `Quantity (Litres)` (single milk category, no Cow/Buffalo field) using `DUMMY_DATA`.
- **Pending:**
  - **Backend authentication** (login verification, cooperative/admin DB creation, session management, password hashing) remains pending.
  - MySQL configuration (`config/settings.py` currently retains Django's default SQLite placeholder), MySQL tables, and backend business CRUD (including parameterized raw SQL for Farmer Management and Daily Milk Collection) remain pending.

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
