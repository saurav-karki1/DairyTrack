# AGENTS.md

Mandatory instructions and architectural rules for AI coding agents working on **DairyTrack** (a BCA 4th Semester village-level dairy cooperative management system for Nepal).

## 1. Project Context & Stack

- **Language & Backend:** Python 3.14, Django 6.1.3
- **Database:** MySQL via `mysqlclient` (2.3.2)
- **Database Strategy:** Parameterized Raw SQL for all business data
- **Frontend:** HTML5, CSS3, and JavaScript
- **Target Scope:** Local single-cooperative web application (NPR currency); not a cloud/multi-cooperative SaaS platform.
- **Design Philosophy:** Prioritize correctness, simplicity, security, and code readability suitable for a BCA student project. Avoid overengineering.

## 2. Mandatory Working Rules

1. **Inspect Existing Code and Documentation First**
   - Always read `AGENTS.md`, `README.md`, and relevant files in `docs/` (`SPEC.md`, `DATABASE.md`, `PLAN.md`, `TASKS.md`) before making any changes.
   - Inspect existing Django settings, URLs, views, templates, static files, and SQL helper modules before editing.
   - Preserve working configurations and useful existing content; do not overwrite them without reason.

2. **Do Not Invent Unconfirmed Features or Rules**
   - Implement only requirements and schema elements confirmed in [docs/SPEC.md](docs/SPEC.md) and [docs/DATABASE.md](docs/DATABASE.md).
   - Do **not** invent milk pricing formulas, fixed rate charts, or unconfirmed business workflows.
   - Do **not** assume daily fat/SNF testing; milk quality testing is periodic according to cooperative rules.
   - Do **not** assume a farmer can only submit one collection per session without validating the actual workflow.
   - If a requirement or schema detail is marked **Pending** or is ambiguous, clarify it in documentation or ask the user before implementing.

3. **Avoid Unnecessary Dependencies**
   - Do not install extra Python packages, JavaScript frameworks, Node/npm toolchains, or heavy infrastructure unless explicitly approved.
   - Use Django's built-in capabilities (routing, authentication, sessions, CSRF protection, templates, static files) paired with plain HTML5, CSS3, and JavaScript.

4. **Strict Raw SQL Policy for Business Data**
   - Do **not** use the Django ORM (`models.Model` classes, ORM queries, or ORM migrations) for cooperative business data.
   - Django's internal authentication or framework tables may use Django's built-in mechanisms where appropriate.
   - All business-data queries must use **parameterized raw SQL** (`%s` placeholders via database cursor) to prevent SQL injection. Never build SQL strings by concatenating or formatting user input.
   - Use explicit database transactions for multi-step write operations (such as payment settlements or record corrections) so partial updates cannot occur.
   - Keep SQL queries organized in clean, modular helper functions with clear comments.

5. **Enforce Domain & Financial Integrity**
   - Enforce role-based access control (`Administrator / Cooperative Manager`, `Milk Collection Operator`, `Accountant`).
   - Store and calculate financial amounts in NPR with accuracy to **two decimal places** (e.g., `DECIMAL` in SQL and `Decimal` in Python—never binary floating-point for money).
   - Preserve historical quality test readings, historical pricing rules, collection snapshots, and payment records—never silently overwrite historical data.
   - Payment calculations must respect the applicable fat/SNF test result and rate rule for each historical collection (never retroactively apply the latest test result to past collections).

6. **Test Changes Thoroughly**
   - After modifying code or configuration, run `python manage.py check` and all relevant unit/integration/calculation checks.
   - Verify raw SQL operations, role permissions, input validation, and edge cases (such as partial payments and periodic quality test lookups).
   - Report checks as passing only when executed after the final edit and observed passing.

7. **Keep Documentation Synchronized**
   - Update [docs/TASKS.md](docs/TASKS.md) as tasks move from pending to completed.
   - Record notable changes in [docs/CHANGELOG.md](docs/CHANGELOG.md).
   - Update [docs/DATABASE.md](docs/DATABASE.md) and [docs/SPEC.md](docs/SPEC.md) whenever schema designs, pricing rules, or functional requirements are finalized or revised.
