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
- [x] Approve common authentication system (username/email login, role-based dashboard redirect, transactional cooperative registration)
- [x] Approve single common milk product for pricing (cow/buffalo-specific pricing not required) and both rate-chart & formula pricing methods
- [x] Approve manually initiated quality testing with flexible intervals
- [x] Create and synchronize project documentation (`README.md`, `AGENTS.md`, `docs/PLAN.md`, `docs/SPEC.md`, `docs/TASKS.md`, `docs/DATABASE.md`, `docs/CHANGELOG.md`)

---

## Stage 2: Remaining Design Tasks *(PENDING)*
- [ ] **RBAC Design:** Define detailed permission matrix for `Administrator`, `Milk Collection Operator`, and `Accountant`
- [ ] **Quality Testing Design:** Clarify exact laboratory inputs (`Fat`, `SNF`, lactometer reading), calculation method, and test validity / pricing-period boundary rules
- [ ] **Pricing Schema Design:** Finalize data structures for both rate-chart and mathematical-formula pricing configurations
- [ ] **Authentication Schema Strategy:** Confirm how `users` integrates with Django's `auth_user` to support username/email login and 1-to-1 cooperative membership
- [ ] **Collection & Payment Rules:** Confirm duplicate-collection handling and payment-to-collection settlement linking
- [ ] **Database Design:** Finalize multi-tenant ERD, table columns, keys, constraints, and indexes in `docs/DATABASE.md`
- [ ] **UI Planning:** Design page wireframes and role-based navigation flows (login, cooperative registration, dashboards, modules)

---

## Stage 3: MySQL Configuration & Database Implementation *(PENDING)*
- [ ] Create `.gitignore` (`venv/`, `__pycache__/`, local env/secret files)
- [ ] Configure local MySQL database connection in `config/settings.py` (preserving existing working setup)
- [ ] Write and execute SQL DDL scripts for all finalized multi-tenant tables
- [ ] Implement raw SQL execution helper module (parameterized queries, tenant-isolation helpers, explicit transactions)
- [ ] Test MySQL connectivity and transactional queries

---

## Stage 4: Authentication, Cooperative Onboarding & Foundation *(PENDING)*
- [ ] Implement common login view (username or email + password) and role-based dashboard redirection
- [ ] Implement common cooperative registration view using an atomic database transaction (cooperative + initial Administrator)
- [ ] Implement logout, password change, and user activation/deactivation
- [ ] Implement Administrator employee-management module (scoped to cooperative)
- [ ] Implement server-side tenant isolation and RBAC enforcement helpers/decorators
- [ ] Build base HTML5/CSS3/JS templates and responsive navigation

---

## Stage 5: Core Cooperative Modules *(PENDING)*
- [ ] Implement Farmer Management (cooperative-scoped registration, unique farmer ID, status, profile, history)
- [ ] Implement Quality Testing Management (manual test entry, flexible intervals, historical retention, pricing-period linkage)
- [ ] Implement Milk Pricing & Rate Management (configurable rate-chart and formula rules, historical preservation)
- [ ] Implement Milk Collection Management (morning/evening sessions, quantity, auto-calculation, snapshot preservation, duplicate safeguards)
- [ ] Implement Payment Management (flexible periods, historical calculation respect, full/partial/multiple payments, balance tracking, double-payment prevention)
- [ ] Implement Audit Logging for protected corrections and configuration changes

---

## Stage 6: Dashboard & Reporting *(PENDING)*
- [ ] Implement tenant-isolated, role-appropriate Dashboards
- [ ] Implement Collection Reports (daily, morning/evening sessions, farmer-wise, custom date range)
- [ ] Implement Quality Testing Reports
- [ ] Implement Farmer Payment Statements, Outstanding Balance Reports, and Financial Summaries
- [ ] Add browser print styling and PDF export support

---

## Stage 7: Testing, Tenant Isolation & Refinement *(PENDING)*
- [ ] Test all CRUD workflows and calculations across all three roles
- [ ] Verify strict multi-tenant isolation (ensure zero cross-cooperative data leakage)
- [ ] Verify transactional registration, two-decimal NPR accuracy, and partial payment math
- [ ] Perform security testing (SQL injection prevention, CSRF, session/password security, authorization checks)
- [ ] Fix bugs and refine responsive UI/UX

---

## Stage 8: Final Academic Packaging *(PENDING)*
- [ ] Finalize documentation consistency across all project files
- [ ] Capture screenshots and prepare User Manual
- [ ] Prepare technical report, sample demo data, and BCA viva presentation notes
