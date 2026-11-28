# System Specification — DairyTrack

This specification clearly distinguishes **APPROVED** requirements, **PENDING** design decisions, and **FUTURE** enhancements.

---

## 1. Purpose & Multi-Tenant Architecture *(APPROVED)*

**DairyTrack** is a **multi-tenant** web-based dairy cooperative management system designed for village-level dairy cooperatives in Nepal (currency: **Nepalese Rupees / NPR**).

- Multiple independent dairy cooperatives can register and use the same deployed application.
- **Strict Tenant Isolation:** Each cooperative's data must be completely isolated on the server side. A cooperative must **never** access, view, or modify another cooperative's:
  - Farmers
  - Milk collection records
  - Quality-testing records
  - Pricing configurations
  - Payments
  - Financial reports
  - Employee accounts

---

## 2. Authentication & Account Architecture *(APPROVED)*

DairyTrack uses a **single-administrator-per-cooperative** authentication model.

### 2.1 Login
- One common login page (`/login/`).
- The cooperative Administrator authenticates using **username OR email** and password.
- Successful login redirects to the cooperative's administrator dashboard *(backend redirect pending)*.
- No separate login pages for operators or accountants.

### 2.2 Cooperative Registration
- One common registration page (`/register/`) for new dairy cooperatives.
- Collects cooperative information (Cooperative Name, optional Registration Number, Address, Contact Number, Email Address) and the initial administrator's account information (Full Name, Username, Email Address, Password, Confirm Password).
- In the backend implementation, registration will create the new cooperative and its initial Administrator account in a **single database transaction** so incomplete registrations cannot be left behind.

### 2.3 Account Relationships
- One cooperative registration creates **one** cooperative account and **one** initial Administrator account.
- Each administrator account belongs to **exactly one** cooperative.
- **Employees and farmers do not receive login accounts.** Employee records are managed by the Administrator as cooperative data without separate employee authentication.

### 2.4 Authentication Security *(Backend Implementation PENDING)*
- Use Django authentication and secure password hashing (never store plaintext passwords).
- Use Django sessions and CSRF protection.
- Support logout and password changes.
- Enforce server-side **cooperative-level (tenant)** authorization so an administrator can only access their own cooperative's data.

---

## 3. Administrator Access Scope *(APPROVED)*

The cooperative **Administrator** accesses and manages all cooperative modules from the administrator dashboard:
- Employee details (non-login cooperative staff records)
- Farmer details
- Milk collection records
- Fat and SNF quality records
- Milk pricing configurations
- Farmer payments
- Financial and operational reports and system settings

*(No multi-role authentication or separate employee login system is required.)*

---

## 4. Functional Modules

### Module 1: Authentication and Cooperative Onboarding *(Frontend UI COMPLETED / Backend PENDING)*
- **Implemented (Frontend Only):**
  - Common Login page (`templates/accounts/login.html` at `/login/`) with DairyTrack branding, Username/Email field, Password field with visibility toggle, Remember Me checkbox (UI only), client-side validation, and error/status message areas.
  - Cooperative Registration page (`templates/accounts/register.html` at `/register/`) with Cooperative Information and Initial Administrator Information sections, password visibility toggles, client-side validation (required fields, email, phone, password match), and navigation back to Login.
- **Pending (Backend Implementation):**
  - Django authentication verification, session management, password hashing, logout, password change, transactional MySQL cooperative + administrator creation, and cooperative-level authorization enforcement.

### Module 2: Farmer Management *(Frontend UI COMPLETED / Backend PENDING)*
- **Implemented (Frontend Only):**
  - Farmer Management page (`templates/dashboard/farmers.html` at `/farmers/`) with total farmer count, live search by name or phone number, listing table (`Farmer ID`, `Full Name`, `Phone Number`, `Address`, `Actions`), Add/Edit Farmer modal with client-side validation strictly limited to the three confirmed fields (`Full Name`, `Phone Number`, `Address`), View farmer details modal, and Delete confirmation modal using clearly separated `DUMMY_DATA`.
- **Pending (Backend Implementation):**
  - Parameterized raw SQL CRUD against MySQL scoped by `cooperative_id` once the database connection and finalized schema are ready.
- **Rules:** One cooperative administrator manages all farmers; farmers do not have login accounts.

### Module 3: Milk Collection Management *(Frontend UI COMPLETED / Backend PENDING)*
- **Implemented (Frontend Only):**
  - Daily Milk Collection page (`templates/dashboard/milk_collection.html` at `/milk-collection/`) with `Today's Total Collection`, `Morning Collection`, and `Evening Collection` summary cards, farmer search, date/session filters, collection table (`Collection ID`, `Farmer Name`, `Date`, `Session`, `Quantity (Litres)`, `Actions`), Add/Edit modal with searchable farmer dropdown and strictly 4 fields (`Farmer`, `Collection Date`, `Session`, `Quantity (Litres)`), View details modal, and Delete confirmation modal using `DUMMY_DATA`.
- **Approved Rules & Pending Backend:**
  - **One common milk category** — no Cow/Buffalo selection or separate milk types.
  - Record daily milk collections with `Morning` and `Evening` sessions in litres, belonging to a registered farmer.
  - Pending backend work: MySQL persistence via parameterized raw SQL scoped by `cooperative_id`, quality/rate snapshot linkage, automatic NPR amount calculation (2 decimal places), and duplicate-entry safeguards.

