# Changelog — DairyTrack

All notable changes to this project will be documented in this file.

## [0.2.0] - 2026-11-26 (Requirements & Documentation Baseline)

### Updated
- Expanded project documentation across all seven files to establish a complete BCA 4th Semester requirements and design baseline without modifying Django code or settings:
  - `README.md`: Added Nepal village dairy cooperative context, NPR currency, detailed stack rules, all 8 functional modules, and updated status.
  - `AGENTS.md`: Added role-based access control, two-decimal NPR financial precision, periodic quality testing, historical preservation, and raw SQL transaction rules.
  - `docs/PLAN.md`: Updated roadmap to the 8-stage development plan from initialization through academic packaging.
  - `docs/SPEC.md`: Documented all 3 user roles, 8 functional modules, periodic (non-daily) fat/SNF testing rules, flexible partial-payment settlement rules, 13 business rules, non-functional requirements, and out-of-scope boundaries.
  - `docs/TASKS.md`: Aligned checklist with all 8 development stages, keeping Stage 2–8 tasks pending.
  - `docs/DATABASE.md`: Added preliminary design for all 11 proposed entities, relationships, constraints, confirmed vs. pending database decisions, and raw SQL guidelines.

## [0.1.0] - 2026-11-26 (Project Initialization)

### Added
- Created Python virtual environment (`venv`) and installed `Django 6.1.3` and `mysqlclient 2.3.2`.
- Initialized Django project (`django-admin startproject config .`) and verified with `python manage.py check`.
- Initialized Git repository on the `main` branch.
- Added initial project documentation:
  - `README.md`
  - `AGENTS.md`
  - `docs/PLAN.md`
  - `docs/SPEC.md`
  - `docs/TASKS.md`
  - `docs/DATABASE.md`
  - `docs/CHANGELOG.md`
