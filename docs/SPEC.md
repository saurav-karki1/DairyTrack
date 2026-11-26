# System Specification — DairyTrack

## 1. Purpose & Scope

**DairyTrack** is a web-based dairy cooperative management system tailored for village-level dairy cooperatives in Nepal (using Nepalese Rupees, NPR). It replaces manual registers and hand calculations for farmer records, milk collection, periodic quality testing, milk pricing, payment management, and reporting.

This document establishes the confirmed functional requirements, user roles, use cases, business rules, technical constraints, non-functional requirements, and out-of-scope boundaries. Items intentionally deferred to Stage 2 design are explicitly marked as pending.

---

## 2. User Roles & Permissions

The system supports **three primary roles** with role-based access control (RBAC). **Farmers do not have individual login accounts** in the initial version.

### 2.1 Administrator / Cooperative Manager
- Manage employee user accounts (create, edit, activate/deactivate, assign roles).
- Register and manage farmer profiles.
- Configure milk quality testing schedules.
- Manage milk pricing rules and rate configurations.
- View all milk collection records.
- Manage payment periods.
- View all financial and operational reports.
- Manage cooperative/system settings.
- Authorize protected record corrections (logged in audit trail).

### 2.2 Milk Collection Operator
- View registered farmer information.
- Record daily milk collections (select morning or evening session, cow or buffalo milk, enter quantity in litres).
- View applicable periodic quality readings (fat/SNF) and milk rates for collections.
- View milk collection history.

### 2.3 Accountant
- View milk collection records and calculated farmer earnings.
- Manage payment periods (daily, weekly, fortnightly, monthly, custom date ranges).
- Record full or partial farmer payments and multiple payments per period.
- Track outstanding balances.
- Generate farmer payment statements and financial reports.

---

## 3. Functional Modules & Use Cases

### Module 1: Authentication and User Management
- Secure login and logout via Django authentication and sessions.
- Password hashing using Django's built-in authentication mechanisms.
- Employee user account management (Administrator only).
- Role-based permission enforcement on all views and actions to block unauthorized operations.

### Module 2: Farmer Management
- Register farmers and generate unique farmer identification numbers.
- Store farmer details: name, address, phone number, and registration date.
- Support `Active` and `Inactive` farmer status.
- Edit farmer details.
- View individual farmer profiles along with milk collection history and payment history.

### Module 3: Milk Collection Management
- Support both **Cow** and **Buffalo** milk types.
- Support **Morning** and **Evening** collection sessions; authorized users select the relevant session.
- Record for each collection:
  - Farmer ID
  - Collection date
  - Collection session (`Morning` / `Evening`)
  - Milk type (`Cow` / `Buffalo`)
  - Quantity in litres
  - Applicable fat reading (from periodic quality test)
  - Applicable SNF reading (from periodic quality test)
  - Applicable milk rate (NPR)
  - Calculated amount (NPR, 2 decimal places)
  - Recorded operator (user)
- Prevent accidental duplicate entries appropriately without assuming a strict single-entry-per-session limit before validating the cooperative's real workflow in Stage 2.

### Module 4: Milk Quality Testing (Periodic — NOT Daily)
> **Critical Domain Rule:** Fat and SNF are **not** measured daily. The cooperative checks milk quality periodically according to its own configured schedule.

- **Supported Testing Schedules:** Weekly, every 15 days, monthly, and custom configurable intervals (do not hardcode a 15-day interval).
- **Requirements:**
  1. Administrator can configure the cooperative's testing frequency/schedule.
  2. Record the date of every quality test.
  3. Store **fat** and **SNF** values separately.
  4. Retain all historical test results; never overwrite old quality readings.
  5. Each milk collection must use the applicable quality result according to the configured testing policy.
  6. The applicable quality test record must remain directly traceable from each collection record.
  7. A newly recorded test affects the appropriate subsequent collection/payment period according to the configured rules.
- **Illustrative Example *(example only, not a hardcoded rule)*:**
  - *November 1:* Quality test records Fat `4.0` and SNF `8.5`.
  - *November 2–14:* Applicable collections reference that November 1 result.
  - *November 15:* New quality test records Fat `4.2` and SNF `8.6`.
  - *Subsequent applicable collections:* Reference the November 15 result.

### Module 5: Milk Pricing and Rate Management
- Milk pricing is based on **fat** and **SNF**.
- Support separate rate configurations for **cow** and **buffalo** milk where required.
- Support configurable fat/SNF-based pricing supplied/defined by the cooperative.
- Store historical pricing configurations; never silently overwrite past rates.
- Automatically calculate the applicable rate when recording/evaluating collections and preserve the exact applied rate on each saved collection record.
- **Pending Stage 2 Design:** Exact rate-chart structure and pricing formula are not yet finalized and must not be invented.

