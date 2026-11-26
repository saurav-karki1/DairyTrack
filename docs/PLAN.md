# Project Plan — DairyTrack

## 1. Project Overview

**DairyTrack** is a multi-tenant, web-based dairy cooperative management system built as a **BCA 4th Semester** academic project for village-level dairy cooperatives in Nepal. Multiple independent dairy cooperatives can register and manage their operations on the same deployed application with complete server-side data isolation.

The system replaces paper registers and manual calculations for farmer registration, milk collection, quality testing, milk pricing, payment management (in NPR), dashboards, and financial reporting—using Python, Django, MySQL with parameterized raw SQL, and HTML/CSS/JavaScript.

## 2. Project Objectives

- **Support Multiple Independent Cooperatives:** Enable cooperative onboarding via a single registration flow while guaranteeing strict tenant isolation across all data and operations.
- **Provide Unified, Secure Authentication:** Offer one common login system (username or email + password), role-based dashboard redirection, password management, and cooperative-scoped employee management.
- **Digitize Core Dairy Workflows:** Automate farmer records, morning/evening collection entries, automatic amount calculations, flexible quality testing, configurable pricing, and full/partial farmer payments.
- **Ensure Configurable, Transparent Calculations:** Support both rate-chart and mathematical-formula pricing without code changes, preserve historical rates/tests/collections, and maintain two-decimal NPR accuracy.
- **Keep Architecture Clear & Academic-Ready:** Combine Django's authentication/session/security features with explicit parameterized raw SQL and plain HTML/CSS/JS so the system remains explainable for a BCA viva.

## 3. Development Roadmap

### Stage 1: Project Initialization and Documentation *(Current Stage — Baseline Established)*
- Initialize Python 3.14 `venv`, `Django 6.1.3`, `mysqlclient 2.3.2`, Django `config` project, and Git on `main`.
- Establish and synchronize project documentation (`README.md`, `AGENTS.md`, `docs/*`) capturing approved multi-tenant architecture, unified authentication, and pending design items.

### Stage 2: Requirements Analysis and System Design *(Next Priority)*
- **RBAC Design:** Define the detailed permission matrix for `Administrator`, `Milk Collection Operator`, and `Accountant`.
- **Quality Testing Specification:** Clarify exact laboratory inputs (`Fat`, `SNF`, lactometer reading), calculation methods, test validity rules, and how a new test establishes a pricing period.
- **Pricing Configuration Design:** Design the database-driven structures for both rate-chart and mathematical-formula pricing for a single common milk product.
- **Multi-Tenant Database Design:** Finalize the Entity Relationship Diagram (ERD), tenant-scoped tables (`cooperative_id`), keys, constraints, and `auth_user` integration strategy in `docs/DATABASE.md`.
- **UI & Workflow Design:** Map use cases, login/registration screens, role-specific dashboards, and cooperative workflows.

### Stage 3: MySQL Configuration and Database Implementation
- Add `.gitignore` and configure local MySQL connectivity in `config/settings.py` with safe credential handling.
- Execute finalized SQL DDL scripts to create multi-tenant MySQL tables, foreign keys, indexes, and constraints.
- Build a raw SQL database helper module supporting parameterized queries, tenant-scoping conventions, and explicit database transactions.
- Verify MySQL connection and transactional raw SQL operations.

### Stage 4: Authentication, Cooperative Onboarding, and App Foundation
- Build the common login page (username or email + password) with role-based dashboard redirection.
- Build the common cooperative registration page (transactional creation of cooperative + initial Administrator).
- Implement logout, password change, account activation/deactivation, and Administrator employee-creation screens.
- Enforce server-side tenant isolation and RBAC authorization checks across views.
- Create shared HTML5/CSS3/JS base templates and responsive role-aware navigation.

### Stage 5: Core Cooperative Modules
- **Farmer Management:** Cooperative-scoped farmer registration, unique IDs, status, profiles, and history.
- **Quality Testing Management:** Manually initiated testing with flexible intervals, historical retention, and pricing-period linkage per Stage 2 design.
- **Milk Pricing & Rate Management:** Source-code-free configuration for rate-chart and mathematical-formula pricing with historical preservation.
- **Milk Collection Management:** Morning/evening sessions, quantity entry, automatic rate/amount calculation, historical snapshot preservation, and duplicate safeguards.
- **Payment Management:** Flexible payment periods, accurate historical earnings calculation, full/partial/multiple payments, outstanding balance tracking, and double-settlement prevention.
- **Audit Logging:** Track authorized record corrections and critical configuration changes.

### Stage 6: Dashboard and Reporting
- Build role-appropriate, tenant-isolated dashboards (farmer counts, today's milk collection, collection value, pending payments, recent activity).
- Implement collection, quality-testing, payment statement, outstanding balance, and financial summary reports with custom date ranges.
- Add browser print styling and PDF export support where appropriate.

### Stage 7: Testing, Tenant Isolation Verification, and Refinement
- Test all functional workflows across all three roles.
- Explicitly test **multi-tenant isolation** to verify one cooperative cannot view or alter another cooperative's data.
- Verify transactional cooperative registration, two-decimal NPR calculations, partial payment balances, and historical rate/quality preservation.
- Perform security checks (parameterized SQL, CSRF, session/password security, authorization checks) and polish the UI.

### Stage 8: Final Academic Packaging
- Synchronize final documentation (`README.md`, `SPEC.md`, `DATABASE.md`, `TASKS.md`, `CHANGELOG.md`).
- Capture screenshots, write the user manual, and prepare technical documentation and demo data for BCA viva evaluation.
