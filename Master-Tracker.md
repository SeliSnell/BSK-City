# Master Tracker — Property Management & Operations Platform

> Update this file as tasks are completed. Mark items with `[x]` when done.

---

## PHASE 1 — Foundation & Core Management

### 1.1 Project Setup & Infrastructure
- [x] **P1-SETUP-01** — Django Project Scaffolding (config, split settings, apps directory, common utilities)
- [x] **P1-SETUP-02** — React + Vite Management Portal Scaffolding (Tailwind, React Router, Axios, folder structure — Port 5173)
- [x] **P1-SETUP-03** — Docker Compose Environment (Django, PostgreSQL, Redis, Celery worker, Celery beat containers)
- [x] **P1-SETUP-04** — Environment & Config Files (.env.example, dev/prod settings, CORS, API proxy)
- [x] **P1-SETUP-05** — Backend and Frontend Dockerfiles

### 1.2 Authentication & User Management
- [x] **P1-AUTH-01** — Custom User Model (email-based login, no username)
- [x] **P1-AUTH-02** — Auth API Endpoints (register, login, logout, current user profile)
- [x] **P1-AUTH-03** — Token-Based Authentication (DRF token auth, secure password hashing)
- [x] **P1-AUTH-04** — Password Reset Flow (request reset, confirm reset via token)
- [x] **P1-AUTH-05** — Frontend Auth Pages (login, register, forgot password screens)
- [x] **P1-AUTH-06** — Frontend Auth State (auth context, Axios token interceptor, protected route guards)
- [x] **P1-AUTH-07** — Management-Only Organization Registration (immediate admin access; no public Operations or Resident signup)
- [x] **P1-AUTH-08** — Portal-Scoped Sessions (independent sign-in/sign-out and password-change/reset session handling)
- [x] **P1-AUTH-09** — Role-Based Staff Invitations (signed activation links routed to Management or Operations)
- [x] **P1-AUTH-10** — Operations Invitation & Recovery Experience (staff activation, sign-in, password recovery, clear session errors)
- [x] **P1-AUTH-11** — Resident Activation & Recovery Experience (tenant invitations, sign-in, password recovery, portal-scoped sessions)

### 1.3 Organizations & Role-Based Access
- [x] **P1-ORG-01** — Organization Model & CRUD API (name, slug, type, logo, currency, timezone)
- [x] **P1-ORG-02** — Organization Membership Model (user ↔ org link with role and status)
- [x] **P1-ORG-03** — Role & Permission System (8 roles: platform admin through tenant, permission checks)
- [x] **P1-ORG-04** — Organization-Scoped Data Isolation (all querysets filtered by active org)
- [x] **P1-ORG-05** — Organization Switcher API (multi-org users can switch active org context)
- [x] **P1-ORG-06** — Frontend Org & Role Routing (org selector, redirect user to correct portal by role)

### 1.4 Property & Estate Hierarchy
- [x] **P1-PROP-01** — Estate Model & CRUD API (name, location, region, type, status, cover image)
- [x] **P1-PROP-02** — Building Model & CRUD API (estate link, building code, type, floors, status)
- [x] **P1-PROP-03** — Property Model & CRUD API (type, bedrooms, bathrooms, area, operational/listing/occupancy status)
- [x] **P1-PROP-04** — Property Unit Model & CRUD API (unit reference, type, floor, size, occupancy status)
- [x] **P1-PROP-05** — Property Photo & Document Uploads (private file storage, org-scoped access)
- [x] **P1-PROP-06** — Frontend Property Pages (estate list/detail, property list/detail/create/edit, unit management)

### 1.5 Property Ownership & Management Assignment
- [x] **P1-OWN-01** — Property Owner Model & CRUD API (individual/company, contact info, ID reference)
- [x] **P1-OWN-02** — Property Ownership Model & API (owner ↔ property link, joint ownership percentages)
- [x] **P1-OWN-03** — Property Management Assignment Model & API (managing org ↔ property, fee terms, status)
- [x] **P1-OWN-04** — Frontend Owner & Assignment Pages (owner list/detail, assign ownership, assign management)