### Module 6: Payment Management
- **Flexible Payment Periods:** Support daily, weekly, fortnightly, monthly, and custom start/end date settlements.
- **Requirements:**
  - Calculate farmer earnings from eligible milk collections in NPR (accurate to 2 decimal places).
  - **CRITICAL:** Earnings and payment calculations must respect the applicable historical fat/SNF quality test and rate configuration for each collection—never apply the latest test result retroactively to historical collections.
  - Generate farmer payment statements.
  - Support full payments, partial payments, and multiple payments against a period/balance.
  - Calculate and track remaining outstanding balances.
  - Maintain complete payment transaction history.
  - Prevent double payment or duplicate settlement of already settled collections/periods.
- **Illustrative Partial Payment Example:**
  - Total earnings: `Rs. 15,000.00`
  - First payment: `Rs. 5,000.00`
  - Second payment: `Rs. 4,000.00`
  - Outstanding balance: `Rs. 6,000.00`

### Module 7: Dashboard
Display a live operational summary:
- Total registered farmers
- Active farmers
- Today's milk collection (total quantity)
- Cow milk quantity (today)
- Buffalo milk quantity (today)
- Total collection value (NPR)
- Pending farmer payments (NPR)
- Recent collection activities

### Module 8: Reports
Provide filterable, printable reports (with browser print and PDF export support where appropriate):
- Daily collection reports
- Morning and evening session collection reports
- Farmer-wise collection reports
- Cow and buffalo milk reports
- Periodic milk quality testing reports
- Farmer payment statements
- Outstanding balance reports
- Daily, weekly, and monthly financial summaries
- Custom date-range reports

---

## 4. Business Rules

1. Every farmer must have a unique identification number.
2. Every milk collection must be associated with a registered farmer.
3. Milk type must be identified as `Cow` or `Buffalo`.
4. Collection session must be identified as `Morning` or `Evening`.
5. Fat and SNF are measured periodically according to cooperative policy, not daily.
6. Historical quality test results must be retained and never overwritten.
7. Collections must reference the applicable quality test and pricing configuration.
8. All financial calculations (NPR) must be accurate to two decimal places.
9. Payment periods can have custom start and end dates.
10. Partial payments must preserve and accurately update the remaining outstanding balance.
11. Only authorized users can modify protected records.
12. Important modifications (such as authorized record corrections or rule changes) must be recorded in an audit log.
13. Historical collection and payment records must not be silently overwritten.

---

## 5. Technical Constraints

| Area | Constraint |
| --- | --- |
| **Backend** | Python 3.14 and Django 6.1.3 |
| **Database** | Local MySQL database connected via `mysqlclient` 2.3.2 |
| **Database Access** | **Parameterized Raw SQL only** for business data (no Django ORM models/queries for cooperative data; Django internal auth tables may use built-in mechanisms where appropriate) |
| **Frontend** | Standard HTML5, CSS3, and JavaScript (no unnecessary JS frameworks or build tools) |
| **Dependencies** | Minimal dependencies; avoid adding unapproved packages |
| **Currency & Locale** | Nepalese Rupees (NPR), village dairy cooperative in Nepal |

---

## 6. Non-Functional Requirements

- **Usability:** Clean, intuitive forms and tables suitable for daily use by cooperative staff with basic computer literacy.
- **Responsive Interface:** Layouts built with HTML5/CSS3 that adapt cleanly across desktop, laptop, and tablet viewports.
- **Data Accuracy:** Exact decimal arithmetic (`DECIMAL` in MySQL, `Decimal` in Python) to two decimal places for quantities, readings, rates, and NPR amounts.
- **Security:** Django CSRF protection on state-changing requests, secure session handling, hashed passwords, and parameterized SQL queries to prevent SQL injection.
- **Role-Based Access:** Server-side role verification on every protected route and action.
- **Data Validation:** Both client-side (HTML5/JS) and strict server-side validation before database writes.
- **Maintainability:** Clear, modular Python/Django code and readable SQL helpers appropriate for a BCA student project.
- **Database Integrity:** Normalized relational tables with primary keys, foreign keys, unique constraints, and transactional writes.
- **Error Handling:** Graceful validation messages and safe handling of database or input errors without exposing sensitive stack traces.
- **Backup & Recovery:** Support standard MySQL dump/restore procedures (`mysqldump`) for local cooperative data backups.
- **Academic Demonstration Readiness:** Reproducible local setup, clear documentation, and support for clean sample/demo walkthroughs during BCA evaluation.

---

## 7. Out-of-Scope Features (Initial Version)

The following are explicitly excluded from the initial version:
- Individual login accounts or self-service portal for farmers.
- Cloud hosting, container orchestration, or production DevOps infrastructure.
- Online payment gateway integrations (e.g., eSewa, Khalti, bank APIs).
- Multi-cooperative / multi-tenant SaaS architecture.
- Native mobile apps (Android/iOS).
- Daily mandatory fat/SNF entry per collection.
