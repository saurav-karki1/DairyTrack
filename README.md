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
- **Common Authentication & Onboarding:**
  - Single login page supporting **username or email** and password, redirecting users to their role-appropriate dashboard.
  - Single cooperative registration page that creates the cooperative and its initial **Administrator** inside a database transaction.
  - Roles: `Administrator`, `Milk Collection Operator`, and `Accountant` (detailed RBAC matrix pending Stage 2 design). Farmers do not have login accounts in the initial version.
- **Milk Collection & Pricing:** One common milk product for pricing (cow/buffalo-specific pricing is not required), morning and evening sessions, fat/SNF quality measurements, and source-code-free pricing configuration supporting both rate-chart and mathematical-formula methods.
- **Flexible Quality Testing:** Manually initiated by the cooperative at flexible intervals (daily, every few days, weekly, every 15 days, monthly, or as needed), capable of establishing new pricing periods.

## Main Functional Modules (Planned)

1. **Authentication & Cooperative Onboarding** — Common login/logout, password change, account activation/deactivation, transactional cooperative registration, and cooperative employee management.
2. **Farmer Management** — Farmer registration with unique IDs per cooperative, contact details, active/inactive status, profiles, and history.
3. **Milk Collection Management** — Morning/evening session entries, milk quantity, applicable quality measurements, automatic amount calculation, applied rate snapshot, and operator tracking.
4. **Quality Testing Management** — Manually initiated testing with flexible intervals and historical record retention (exact lab inputs and validity rules pending design).
5. **Milk Pricing & Rate Management** — Configurable rate-chart and mathematical-formula pricing for a single common milk product, preserving historical rates.
6. **Payment Management** — Flexible payment periods, full and partial payments, multiple payments, outstanding balance tracking, statements, and double-settlement prevention.
7. **Dashboard & Reports** — Tenant-isolated cooperative metrics, collection summaries, quality reports, payment statements, outstanding balances, and financial reports (with print/PDF support where appropriate).

## Current Development Status

- **Current Stage:** Stage 1 (Project Initialization and Documentation) — *Architecture and requirements synchronized; ready for Stage 2 design.*
- Python 3.14 virtual environment (`venv`), `Django 6.1.3`, and `mysqlclient 2.3.2` installed.
- Django baseline initialized (`django-admin startproject config .`); `python manage.py check` passes.
- Git repository initialized on `main`.
- **Not yet implemented:** MySQL tables, migrations, login/registration screens, RBAC matrix, and application modules remain pending. `config/settings.py` still holds Django's default SQLite placeholder until Stage 3.

## Project Structure

```text
DairyTrack/
├── AGENTS.md           # Mandatory rules and architectural constraints for AI agents
├── README.md           # Project overview, stack, architecture, and status
├── manage.py           # Django management utility
├── config/             # Baseline Django configuration (unchanged)
└── docs/               # Planning, specifications, database architecture, tasks, changelog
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