### 1.6 Tenant Management
- [x] **P1-TEN-01** — Tenant Model & CRUD API (profile, contact, emergency contact, status, org-scoped)
- [x] **P1-TEN-02** — Occupant Model & API (additional household members linked to a tenancy)
- [x] **P1-TEN-03** — Frontend Tenant Pages (tenant list/detail/create/edit and tenancy-scoped occupant management)

### 1.7 Tenancy & Lease Lifecycle
- [x] **P1-LEASE-01** — Tenancy Model & CRUD API (model + CRUD API at `/api/v1/tenancies/`, org-scoped, role-gated, agreement-document download, validated and tested)
- [x] **P1-LEASE-02** — Tenancy Lifecycle Transitions (draft → pending → active → expired/terminated, server-validated via `apps/tenancies/services.py` state machine; transition endpoints + status lockdown on direct update)
- [x] **P1-LEASE-03** — Tenancy Overlap Validation (no two active tenancies on same unit in same period)
- [x] **P1-LEASE-04** — Tenancy Event History (auditable log of all status changes and term modifications)
- [x] **P1-LEASE-05** — Tenancy Document Uploads (signed agreements, supporting docs, private storage)
- [x] **P1-LEASE-06** — Frontend Tenancy Pages (tenancy list, create/edit form, lifecycle action buttons, document uploads, event timeline)

### 1.8 Rent Charges & Payment Recording
- [x] **P1-PAY-01** — Charge Model & API (`/api/v1/charges/`, organization-scoped CRUD; rent, deposit, service charge, utility, late fee, other; positive Decimal amounts, tenancy currency, due dates and validated billing periods; tested)
- [x] **P1-PAY-02** — Rent Schedule Generation (atomic, idempotent charges created on tenancy activation; supported frequencies, fixed/open-ended terms, daily Celery maintenance; tested)
- [x] **P1-PAY-03** — Payment Model & Recording API (`/api/v1/payments/`, org-scoped create/read; generated payment reference, positive Decimal amount, method/date/transaction reference, tenancy currency and recorder; immutable via API; tested)
- [x] **P1-PAY-04** — Payment Allocation Model & API (`/api/v1/payment-allocations/`, org-scoped create/read; completed payments only, same-tenancy validation, partial/split allocations, locked balance checks; immutable and tested)
- [x] **P1-PAY-05** — Outstanding Balance Calculation (computed per charge, tenancy, and tenant; organization-scoped read-only APIs; completed allocations only; currency-safe; tested)
- [x] **P1-PAY-06** — Payment Reversal with Audit Trail (authorized reversal endpoint, required reason, responsible user and timestamp, immutable audit record; reversed allocations release charge balance; tested)
- [x] **P1-PAY-07** — Receipt Generation as PDF (one immutable receipt per completed payment; scoped issue/read/download APIs; tenant-owned access; receipt and allocation snapshots; tested)
- [x] **P1-PAY-08** — Frontend Payment Pages (charge list, record payment form, payment history, allocation view, receipt download)

### 1.9 Management Dashboard
- [x] **P1-DASH-01** — Dashboard Stats API (total properties, occupied, vacant, active tenancies, expiring, rent billed, collected, outstanding, open maintenance)
- [x] **P1-DASH-02** — Frontend Management Dashboard (stat cards, occupancy chart, rent collection chart, recent payments, expiring tenancies)
- [x] **P1-DASH-03** — Dashboard Drill-Down Links (click any stat → navigate to filtered record list; property occupancy, active/expiring tenancies, and finance metrics link to matching filtered records)
- [x] **P1-DASH-04** — Dashboard Filters (date range, estate, property type, tenancy status; filters scope dashboard metrics and related activity)

### 1.10 Seed Data & Phase 1 Verification
- [x] **P1-SEED-01** — Seed Data Script (`python manage.py seed_demo_data`; idempotent development-only command creates two Ghanaian-context organizations and linked estates, buildings, properties, units, owners, tenants, tenancies, charges, payments, and allocations)
- [x] **P1-SEED-02** — Test Accounts Per Role (development-only accounts for all roles; shared password stored in an ignored local credentials file)
- [x] **P1-SEED-03** — Organization Isolation Test (API tests verify Org A users see only their own estate, property, unit, tenant, tenancy, charge, and payment data; cross-organization detail access is denied)
- [x] **P1-SEED-04** — End-to-End Workflow Test (API-driven property → tenant → approved/active tenancy → rent charges → payment/allocation → dashboard totals)
- [x] **P1-SEED-05** — Backend Unit Tests (tenancy overlap, payment allocation and balance calculation, role/permission enforcement)