### Module 4: Quality Testing Management *(Core APPROVED / Lab & Validity Rules PENDING DESIGN)*
- **APPROVED:**
  - Quality testing is **manually initiated** by the cooperative.
  - Testing intervals are flexible: **daily, every few days, weekly, every 15 days, monthly, or whenever required**.
  - Fat and SNF are key quality measurements.
  - A new test can establish a new pricing period.
  - Historical test records must be preserved and never silently overwritten.
- **PENDING DESIGN:**
  - Exact laboratory inputs required per test (`Fat`, `SNF`, lactometer reading).
  - Laboratory calculation method (if any derived values are computed).
  - Test validity handling and exact rules determining how a test maps to collections and establishes a pricing period.

### Module 5: Milk Pricing & Rate Management *(Core APPROVED / Exact Schemas PENDING DESIGN)*
- **APPROVED:**
  - One common milk product for pricing purposes (no separate cow/buffalo pricing needed).
  - **Both** rate-chart and mathematical-formula pricing methods are approved.
  - Pricing configuration must be manageable through the application UI without modifying source code.
  - Historical pricing configurations must be preserved so past calculations remain intact.
- **PENDING DESIGN:**
  - Exact rate-chart table layout and mathematical-formula structure/parameters.

### Module 6: Payment Management *(APPROVED)*
- Flexible payment periods (daily, weekly, fortnightly, monthly, custom date ranges).
- Calculate farmer earnings from eligible collections accurately to **two decimal places** (NPR), respecting historical test results and rates for each collection.
- Support full payments, partial payments, multiple payments, and automatic outstanding balance tracking.
- Maintain complete payment history, generate farmer payment statements, and prevent double payment or duplicate settlement.

### Module 7: Dashboard *(APPROVED — Pending Implementation)*
Display tenant-isolated cooperative summaries on the administrator dashboard:
- Total registered farmers and active farmers
- Today's milk collection quantity and total collection value (NPR)
- Pending farmer payments (NPR)
- Recent collection activities

### Module 8: Reports *(APPROVED)*
Provide tenant-isolated, printable reports (with browser print and PDF export support where appropriate):
- Daily collection reports and morning/evening session reports
- Farmer-wise collection reports
- Quality testing history reports
- Farmer payment statements and outstanding balance reports
- Daily, weekly, monthly, and custom date-range financial summaries

---

## 5. Business Rules *(APPROVED)*

1. Every cooperative operates as an isolated tenant; cross-cooperative data access is strictly prohibited.
2. Each cooperative has one initial Administrator account belonging to exactly one cooperative; cooperative registration atomically creates one cooperative and its Administrator. Employees and farmers do not receive login accounts.
3. Farmers must have a unique identification number within their cooperative.
4. Every milk collection must belong to a registered farmer of the same cooperative and specify a `Morning` or `Evening` session.
5. One common milk product is used for pricing; cow/buffalo-specific pricing is not required.
6. Quality testing is manually initiated by the cooperative on flexible intervals and can establish a new pricing period.
7. Both rate-chart and mathematical-formula pricing methods must be configurable without code edits.
8. Historical quality tests, pricing configurations, collection calculations, and payment transactions must be preserved and never silently overwritten.
9. All monetary values (NPR) must be accurate to two decimal places.
10. Payment periods support custom start/end dates; partial payments must accurately preserve remaining balances and prevent duplicate settlement.
11. Authorized record corrections and critical changes must be restricted by server-side authorization and recorded in an audit log.

---

## 6. Technical & Non-Functional Requirements *(APPROVED)*

| Area | Requirement / Constraint |
| --- | --- |
| **Stack** | Python 3.14, Django 6.1.3, MySQL (`mysqlclient` 2.3.2), HTML5, CSS3, JavaScript |
| **Database Access** | Parameterized raw SQL (`%s`) for all business-data operations; no Django ORM for business data |
| **Tenant Security** | Server-side `cooperative_id` isolation on every business query and endpoint |
| **Auth Security** | Django auth password hashing, sessions, CSRF protection, server-side tenant isolation |
| **Data Accuracy** | `DECIMAL` / `Decimal` arithmetic to 2 decimal places for NPR money |
| **Usability & UI** | Simple, responsive HTML5/CSS3/JS interface suitable for village cooperative staff |
| **Integrity & Reliability** | Normalized relational schema, explicit transactions, server + client validation, graceful error handling |
| **Maintainability** | Clean, modular, well-documented code suitable for a BCA academic project |
| **Backup & Demo Readiness** | Local MySQL deployment supporting `mysqldump` backups and clean BCA viva demonstration |

---

## 7. Future Enhancements & Initial-Scope Boundaries *(FUTURE / OUT OF SCOPE)*

The following are outside the initial version and classified as **FUTURE** enhancements or out-of-scope items:
- Farmer login accounts or farmer self-service mobile/web portal.
- Online payment gateway integration (e.g., eSewa, Khalti, bank transfers).
- Cloud hosting, container orchestration, or commercial production DevOps infrastructure.
- Native Android/iOS mobile applications.
- Automated hardware integration (milk analyzers, electronic weighing scales, SMS gateways).
