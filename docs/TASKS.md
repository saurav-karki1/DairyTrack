# Task Tracker — DairyTrack

## Stage 1: Project Initialization and Documentation
- [x] Create and activate Python 3.14 virtual environment (`venv`)
- [x] Install `Django 6.1.3` and `mysqlclient 2.3.2`
- [x] Initialize Django project (`django-admin startproject config .`)
- [x] Verify baseline project health (`python manage.py check`)
- [x] Initialize Git repository on `main` branch
- [x] Create and populate `README.md`
- [x] Create and populate `AGENTS.md`
- [x] Create and populate `docs/PLAN.md`
- [x] Create and populate `docs/SPEC.md`
- [x] Create and populate `docs/TASKS.md`
- [x] Create and populate `docs/DATABASE.md`
- [x] Create and populate `docs/CHANGELOG.md`

## Stage 2: Requirements Analysis and System Design
- [ ] Conduct use-case analysis for Administrator, Milk Collection Operator, and Accountant
- [ ] Validate duplicate-collection workflow rules (e.g., whether multiple entries per farmer per session can legitimately occur)
- [ ] Finalize periodic quality test policy rules (effective date matching for collections/payments)
- [ ] Finalize milk pricing formula and rate-chart structure for cow and buffalo milk
- [ ] Confirm `users` integration strategy with Django's authentication tables
- [ ] Confirm whether `collection_sessions` requires a dedicated table or constrained column
- [ ] Design complete Entity Relationship Diagram (ERD) and finalize MySQL schema in `docs/DATABASE.md`
- [ ] Plan UI wireframes, pages, and role-based navigation flow

## Stage 3: MySQL Configuration and Database Implementation
- [ ] Add `.gitignore` (excluding `venv/`, `__pycache__/`, local env/credential files)
- [ ] Configure local MySQL database and Django `DATABASES` setting in `config/settings.py`
- [ ] Write and execute MySQL schema creation script (tables, PKs, FKs, constraints, indexes)
- [ ] Implement raw SQL helper module (parameterized query execution and transaction helpers)
- [ ] Test MySQL connectivity and basic raw SQL operations

## Stage 4: Authentication and Application Foundation
- [ ] Implement login and logout views and templates
- [ ] Implement employee user account management (Administrator role)
- [ ] Implement role-based access control decorators/helpers (`Admin`, `Operator`, `Accountant`)
- [ ] Build base HTML5/CSS3/JS layout, responsive navigation, and shared UI components

## Stage 5: Core Application Modules
- [ ] Implement Farmer Management (registration, unique ID, edit, active/inactive, profile & history)
- [ ] Implement Periodic Milk Quality Testing (schedule config, test recording, historical preservation)
- [ ] Implement Milk Pricing & Rate Management (cow/buffalo rate charts, historical preservation)
- [ ] Implement Milk Collection Management (morning/evening, cow/buffalo, quality/rate lookup, saved snapshot, duplicate checks)
- [ ] Implement Payment Management (flexible periods, historical-rate earnings calculation, full/partial/multiple payments, balance tracking, double-payment prevention)
- [ ] Implement Audit Logging for protected edits and critical actions

## Stage 6: Dashboard and Reporting
- [ ] Implement Dashboard metrics (farmers, today's cow/buffalo totals, collection value, pending payments, recent activity)
- [ ] Implement Collection Reports (daily, session-wise, farmer-wise, milk-type, custom date range)
- [ ] Implement Periodic Quality Testing Reports
- [ ] Implement Farmer Payment Statements, Outstanding Balance Reports, and Financial Summaries
- [ ] Add browser print styling and PDF export support

## Stage 7: Testing and Refinement
- [ ] Run functional tests across all modules and user roles
- [ ] Verify calculation accuracy (2 decimal places, historical fat/SNF & rate retention, partial payments)
- [ ] Perform security checks (parameterized SQL, CSRF, RBAC enforcement, server-side validation)
- [ ] Fix identified bugs and polish responsive UI/UX

## Stage 8: Final Academic Packaging
- [ ] Verify all documentation (`README.md`, `SPEC.md`, `DATABASE.md`, `TASKS.md`, `CHANGELOG.md`) reflects the final codebase
- [ ] Capture application screenshots and prepare User Manual
- [ ] Finalize technical documentation and prepare sample demo data for BCA viva
