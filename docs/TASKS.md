# Task Tracker — DairyTrack

Status Legend: `[x]` Completed | `[ ]` Pending

---

## Stage 1: Project Initialization & Approved Architecture Baseline *(Completed)*
- [x] Create and activate Python 3.14 virtual environment (`venv`)
- [x] Install `Django 6.1.3` and `mysqlclient 2.3.2`
- [x] Initialize Django project (`django-admin startproject config .`) and verify `python manage.py check`
- [x] Initialize Git repository on `main` branch
- [x] Confirm technology stack (Python, Django, MySQL, `mysqlclient`, HTML/CSS/JS, parameterized raw SQL)
- [x] Approve multi-tenant (multi-cooperative) architecture with strict server-side data isolation
- [x] Confirm single-administrator-per-cooperative authentication model (one login page, one cooperative registration page, no employee/farmer logins)
- [x] Approve single common milk product for pricing (cow/buffalo-specific pricing not required) and both rate-chart & formula pricing methods
- [x] Approve manually initiated quality testing with flexible intervals
- [x] Create and synchronize project documentation (`README.md`, `AGENTS.md`, `docs/PLAN.md`, `docs/SPEC.md`, `docs/TASKS.md`, `docs/DATABASE.md`, `docs/CHANGELOG.md`)

---

## Stage 4A: Authentication UI — Frontend Only *(Completed)*
- [x] Create `accounts/views.py` and `accounts/urls.py` with frontend-only template routes (`/login/`, `/register/`, and `/` redirect)
- [x] Configure `TEMPLATES['DIRS']`, `STATICFILES_DIRS`, and root URL routing in `config/settings.py` and `config/urls.py`
- [x] Build shared authentication base template (`templates/accounts/base_auth.html`) with DairyTrack branding
- [x] Build Login page (`templates/accounts/login.html`) with Username/Email, Password + visibility toggle, Remember Me checkbox (UI only), registration link, and error/status areas
- [x] Build Cooperative Registration page (`templates/accounts/register.html`) with Cooperative Info, Initial Administrator Info, password visibility toggles, and login link
- [x] Build responsive stylesheet (`static/css/auth.css`) and Vanilla JS client-side validation (`static/js/auth.js`) without fake auth/registration success messages
- [x] Verify `python manage.py check` and template rendering

---

## Stage 2: Remaining Design Tasks *(PENDING)*
- [ ] **Quality Testing Design:** Clarify exact laboratory inputs (`Fat`, `SNF`, lactometer reading), calculation method, and test validity / pricing-period boundary rules
- [ ] **Pricing Schema Design:** Finalize data structures for both rate-chart and mathematical-formula pricing configurations
- [ ] **Authentication Schema Strategy:** Confirm how cooperative Administrator accounts link to Django's `auth_user` (supporting username/email login and 1-to-1 cooperative membership) and how non-login employee records are stored
- [ ] **Collection & Payment Rules:** Confirm duplicate-collection handling and payment-to-collection settlement linking
- [ ] **Database Design:** Finalize multi-tenant ERD, table columns, keys, constraints, and indexes in `docs/DATABASE.md`
- [ ] **UI Planning:** Design page layouts and navigation flows for the administrator dashboard and core cooperative modules

---

## Stage 3: MySQL Configuration & Database Implementation *(PENDING)*
- [ ] Create `.gitignore` (`venv/`, `__pycache__/`, local env/secret files)
- [ ] Configure local MySQL database connection in `config/settings.py` (preserving existing working setup)
- [ ] Write and execute SQL DDL scripts for all finalized multi-tenant tables
- [ ] Implement raw SQL execution helper module (parameterized queries, tenant-isolation helpers, explicit transactions)
- [ ] Test MySQL connectivity and transactional queries

---

## Stage 4B: Dashboard & Main Navigation UI — Frontend Only *(Completed)*
- [x] Create `dashboard/` Django app (`__init__.py`, `views.py`, `urls.py`) with 6 views: dashboard + 5 module placeholders
- [x] Define `DUMMY_DATA` (summary cards, recent collection rows, recent payment rows, 7-day chart data) in `dashboard/views.py` — clearly labeled for replacement with real MySQL queries
- [x] Register 6 named URL routes: `dashboard`, `farmers`, `milk_collection`, `fat_snf_test`, `payments_dues`, `reports`
- [x] Wire `dashboard.urls` into `config/urls.py` (preserving `/login/`, `/register/`, and `/` → login redirect)
- [x] Create `templates/base_app.html` — shared layout: fixed sidebar, topnav, and `{% block content %}` area
- [x] Build sidebar with DairyTrack SVG logo, 6 nav items with inline SVG icons, active state, hover states, and collapse button
- [x] Build topnav with hamburger/collapse toggle, breadcrumb, and administrator profile dropdown (My Profile + Logout — UI only)
- [x] Create `templates/dashboard/dashboard.html` — 6 summary cards, morning vs evening bar chart + today's split doughnut (Chart.js CDN), recent milk collection table, recent payment activity table
- [x] Create `templates/dashboard/placeholder.html` — reusable placeholder for Farmers, Milk Collection, Fat/SNF, Payments, Reports modules
- [x] Create `static/css/app.css` — full responsive application stylesheet (sidebar desktop/tablet/mobile, topnav, cards, charts, tables, badges, placeholders, breakpoints ≤900px and ≤600px)
- [x] Create `static/js/app.js` — sidebar collapse/expand (desktop), mobile off-canvas drawer, profile dropdown toggle, active nav detection, localStorage state persistence
- [x] Verify `python manage.py check` passes; confirm all 6 URL routes return 200 and existing auth pages remain functional

