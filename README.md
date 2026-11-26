# DairyTrack

**DairyTrack** is a web-based village-level dairy cooperative management system developed as a **BCA 4th Semester** academic project. It is built for village-level dairy cooperatives in Nepal to replace manual paper registers and hand calculations with an accurate, simple, and explainable web application.

## Purpose

Daily operations in a village dairy cooperative involve registering farmers, recording morning and evening milk collections, logging periodic milk quality tests (fat and SNF), applying milk rate rules, settling farmer payments, and preparing financial and collection reports. DairyTrack digitizes these workflows while keeping the codebase clean, modular, and easy to understand for a BCA student project.

## Technology Stack

- **Programming Language:** Python 3.14
- **Backend Framework:** Django 6.1.3 (routing, authentication, sessions, security, templates)
- **Database:** MySQL (via `mysqlclient` 2.3.2)
- **Database Operations:** Parameterized Raw SQL (no Django ORM for business data; Django's internal auth/framework tables may use built-in Django mechanisms where appropriate)
- **Frontend:** HTML5, CSS3, and JavaScript
- **Currency:** Nepalese Rupees (NPR / Rs.)
- **IDE & Version Control:** Antigravity, Git, and GitHub

## Main Functional Modules

1. **Authentication & User Management** — Login/logout, user accounts, and role-based access control (`Administrator / Cooperative Manager`, `Milk Collection Operator`, `Accountant`). Farmers do not have login accounts in the initial version.
2. **Farmer Management** — Farmer registration with unique IDs, contact details, active/inactive status, profile view, and collection/payment history.
3. **Milk Collection Management** — Morning and evening collections for cow and buffalo milk, quantity in litres, traceable applicable fat/SNF readings, applied rate, calculated amount (NPR), and recorded operator.
4. **Milk Quality Testing** — Periodic (non-daily) fat and SNF testing on configurable schedules (weekly, every 15 days, monthly, or custom intervals) with full historical retention and traceability.
5. **Milk Pricing & Rate Management** — Configurable fat/SNF-based pricing for cow and buffalo milk with historical rate configurations preserved (exact formula/chart to be finalized in Stage 2).
6. **Payment Management** — Flexible settlement periods (daily, weekly, fortnightly, monthly, custom date ranges), full and partial payments, multiple payments, outstanding balance tracking, and farmer statements.
7. **Dashboard** — Key daily metrics including registered/active farmers, today's cow and buffalo milk quantities, collection value, pending payments, and recent activities.
8. **Reports** — Collection, quality test, outstanding balance, and financial reports across sessions, farmers, milk types, and custom date ranges, with browser print and PDF export support where appropriate.

## Current Development Status

- **Current Stage:** Stage 1 (Project Initialization and Documentation) — *Requirements and documentation baseline established; ready for Stage 2 (Requirements Analysis and System Design).*
- Python virtual environment (`venv`) created and activated (`Python 3.14.5`).
- `Django 6.1.3` and `mysqlclient 2.3.2` installed.
- Django project initialized with `django-admin startproject config .`.
- `python manage.py check` passes with no issues.
- Git repository initialized on the `main` branch.
- Application code and MySQL database tables have **not** been implemented yet (`config/settings.py` still uses the default SQLite placeholder until Stage 3).

## Project Structure

```text
DairyTrack/
├── AGENTS.md           # Mandatory rules and guidelines for AI coding agents
├── README.md           # Project overview, stack, modules, and setup guide
├── manage.py           # Django management utility
├── config/             # Core Django configuration (unchanged baseline)
└── docs/               # Project planning, specs, database design, tasks, changelog
    ├── CHANGELOG.md
    ├── DATABASE.md
    ├── PLAN.md
    ├── SPEC.md
    └── TASKS.md
```

*(A local `venv/` directory and `.git/` repository also exist at the project root.)*

## Setup Instructions

1. **Activate the virtual environment** (Windows PowerShell):
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
2. **Verify the Django project configuration**:
   ```powershell
   python manage.py check
   ```
3. **Start the local development server** (when testing):
   ```powershell
   python manage.py runserver
   ```

*(MySQL database creation and configuration steps will be added here in Stage 3.)*

## Documentation Index

- [AGENTS.md](AGENTS.md) — Coding rules, raw SQL requirement, and workflow for AI agents
- [docs/PLAN.md](docs/PLAN.md) — Project objectives and 8-stage development roadmap
- [docs/SPEC.md](docs/SPEC.md) — Functional requirements, user roles, business rules, and constraints
- [docs/TASKS.md](docs/TASKS.md) — Stage-wise development checklist
- [docs/DATABASE.md](docs/DATABASE.md) — Preliminary MySQL schema design, relationships, and pending decisions
- [docs/CHANGELOG.md](docs/CHANGELOG.md) — Versioned record of project changes