---

## PHASE 2 — Resident Experience

### 2.1 Resident Portal Application (Port 5175)
- [x] **P2-PORT-01** — Tenant Invitation & Account Activation Flow (management sends/resends an email invitation; tenant sets a password through a one-time activation link that activates their resident membership)
- [x] **P2-PORT-02** — Resident Portal App Scaffolding & Mobile-First Layout (standalone `frontend-resident` app on Port 5175, own dev/prod Docker configuration and API proxy, responsive drawer/bottom nav)
- [x] **P2-PORT-03** — Resident Route Guards & Navigation (tenant role only, scoped to own tenancy)
- [x] **P2-PORT-04** — Resident Dashboard (current property, next payment due, outstanding balances by currency, recent activity; announcement count awaits P2-COMM)

### 2.2 Tenant Self-Service Features
- [x] **P2-SELF-01** — My Tenancy Page (own tenancy details, rental terms, dates, authorized agreement document view)
- [x] **P2-SELF-02** — My Payments Page (tenant-scoped charges and payment history, currency-separated balances, pagination, authorized receipt downloads)
- [x] **P2-SELF-03** — My Documents Page (resident-scoped agreements and inspection reports, tenant-owned receipt list and downloads)
- [x] **P2-SELF-04** — Profile Management (update account name and phone, change password, persist in-app notification category preferences; login email remains read-only)

### 2.3 Maintenance Requests — Tenant Side
- [x] **P2-MAINT-01** — Submit Maintenance Request (category, description, photo uploads, preferred access time)
- [x] **P2-MAINT-02** — Track Maintenance Request Status (view current status, management responses, timeline)
- [x] **P2-MAINT-03** — Confirm Resolution or Reopen Request (tenant feedback on completed work)

### 2.4 Announcements & In-App Notifications
- [x] **P2-COMM-01** — Announcement Model & Management API (create, set target audience, publish/schedule)
- [x] **P2-COMM-02** — Announcement Feed in Resident Portal (view announcements, mark as read)
- [x] **P2-COMM-03** — In-App Notification System (notification model, API, triggered by events)
- [x] **P2-COMM-04** — Notification Triggers (rent due, maintenance update, new announcement, tenancy expiry)
- [x] **P2-COMM-05** — Frontend Notification Bell & Feed (unread count badge, notification list, mark as read)
- [x] **P2-COMM-06** — Management Portal: Announcement Creator (compose, target audience selection, publish)

---

## PHASE 3 — Estate Operations

### 3.1 Operations Portal Application (Port 5174)
- [x] **P3-OPS-01** — Operations Portal App Scaffolding & Layout (Port 5174, operations & contractor task navigation)
- [x] **P3-OPS-02** — Operations Dashboard (open tickets, urgent maintenance, upcoming inspections, overdue jobs, contractor activity)

### 3.2 Full Maintenance Management
- [x] **P3-MAINT-01** — Maintenance Request Full Lifecycle (submitted → review → assigned → in progress → completed → confirmed)
- [x] **P3-MAINT-02** — Work Order Model & API (linked to request, assigned staff/contractor, scheduled date, status)
- [x] **P3-MAINT-03** — Work Order Assignment & Status Updates (assign, start, complete, add photos/notes)
- [x] **P3-MAINT-04** — Maintenance Cost Tracking (labour, materials, other costs per work order)
- [x] **P3-MAINT-05** — Before-and-After Photo Support & Maintenance History per Property
- [x] **P3-MAINT-06** — Frontend Maintenance Pages (request queue, work order detail, assignment panel, status updates, cost entry)

### 3.3 Contractor Management
- [x] **P3-CONTR-01** — Contractor Model & CRUD API (organization-scoped contractor profiles with name, company, service category, contact details, active status, filtering, and soft deletion)
- [x] **P3-CONTR-02** — Contractor Assignment to Work Orders & Scoped Job View (assign linked contractor profiles and restrict each contractor account to its assigned jobs)
- [x] **P3-CONTR-03** — Frontend Contractor Pages (contractor directory/detail and role-specific assigned job workspace)

