# AGENTS.md

Mandatory instructions and architectural rules for AI coding agents working on **DairyTrack** (a BCA 4th Semester multi-tenant dairy cooperative management system for Nepal).

## 1. Project Context & Stack

- **Language & Backend:** Python 3.14, Django 6.1.3
- **Database:** MySQL via `mysqlclient` (2.3.2)
- **Database Strategy:** Parameterized Raw SQL for all business data
- **Frontend:** HTML5, CSS3, and JavaScript
- **Architecture:** Multi-tenant (multi-cooperative) web application with strict server-side tenant isolation
- **Currency:** Nepalese Rupees (NPR) with two-decimal precision
- **Design Philosophy:** Prioritize functional correctness, tenant isolation, security, simplicity, and explainable code suitable for a BCA academic project. Avoid unnecessary infrastructure and overengineering.

## 2. Mandatory Working Rules

1. **Inspect Existing Code and Documentation First**
   - Always read `AGENTS.md`, `README.md`, and `docs/` (`PLAN.md`, `SPEC.md`, `TASKS.md`, `DATABASE.md`, `CHANGELOG.md`) before making changes.
   - Inspect existing Django settings, URLs, views, templates, static files, and SQL helpers before editing.
   - Preserve working configurations and unrelated changes; do not overwrite existing work without reason.

2. **Enforce Multi-Tenant Isolation on the Server Side**
   - Multiple independent dairy cooperatives use the same deployed application.
   - Every cooperative-specific query, view, form, calculation, report, and dashboard **must** filter and verify `cooperative_id` on the server side using the authenticated user's cooperative.
   - Never allow one cooperative to read, modify, or reference another cooperative's farmers, milk collections, quality tests, pricing configurations, payments, financial reports, or employee accounts.

3. **Respect Authentication & Role Rules**
   - Use **one common authentication system** (one common login page accepting username **or** email + password, and one common cooperative registration page).
   - Cooperative registration must create the cooperative and its initial Administrator inside a **single database transaction**.
   - Each user belongs to **exactly one** cooperative; farmers do not receive login accounts in the initial version.
   - Use Django authentication, secure password hashing, Django sessions, and CSRF protection. Never store plaintext passwords.
   - The three roles are `Administrator`, `Milk Collection Operator`, and `Accountant`. Do **not** invent or hardcode detailed RBAC permissions until the separate RBAC design is finalized.

4. **Strict Raw SQL Policy for Business Data**
   - Do **not** use the Django ORM (`models.Model` classes, ORM queries, or ORM migrations) for cooperative business data.
   - Django's built-in authentication/session/framework tables may use Django's standard mechanisms where appropriate.
   - All business-data queries must use **parameterized raw SQL** (`%s` placeholders via database cursor) to prevent SQL injection. Never concatenate or format user input into SQL strings.
   - Use explicit database transactions for multi-step writes (cooperative registration, payment settlements, authorized record corrections).
   - Keep SQL queries organized in clean, modular helper functions.

5. **Respect Approved vs. Pending Domain Rules**
   - Do **not** invent unconfirmed features, laboratory rules, or pricing formulas.
   - **Milk Pricing:** One common milk product is used for pricing; cow/buffalo-specific pricing is **not** required. Both rate-chart and mathematical-formula pricing methods are approved and must be configurable without editing source code.
   - **Quality Testing:** Manually initiated by the cooperative at flexible intervals (daily, every few days, weekly, every 15 days, monthly, or whenever required). Exact laboratory inputs (`Fat`, `SNF`, lactometer reading), calculation methods, and test validity rules are **PENDING DESIGN**—do not invent them.
   - **Financial & Historical Integrity:** Use `DECIMAL` / `Decimal` (2 decimal places) for NPR amounts. Never silently overwrite historical quality tests, pricing rules, collection snapshots, or payment records.

6. **Avoid Unnecessary Dependencies**
   - Do not install extra Python packages, JavaScript frameworks, or Node/npm build toolchains unless explicitly approved.
   - Use Django's built-in capabilities with plain HTML5, CSS3, and JavaScript.

7. **Test & Verify Changes**
   - After any code or configuration edit, run `python manage.py check` and relevant functional, calculation, security, and tenant-isolation checks.
   - Only report checks as passing when run after the final edit and observed passing.

8. **Keep Documentation Synchronized**
   - Keep `README.md`, `AGENTS.md`, and all `docs/` files aligned and free of contradictions.
   - Clearly distinguish **APPROVED** decisions, **PENDING** decisions, and **FUTURE** enhancements—never present proposed features as implemented.
   - Update `docs/TASKS.md` and `docs/CHANGELOG.md` whenever progress or architecture decisions change.