---

## Stage 4C: Backend Authentication & Application Foundation *(PENDING)*
- [ ] Implement backend login verification (username or email + password) using Django authentication and sessions
- [ ] Implement backend cooperative registration using an atomic database transaction (cooperative + initial Administrator)
- [ ] Implement logout, password change, and redirect to the administrator dashboard
- [ ] Implement server-side tenant isolation (`cooperative_id`) helpers/decorators
- [ ] Connect dashboard summary cards and tables to real MySQL queries (replace DUMMY_DATA)

---

## Stage 5: Core Cooperative Modules *(In Progress — Farmer & Milk Collection UIs Completed / Backend Pending)*
- [x] **Farmer Management UI (Frontend Only):** Build responsive `/farmers/` page (`templates/dashboard/farmers.html`, `static/js/farmers.js`, `static/css/app.css`) with total count, search by name/phone, farmer table (`Farmer ID`, `Full Name`, `Phone Number`, `Address`, `Actions`), Add/Edit modal limited to the 3 confirmed fields (`Full Name`, `Phone Number`, `Address`), View details modal, and Delete confirmation modal using clearly labeled `DUMMY_DATA`
- [ ] **Farmer Management Backend (PENDING Database Stage):** Connect Farmer CRUD to MySQL using parameterized raw SQL with strict `cooperative_id` tenant isolation once Stage 3 MySQL connection and schema are ready
- [x] **Daily Milk Collection UI (Frontend Only):** Build responsive `/milk-collection/` page (`templates/dashboard/milk_collection.html`, `static/js/milk_collection.js`, `static/css/app.css`) with today's summary cards (`Today's Total`, `Morning`, `Evening`), farmer search, date/session filters, collection table (`Collection ID`, `Farmer Name`, `Date`, `Session`, `Quantity (Litres)`, `Actions`), Add/Edit modal with searchable farmer dropdown and strictly 4 fields (`Farmer`, `Collection Date`, `Session`, `Quantity (Litres)` — single milk category, no Cow/Buffalo field), View modal, and Delete confirmation modal using `DUMMY_DATA`
- [ ] **Milk Collection Backend (PENDING Database Stage):** Connect Daily Milk Collection CRUD, quality/pricing integration, and historical snapshots to MySQL using parameterized raw SQL scoped by `cooperative_id`
- [ ] Implement Employee Management (cooperative-scoped non-login staff records)
- [ ] Implement Quality Testing Management (manual test entry, flexible intervals, historical retention, pricing-period linkage)
- [ ] Implement Milk Pricing & Rate Management (configurable rate-chart and formula rules, historical preservation)
- [ ] Implement Payment Management (flexible periods, historical calculation respect, full/partial/multiple payments, balance tracking, double-payment prevention)
- [ ] Implement Audit Logging for protected corrections and configuration changes

---

## Stage 6: Dashboard & Reporting *(Completed)*
- [x] Implement tenant-isolated Administrator Dashboard
- [x] Implement Collection Reports (daily, weekly, monthly, farmer-wise, custom date range, Morning vs Evening comparison)
- [x] Implement Quality Testing Reports (Fat & SNF quality analysis & trends)
- [x] Implement Farmer Payment Statements, Outstanding Balance Reports, and Payment Summaries
- [x] Add browser print styling, CSV export, and PDF export support

---

## Stage 7: Testing, Tenant Isolation & Refinement *(PENDING)*
- [ ] Test all CRUD workflows and calculations from the cooperative administrator dashboard
- [ ] Verify strict multi-tenant isolation (ensure zero cross-cooperative data leakage)
- [ ] Verify transactional registration, two-decimal NPR accuracy, and partial payment math
- [ ] Perform security testing (SQL injection prevention, CSRF, session/password security, tenant authorization checks)
- [ ] Fix bugs and refine responsive UI/UX

---

## Stage 8: Final Academic Packaging *(PENDING)*
- [ ] Finalize documentation consistency across all project files
- [ ] Capture screenshots and prepare User Manual
- [ ] Prepare technical report, sample demo data, and BCA viva presentation notes
