# Project Plan — DairyTrack

## 1. Project Overview

**DairyTrack** is a web-based dairy cooperative management system designed for village-level dairy cooperatives in Nepal. Built as a **BCA 4th Semester** academic project, it digitizes daily cooperative operations—replacing paper registers and manual calculations for farmer registration, milk collection, periodic quality testing, milk pricing, payment settlement (in NPR), and reporting.

The project emphasizes functional correctness, clean architecture, transparent raw SQL database logic, and straightforward maintainability over unnecessary infrastructure or commercial-scale complexity.

## 2. Project Objectives

- **Digitize Cooperative Operations:** Replace manual registers for farmer profiles, morning/evening cow and buffalo milk collections, quality readings, and payment settlements.
- **Support Real Cooperative Workflows:** Handle periodic (non-daily) fat/SNF quality testing, configurable pricing rules, and flexible payment periods with partial payment tracking.
- **Maintain Clear, Explainable Architecture:** Use Django for routing, authentication, sessions, and security while executing all business-data operations via parameterized raw SQL on MySQL.
- **Deliver an Accessible Interface:** Provide a responsive, easy-to-use frontend built with standard HTML5, CSS3, and JavaScript.
- **Ensure Accuracy & Auditability:** Maintain two-decimal financial precision, preserve historical quality/rate records, enforce role-based access, and log critical modifications.
- **Prepare Complete Academic Documentation:** Produce clear technical, database, and user documentation suitable for BCA evaluation and viva demonstration.

## 3. Development Roadmap

### Stage 1: Project Initialization and Documentation *(Current Stage)*
- Set up Python 3.14 virtual environment (`venv`), install `Django 6.1.3` and `mysqlclient 2.3.2`.
- Initialize Django project (`config`) and verify health via `python manage.py check`.
- Initialize Git repository on the `main` branch.
- Establish baseline project documentation (`README.md`, `AGENTS.md`, `docs/PLAN.md`, `docs/SPEC.md`, `docs/TASKS.md`, `docs/DATABASE.md`, `docs/CHANGELOG.md`).

### Stage 2: Requirements Analysis and System Design
- Perform use-case analysis for all three user roles (`Administrator / Cooperative Manager`, `Milk Collection Operator`, `Accountant`).
- Design detailed operational workflows (collection entry, periodic quality test linkage, payment settlement, and correction authorization).
- Create the Entity Relationship Diagram (ERD) and finalize the normalized MySQL database schema.
- Confirm business calculation rules (exact milk pricing chart/formula and quality test effective-period rules).
- Plan UI screens, page layouts, and navigation flows.

### Stage 3: MySQL Configuration and Database Implementation
- Configure MySQL database connection in Django (`config/settings.py`) with safe local credential handling and `.gitignore`.
- Finalize and execute SQL DDL scripts to create all MySQL tables, keys, constraints, and indexes.
- Implement a clean raw SQL database access layer (parameterized queries, connection/cursor helpers, transaction management).
- Test basic database connectivity and CRUD query operations.

### Stage 4: Authentication and Application Foundation
- Implement secure login and logout using Django authentication and session handling.
- Build employee/user account management for administrators.
- Implement role-based access control (RBAC) across views and navigation.
- Create base HTML5/CSS3/JS templates, shared layout, responsive navigation, and client-side UI helpers.

### Stage 5: Core Application Modules
- **Farmer Management:** Registration with unique farmer IDs, status management, profile details, and history views.
- **Milk Collection Management:** Morning/evening session entry for cow/buffalo milk, quantity entry, automatic lookup of applicable quality readings and rates, calculation, and duplicate-entry safeguards.
- **Periodic Quality Testing:** Testing schedule configuration, historical fat/SNF test entry, and traceability from collection records.
- **Milk Rate Management:** Configurable cow/buffalo fat/SNF rate rules with historical preservation.
- **Payment Management:** Flexible payment periods, earnings calculation honoring historical quality/rate records, full/partial/multiple payments, balance tracking, and double-settlement prevention.

### Stage 6: Dashboard and Reporting
- Build the cooperative summary dashboard (farmer counts, today's milk totals by type, collection value, pending payments, recent activity).
- Implement collection reports (daily, session-wise, farmer-wise, milk-type, custom date range) and quality testing reports.
- Implement payment statements, outstanding balance reports, and daily/weekly/monthly financial summaries.
- Add browser print formatting and PDF export support where appropriate.

### Stage 7: Testing and Refinement
- Perform end-to-end functional testing across all modules and user roles.
- Verify financial calculation accuracy (2 decimal places), historical quality/rate traceability, and partial payment math.
- Conduct security checks (SQL injection prevention via parameterized SQL, CSRF, role-based route protection, input validation).
- Fix bugs and refine UI responsiveness and usability.

### Stage 8: Final Academic Packaging
- Review and finalize all technical documentation (`README.md`, `SPEC.md`, `DATABASE.md`, `TASKS.md`, `CHANGELOG.md`).
- Capture application screenshots and prepare a concise user manual.
- Compile final technical documentation and prepare demonstration data/notes for BCA viva presentation.
