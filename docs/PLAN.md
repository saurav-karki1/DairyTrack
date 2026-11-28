# Project Plan — DairyTrack

## 1. Project Overview

**DairyTrack** is a multi-tenant, web-based dairy cooperative management system built as a **BCA 4th Semester** academic project for village-level dairy cooperatives in Nepal. Multiple independent dairy cooperatives can register and manage their operations on the same deployed application with complete server-side data isolation.

The system replaces paper registers and manual calculations for farmer registration, milk collection, quality testing, milk pricing, payment management (in NPR), dashboards, and financial reporting—using Python, Django, MySQL with parameterized raw SQL, and HTML/CSS/JavaScript.

## 2. Project Objectives

- **Support Multiple Independent Cooperatives:** Enable cooperative onboarding via a single registration flow while guaranteeing strict tenant isolation across all data and operations.
- **Provide Simple, Unified Authentication:** Offer a single-administrator-per-cooperative login (username or email + password) and cooperative registration flow, avoiding unnecessary multi-role login complexity while keeping cooperative data isolated.
- **Digitize Core Dairy Workflows:** Automate farmer records, morning/evening collection entries, automatic amount calculations, flexible quality testing, configurable pricing, and full/partial farmer payments.
- **Ensure Configurable, Transparent Calculations:** Support both rate-chart and mathematical-formula pricing without code changes, preserve historical rates/tests/collections, and maintain two-decimal NPR accuracy.
- **Keep Architecture Clear & Academic-Ready:** Combine Django's authentication/session/security features with explicit parameterized raw SQL and plain HTML/CSS/JS so the system remains explainable for a BCA viva.

## 3. Development Roadmap

### Stage 1: Project Initialization and Documentation *(Completed)*
- Initialize Python 3.14 `venv`, `Django 6.1.3`, `mysqlclient 2.3.2`, Django `config` project, and Git on `main`.
- Establish and synchronize project documentation (`README.md`, `AGENTS.md`, `docs/*`) capturing approved multi-tenant architecture, single-administrator authentication model, and pending design items.

### Stage 2: Requirements Analysis and System Design *(Pending)*
- **Workflow & Use-Case Analysis:** Finalize single-administrator cooperative workflows covering employees, farmers, milk collection, quality testing, pricing, payments, and reports.
- **Quality Testing Specification:** Clarify exact laboratory inputs (`Fat`, `SNF`, lactometer reading), calculation methods, test validity rules, and how a new test establishes a pricing period.
- **Pricing Configuration Design:** Design the database-driven structures for both rate-chart and mathematical-formula pricing for a single common milk product.
- **Multi-Tenant Database Design:** Finalize the Entity Relationship Diagram (ERD), tenant-scoped tables (`cooperative_id`), keys, constraints, and `auth_user` integration strategy in `docs/DATABASE.md`.
- **UI & Workflow Design:** Plan remaining dashboard and module page layouts and navigation flows.

### Stage 3: MySQL Configuration and Database Implementation *(Pending)*
- Add `.gitignore` and configure local MySQL connectivity in `config/settings.py` with safe credential handling.
- Execute finalized SQL DDL scripts to create multi-tenant MySQL tables, foreign keys, indexes, and constraints.
- Build a raw SQL database helper module supporting parameterized queries, tenant-scoping conventions, and explicit database transactions.
- Verify MySQL connection and transactional raw SQL operations.

### Stage 4: Authentication & Application Foundation
- **Stage 4A — Authentication UI (Frontend Only) *(Completed)*:**
  - Implemented the Login page (`/login/`) and Cooperative Registration page (`/register/`) using Django Templates, HTML5, CSS3, and Vanilla JS.
  - Added password visibility toggles, client-side validation, responsive layouts, and clear frontend-only status feedback.
- **Stage 4B — Dashboard & Main Navigation UI (Frontend Only) *(Completed)*:**
  - Implemented the full administrator dashboard layout: fixed sidebar with 6 modules, topnav with breadcrumb and profile dropdown, 6 summary cards, morning/evening chart (Chart.js CDN), and recent activity tables — all with clearly labeled DUMMY_DATA for later MySQL replacement.
  - Registered all 6 named URL routes (`dashboard`, `farmers`, `milk_collection`, `fat_snf_test`, `payments_dues`, `reports`).
  - Responsive design: sidebar collapses on desktop, becomes off-canvas drawer on tablet/mobile.
- **Stage 4C — Backend Authentication & App Foundation *(Pending)*:**
  - Connect the login form to Django authentication (username or email + password) and redirect to the cooperative administrator dashboard.
  - Connect cooperative registration using an atomic database transaction (cooperative + initial Administrator).
  - Implement logout, password change, server-side tenant isolation (`cooperative_id`), and replace dashboard DUMMY_DATA with real MySQL queries.

### Stage 5: Core Cooperative Modules *(In Progress)*
- **Farmer Management *(Frontend UI Completed / Backend Pending)*:** Built the `/farmers/` UI page with total farmer count, live search by name/phone, farmer table (`Farmer ID`, `Full Name`, `Phone Number`, `Address`, `Actions`), Add/Edit modal limited to the three confirmed fields (`Full Name`, `Phone Number`, `Address`), View details modal, and Delete confirmation modal using `DUMMY_DATA`. Parameterized raw SQL persistence against MySQL remains pending Stage 3 database setup.
- **Milk Collection Management *(Frontend UI Completed / Backend Pending)*:** Built the `/milk-collection/` UI page with today's collection summary cards (`Today's Total`, `Morning`, `Evening`), farmer search, date/session filters, collection table, Add/Edit modal with a searchable farmer dropdown and strictly 4 fields (`Farmer`, `Collection Date`, `Session`, `Quantity (Litres)` — single milk category, no Cow/Buffalo distinction), View modal, and Delete confirmation modal using `DUMMY_DATA`. MySQL persistence, rate/amount calculations, and duplicate safeguards remain pending backend stages.
- **Employee Management:** Cooperative-scoped employee record management (without employee login accounts).
- **Quality Testing Management:** Manually initiated testing with flexible intervals, historical retention, and pricing-period linkage per Stage 2 design.
- **Milk Pricing & Rate Management:** Source-code-free configuration for rate-chart and mathematical-formula pricing with historical preservation.
- **Payment Management:** Flexible payment periods, accurate historical earnings calculation, full/partial/multiple payments, outstanding balance tracking, and double-settlement prevention.
- **Audit Logging:** Track authorized record corrections and critical configuration changes.

### Stage 6: Dashboard and Reporting *(Pending)*
- Build the tenant-isolated cooperative administrator dashboard (farmer counts, today's milk collection, collection value, pending payments, recent activity).
- Implement collection, quality-testing, payment statement, outstanding balance, and financial summary reports with custom date ranges.
- Add browser print styling and PDF export support where appropriate.

### Stage 7: Testing, Tenant Isolation Verification, and Refinement *(Pending)*
- Test all functional workflows from the cooperative administrator dashboard.
- Explicitly test **multi-tenant isolation** to verify one cooperative cannot view or alter another cooperative's data.
- Verify transactional cooperative registration, two-decimal NPR calculations, partial payment balances, and historical rate/quality preservation.
- Perform security checks (parameterized SQL, CSRF, session/password security, tenant authorization checks) and polish the UI.

### Stage 8: Final Academic Packaging
- Synchronize final documentation (`README.md`, `SPEC.md`, `DATABASE.md`, `TASKS.md`, `CHANGELOG.md`).
- Capture screenshots, write the user manual, and prepare technical documentation and demo data for BCA viva evaluation.