### 3.4 Inspections & Property Handovers
- [x] **P3-INSP-01** — Inspection Model & API (move-in, routine, move-out, maintenance — with inspector and summary)
- [x] **P3-INSP-02** — Inspection Checklist Items (condition rating, comments, photos, required actions per area)
- [x] **P3-INSP-03** — Move-In & Move-Out Handover Records (key handover, meter readings, damage report, tenant/management acknowledgement)       
- [x] **P3-INSP-04** — Frontend Inspection Pages (create inspection, checklist form, handover form, inspection history)

---

## PHASE 4 — Advanced Features & Integrations

### 4.1 Online Payment Integration
- [ ] **P4-OPAY-01** — Payment Provider Abstraction Layer (pluggable interface, not hardcoded to one provider)
- [ ] **P4-OPAY-02** — Paystack Integration (initiate transaction, verify payment, process webhooks)
- [ ] **P4-OPAY-03** — Webhook Security & Idempotent Handling (signature validation, duplicate prevention, status sync)
- [ ] **P4-OPAY-04** — Frontend Tenant Online Payment Flow (select charge, pay online, see pending/confirmed status)
- [ ] **P4-OPAY-05** — Test Mode for Missing Credentials (labelled test mode, no fake production payments)

### 4.2 Advanced Financial Reporting
- [ ] **P4-FIN-01** — Arrears Monitoring & Reporting (arrears by tenant, by property, aging reports)
- [ ] **P4-FIN-02** — Income Reports (income by property, by estate, by period, payment method summaries)
- [ ] **P4-FIN-03** — Deposit Balance Tracking & Charge History Reports
- [ ] **P4-FIN-04** — Frontend Report Pages (filterable tables, charts, export)

### 4.3 Property Listings & Enquiries
- [ ] **P4-LIST-01** — Property Listing Model & API (sale/rent/both, asking price, description, published/draft status)
- [ ] **P4-LIST-02** — Property Enquiry Model & API (prospect capture, lifecycle: new → contacted → viewing → closed)
- [ ] **P4-LIST-03** — Frontend Listing & Enquiry Pages (listing management, enquiry inbox, status tracking)

### 4.4 Owner Portal
- [ ] **P4-OWNP-01** — Owner Portal Layout & Route Guards (scoped to owned properties only)
- [ ] **P4-OWNP-02** — Owner Dashboard (owned properties, occupancy, income summaries, maintenance activity)
- [ ] **P4-OWNP-03** — Owner Financial & Document Views (authorized rent summaries, shared documents, property reports)

### 4.5 Automated Reminders & External Notifications
- [ ] **P4-NOTIF-01** — Celery Beat Scheduled Rent Due Reminders (configurable X days before due date)
- [ ] **P4-NOTIF-02** — Tenancy Expiry Reminders (configurable X days before end date)
- [ ] **P4-NOTIF-03** — Email Notification Channel (send rent reminders, maintenance updates, announcements via email)
- [ ] **P4-NOTIF-04** — SMS & WhatsApp Notification Channels (integration-ready, not mandatory for core app)

### 4.6 Audit Logging & Platform Administration
- [ ] **P4-AUDIT-01** — Audit Log Model & Recording (login, data changes, financial events, permission changes — immutable)
- [ ] **P4-AUDIT-02** — Audit Log API (admin-only, filterable by user, action, entity, date range)
- [ ] **P4-AUDIT-03** — Frontend Audit Log Viewer (searchable, filterable log table)
- [ ] **P4-AUDIT-04** — Platform Super Admin Tools (organization management, platform settings, suspend/activate orgs)

---

## Progress Summary

| Phase | Focus | Tasks | Done | Status |
|---|---|---|---|---|
| **Phase 1** | Foundation — Setup, Auth, Orgs, Properties, Tenants, Tenancies, Payments, Dashboard | 58 | 58 | ✅ Complete |
| **Phase 2** | Resident Experience — Tenant Portal, Self-Service, Maintenance, Notifications | 17 | 17 | ✅ Complete |
| **Phase 3** | Estate Operations — Maintenance Workflow, Contractors, Inspections, Handovers | 15 | 15 | ✅ Complete |
| **Phase 4** | Advanced — Online Payments, Reporting, Listings, Owner Portal, Automations | 23 | 0 | ⬜ Not Started |
| **Total** | | **113** | **90** | |
