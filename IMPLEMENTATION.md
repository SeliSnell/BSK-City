# IMPLEMENTATION — Property Management & Operations Platform

## 1. What We Are Building

A centralized digital platform for managing properties, tenants, tenancy agreements, rent collection, maintenance, inspections, and day-to-day estate operations.

The platform replaces scattered Excel spreadsheets, WhatsApp conversations, paper documents, and manual record-keeping with a proper operational system where every property, tenant, tenancy, payment, and maintenance activity has a digital record.

### Who It's For
- Property developers managing their own estates (e.g., BSK City)
- Property management companies managing properties for multiple owners
- Independent landlords managing personal property portfolios

### What Makes It Different From a Dashboard
Every feature connects to real backend logic. There are no decorative statistics, fake buttons, or placeholder forms. If a number appears on a dashboard, it's calculated from actual records. If a button exists, it performs a real operation.

---

## 2. User Roles & Dedicated Frontend Applications

The platform provides three independent frontend applications, each running on its own port and Docker service:

| App | Port | Target Roles | Primary Responsibilities |
|---|---|---|---|
| **`frontend-management`** | `5173` | Platform Super Admin, Org Admin, Property Manager, Finance Officer | Complete estate portfolio, lease lifecycle, rent billing, payment recording & allocation, arrears tracking, financial & operational reporting. |
| **`frontend-operations`** | `5174` | Super Administrator, Organization Administrator, Property Manager, Estate Officer, Contractor | Work orders, maintenance queue, property inspections, condition checklists, move-in/move-out handovers, contractor assignments, announcements. |
| **`frontend-resident`** | `5175` | Tenant, Resident, Authorized Occupant | Mobile-first resident experience: "My Home", rent obligations, online payment (MoMo / Card), payment history, receipts, one-tap issue reporting with photos, announcement feed. |

**Current implementation:** `frontend-management` runs on port 5173, and the standalone Operations Portal runs on port 5174. The independent, mobile-first `frontend-resident` app runs on port 5175 with its own routes, sign-in/account activation screens, and responsive navigation. Resident routes require an active TENANT membership and a linked tenant profile; `GET /api/v1/resident/me/` returns only that user's tenant profiles and non-deleted tenancies in the selected organization. The resident dashboard at `GET /api/v1/resident/dashboard/` shows the current property, next unpaid charge, currency-separated outstanding balances, recent payments/charges, and the unread announcement count. The `/announcements` page lists published announcements targeted to the resident's current tenancy and supports marking each as read; `GET /api/v1/resident/announcements/` and `POST /api/v1/resident/announcements/{id}/read/` are scoped to the active organization and resident account. My Tenancy displays each linked tenancy's property, rental terms, and dates; agreement previews are streamed through an authenticated, own-tenancy endpoint. My Payments uses `GET /api/v1/resident/payments/` for tenant-scoped charges, payment history, separate balances by currency, and independent pagination; receipt PDFs are downloaded through the existing authenticated endpoint that restricts access to the tenant's own receipts. My Documents lists the signed agreements and inspection reports attached to the resident's own tenancies through `GET /api/v1/resident/documents/`, with resident-scoped private downloads; receipts are listed and downloaded through the existing tenant-filtered receipt API. Identity documents, handover documents, and other private tenancy files are not exposed to residents. Profile Management at `/profile` lets residents update account names and phone through `PATCH /api/v1/auth/me/`; login email is read-only. Residents can change passwords through the existing authenticated endpoint, and the frontend replaces its stored token with the rotated token. In-app notification preferences are persisted per user at `GET/PATCH /api/v1/auth/notification-preferences/` for rent due, tenancy expiry, maintenance updates, and announcements. The notification feed API exposes organization-scoped, user-owned notifications, unread counts, and idempotent mark-as-read. In-app triggers now cover rent due, management maintenance updates, published announcements, and tenancy-expiry transitions. The resident header includes a responsive notification bell with an unread badge and a recent-notifications panel; `/notifications` provides a paginated, all/unread-filtered feed, per-item mark-as-read, and links to related resident pages. The owner portal is planned for Phase 4.

In Docker development, both frontends use the same-origin `/api/v1` path and their own Vite proxy to the backend service. The browser must not receive Docker-only hostnames such as `backend`; `API_PROXY_TARGET` is resolved inside each frontend container. Tenant invitation links use `RESIDENT_PORTAL_URL` and default to `http://localhost:5175` locally.

The three frontends share a navy-and-blue visual palette, with high-contrast active navigation, slate dashboard surfaces, and responsive navigation for mobile. Each portal offers a persistent light/dark mode toggle; because the portals run on separate origins, the saved theme preference is independent per portal.

On Docker startup, the development backend runs `python manage.py migrate --noinput` before starting Django. Its health check only passes once Django is accepting requests, so Celery and all frontends wait for migrations and backend startup to complete. Production follows the same dependency ordering; its backend runs migrations and static collection before Gunicorn starts.

---

## 3. Core Modules

### Module A — Organizations & Access Control
The foundation layer. Everything is scoped to an organization.
- Organization registration and management
- User accounts with email-based auth
- Organization membership (a user can belong to multiple orgs)
- Role assignment and permission enforcement
- Organization switching for multi-org users
- Platform-level super admin capabilities
- Public registration is offered in the Management Portal only. It collects an organization name and atomically creates the user, organization workspace, and active default `ORG_ADMIN` membership; the registrant can enter the new workspace immediately without email verification. Existing accounts without a workspace can create one from the portal setup screen.
- Staff accounts are invitation-only. Organization administrators can invite property managers, finance officers, estate officers, and contractors from Management → Team access. Each signed, three-day invitation opens the portal appropriate to the role; new invitees create a password and existing account holders accept without changing theirs. Resending rotates the invitation link, and pending invitations can be cancelled. `POST /api/v1/organizations/{id}/members/invite/` sends the invitation; `/api/v1/auth/organization-invitation/validate/` and `/accept/` validate and accept it. Tenant invitations remain a separate management action and activate access to the Resident Portal.
- Each portal signs in independently using a portal-scoped session token. Signing out revokes only the current portal session; changing a password revokes existing sessions and issues a fresh session only for the portal where the change was made, while password reset revokes all sessions. Password-reset emails target the selected portal using the configured `MANAGEMENT_PORTAL_URL`, `OPERATIONS_PORTAL_URL`, or `RESIDENT_PORTAL_URL`, not the request's `Origin` header.
- Management provides organization registration and account recovery; Operations provides staff invitation activation, sign-in, and password recovery but no public registration; Residents use tenant invitation activation, sign-in, and password recovery but no public registration. Session-verification failures preserve the stored session and provide a retry rather than silently signing the user out.

### Module B — Property & Estate Inventory
The property hierarchy — what does the organization own or manage?
- **Estates** — a named development or property community (e.g., "BSK City Phase 1")
- **Buildings** — structures within an estate (e.g., "Block A")
- **Properties** — individually managed assets (houses, apartments, offices, land)
- **Property Units** — separately occupiable spaces within a property (Apartment 1, 2, 3)
- Property types: House, Apartment, Office, Shop, Warehouse, Commercial Space, Land Plot
- Status tracking: operational status, occupancy status, listing status (three separate concepts)
- Property photos and documents

The management portal provides organization-scoped estate list/detail pages, property search and filtering, property create/edit/detail pages, and unit create/edit/delete management from each property detail page.

### Module C — Ownership & Management Relationships
Who owns each property? Who manages it? These are not the same thing.
- **Property Owners** — individuals or companies who own properties (may not be platform users)
- **Property Ownership** — links owners to properties, supports joint ownership with percentages
- **Management Assignments** — links a managing organization to properties, with fee terms
- An owner can own a property while a different organization manages it on their behalf
- Property owner profiles are organization-scoped CRUD records; sensitive identification references are visible only to organization administrators and property managers.
- Ownership links are organization-scoped CRUD records at `/api/v1/owners/ownerships/`, may target a property or one of its units, and track optional share percentages, effective dates, and the primary owner. Joint shares cannot exceed 100% during overlapping periods.
- Management assignments are organization-scoped CRUD records at `/api/v1/owners/management-assignments/`, scoped by the managing organization and able to reference a property registered under a different organization. Assignments track optional unit, effective dates, status, and a percentage or fixed-amount fee (in the managing organization's currency).
- The management portal includes searchable owner profiles with create/edit/detail views and ownership assignment controls, plus a management assignment list and create/edit forms. External managed properties can be selected by property ID when they are outside the active organization's property inventory.

### Module D — Tenant & Resident Management
The people living in or using the properties.
- Tenant profiles with contact info, emergency contacts, ID references
- Tenant can exist as a profile before they have a login account
- Management can invite a tenant by email; the tenant sets a password through a one-time activation link, which activates their pending tenant membership. Pending invitations can be resent, and existing accounts are not overwritten.
- Additional occupants linked to a tenancy (spouse, children, co-tenants)
- Tenant status tracking (active, inactive, former)
- Organization-scoped tenant CRUD is available at `/api/v1/tenants/`; profile photos use authenticated private storage. The management portal provides tenant list/search, create/edit, and detail views.
- The tenancy model foundation is present for occupant links; its CRUD API remains in P1-LEASE-01. Occupant profiles are organization-scoped at `/api/v1/occupants/` and support additional household members and authorized representatives without a separate rental agreement.
- Tenant list/search, create/edit, and detail views are available in the management portal. Occupant management UI remains pending until P1-LEASE-01 provides tenancy records to the frontend.
- Tenant detail pages can send or resend resident-account invitations and show whether the tenant has not been invited, has a pending invitation, or has activated their account.

### Module E — Tenancy & Lease Management
The relationship between tenant and property — the core business record.
- Tenancy creation with full terms (property/unit, tenant, dates, rent amount, frequency, deposit)
- **Tenancy lifecycle:** Draft → Pending Approval → Pending Activation → Active → Expired/Terminated
- Support for residential and commercial tenancy types
- Flexible payment frequencies: monthly, quarterly, half-yearly, yearly, custom
- Tenancy event history (created, approved, activated, renewed, terminated — all auditable)
- Tenancy documents (signed agreements, supporting docs)
- Overlap validation — cannot have two active tenancies on the same unit
- Renewal preserves history and creates a new term

### Module F — Rent, Payments & Financial Records
Transaction-based financial management — not just a single "amount paid" field.
- **Charges** — financial obligations (rent, security deposit, service charges, utilities, late fees)
- Charge records are organization-scoped at `/api/v1/charges/`; organization administrators and finance officers can create, view, update, and soft-delete charges. Supported types are rent, deposit, service charge, utility, late fee, and other. Amounts must be positive decimals, currency is inherited from the tenancy, and rent charges require a unique, valid billing period.
- Rent schedules are generated atomically when a tenancy is activated and can be safely regenerated without duplicate charges. Fixed-term tenancies are scheduled through their end date; open-ended tenancies are maintained 12 months ahead by a daily Celery task. Periods follow the tenancy start date and payment frequency; partial first/final periods use the full rent amount. Daily and weekly charges are due at period start; longer frequencies use the configured payment day, bounded by the period dates. `CUSTOM` frequency is rejected until an interval is defined.
- **Payments** — money received (cash, Mobile Money, bank transfer, online card)
- Manual payment records are available at `/api/v1/payments/` to organization administrators and finance officers. The API generates an immutable payment reference, records the tenancy's tenant and currency, and supports cash, Mobile Money, bank transfer, or other methods. External transaction references are optional but cannot be recorded twice for the same organization and method. Manual records are completed immediately and cannot be edited or deleted through the API.
- Completed payments can be reversed by authorized finance staff with `POST /api/v1/payments/{id}/reverse/` and a required reason. The transaction records the responsible user and reversal timestamp, changes the payment status atomically, and exposes the immutable audit record in payment reads. Reversals cannot be repeated or reinstated; allocations remain in history but no longer reduce balances or consume charge capacity.
- **Payment Allocations** — links payments to specific charges (supports partial payments, split allocations)
- Payment allocations are recorded at `/api/v1/payment-allocations/`. Only completed payments and charges from the same tenancy can be linked; transactional row locks prevent concurrent allocations from exceeding either balance. Allocations can be listed or created, but not edited or deleted; any unallocated payment amount remains unapplied credit.
- **Outstanding Balances** — computed from active charges and allocations against completed payments, with read-only organization-scoped summaries at `/api/v1/balances/charges/`, `/api/v1/balances/tenancies/`, and `/api/v1/balances/tenants/`. All three are limited to organization administrators and finance officers; tenant totals remain separated by currency. Balances are calculated on demand and are not persisted.
- **Receipts** — `POST /api/v1/receipts/` issues one immutable, organization-scoped receipt for a completed payment after its allocations are recorded. Receipt snapshots include the receipt number, organization, tenant, property, payment, allocated charges, unallocated credit, and outstanding balances. Receipts are idempotent per payment; organization administrators and finance officers can issue and view them, while tenants can view only their own. `GET /api/v1/receipts/{id}/download/` streams the snapshot as a private PDF.
- The management portal Payments & Charges page is available to organization administrators and finance officers. It shows charge balances, supports recording payments against active tenancies, lists payment history, records same-tenancy allocations from unapplied payment credit, and issues or downloads receipts for completed payments.
- Rent schedule generation based on tenancy terms
- Outstanding balance tracking per tenant/tenancy
- Arrears reporting
- Payment reversals and adjustments with audit trail
- No silent editing of historical payment records
- All money stored as Decimal, never float

### Module G — Maintenance & Repairs
Where the platform becomes useful to tenants, not just management.
- **Phase 2 tenant submission (P2-MAINT-01):** residents submit a category and description, optionally attach up to five private JPEG/PNG/WebP photos, and provide a preferred access time. Submission is limited to the resident's own current active tenancy.
- **Phase 2 tracking (P2-MAINT-02):** residents see their own paginated requests, current status, management responses, and a chronological timeline. Organization administrators, property managers, and estate officers can list requests and post tenant-visible status responses through the organization-scoped maintenance API. The basic status progression does not yet include work-order assignment.
- **Phase 2 resident feedback (P2-MAINT-03):** residents can confirm a completed request or reopen it with a required explanation. Both actions are scoped to the resident's own request and recorded in its timeline.
- **Remaining maintenance workflow:** priority, work orders, assignment, the full operational lifecycle, cost tracking, and property maintenance history are planned for later tasks.
- **Work Orders** — management creates work orders from requests, assigns staff/contractors
- **Lifecycle:** Submitted → Under Review → Assigned → In Progress → Completed → Confirmed by Tenant
- Categories: plumbing, electrical, structural, A/C, doors/windows, painting, security, landscaping, general
- Cost tracking: labour, materials, other costs
- Before-and-after photos
- Tenant can confirm resolution or reopen
- Full maintenance history per property

### Module H — Contractors & Service Providers
The people who do the repair work.
- Contractor profiles (name, company, contact, service category)
- Assignment to work orders
- Contractors only see jobs explicitly assigned to them
- Work completion reporting

**Implemented (P3-CONTR-01):** Organization-scoped contractor profiles are available through the authenticated `/api/v1/contractors/` CRUD API. Profiles include a name, optional company, service category, email, phone, and active/inactive status. Management administrators, property managers, and estate officers can search and filter profiles; deletion is soft-deletion.

**Implemented (P3-CONTR-02):** A contractor profile can be linked to an active contractor membership in the same organization. Work orders can be assigned by contractor profile ID through the existing assignment endpoint, while staff assignment by user ID remains supported. The assignee list exposes eligible contractor profiles, and linked contractor accounts can list, view, update, and access costs/photos only for their assigned work orders. Contractor assignment history is retained on the work order.

**Implemented (P3-CONTR-03):** The Operations Portal now has a searchable, filterable contractor directory with profile detail, create/edit, soft-delete, and linked-account management. Contractor accounts see a focused “My assigned jobs” workspace in place of management navigation; work orders and their status, costs, and photos are limited by the organization-scoped assignment APIs.

### Module I — Inspections & Property Handover
Accountability when tenants move in or move out.
- Inspection types: move-in, routine, move-out, maintenance
- Condition checklists (walls, doors, windows, plumbing, electrical, kitchen, bathrooms, cleanliness)
- Each checklist item: condition rating, comments, photos, required action
- Key handover records
- Meter readings
- Damage reports
- Tenant and management acknowledgement

### Module J — Estate Announcements & Notifications
Communication between management and residents.
- Announcements targeted to: all residents, specific estates, buildings, properties, or selected tenants
- Announcement types: general, water, security, maintenance, community, utility
- In-app notification system
- Notification triggers: rent due, tenancy expiring, maintenance updates, new announcements
- Extensible channels: in-app first, then email, SMS, WhatsApp later

**Implemented (P2-COMM-01):** The communications API supports organization-scoped announcement drafts, audience targeting, publishing, and future scheduling. A Celery Beat task publishes due announcements every minute. The resident feed is covered by P2-COMM-02 and notification infrastructure by P2-COMM-03.

**Implemented (P2-COMM-02):** Residents can view published announcements that target their current active tenancy (all residents, estate, building, property, or selected tenant), mark them as read, and see the unread count on the dashboard. Read state is private to the resident account.

**Implemented (P2-COMM-03):** The authenticated `/api/v1/notifications/` API provides an active-organization-scoped notification list, unread-only filtering, unread counts, and per-notification read state. Notifications are private to the recipient; the internal creation service honors each category's existing resident notification preference.

**Implemented (P2-COMM-04):** In-app notifications are triggered by due or overdue outstanding rent charges (hourly, once per charge), management maintenance updates, immediate or scheduled announcement publication (only matching current resident audiences), and tenancy transitions to EXPIRED. Each event uses an idempotency key and respects the recipient's notification category preference. Configurable advance reminders remain future work.

**Implemented (P2-COMM-05):** The resident header provides an unread-count bell and recent-notification panel. The `/notifications` feed supports all/unread filtering, pagination, direct links to related resident pages, and marking individual notifications as read.

**Implemented (P2-COMM-06):** Management users can create, edit, and review announcements from `/announcements`, choose an announcement type and organization-scoped audience (all residents, estate, building, property, or current selected residents), save drafts, publish immediately, or schedule publication.

### Module K — Property Listings & Enquiries
Basic sale/rent inventory management (not a full CRM).
- Property listings with type (sale, rent, both), asking price, description
- Published/draft status
- Enquiry capture: prospect details, message, assigned staff
- Enquiry lifecycle: New → Contacted → Qualified → Viewing → Negotiation → Closed
- Sale records kept separate from rental tenancy records

### Module L — Reports & Dashboards
Operational intelligence — every number backed by real data.
- **Management Dashboard:** portfolio overview, occupancy, rent collection, arrears, maintenance workload, expiring tenancies
- **Operations Dashboard:** maintenance tickets, inspections, handovers, contractor assignments
- **Resident Dashboard:** my residence, next payment, recent activity, announcements
- Drill-down from any statistic to the underlying records
- Filters: date range, estate, property, type, status
- Financial reports: rent collected, outstanding, arrears by tenant, income by property/estate/period
- The organization-scoped `GET /api/v1/reports/dashboard/` endpoint returns current estate, property, unit, and active-tenancy counts, including tenancies ending within the next 30 days. Month-to-date rent billed is based on rent charges due from the first of the current month through today; month-to-date payments received include completed payments in that date range. Current outstanding balances include non-deleted charges for non-deleted tenancies, less allocations against completed payments. Financial totals are separated by currency without conversion, and are hidden from property managers who do not have financial-record access.
- Maintenance request tracking is not implemented yet, so the dashboard response marks maintenance tracking unavailable and returns null for open/completed request counts rather than presenting misleading zeroes. Those metrics can be connected when the maintenance module is implemented.
- The management dashboard loads its organization-scoped statistics and active tenancy/payment/charge records from the APIs. It shows property and unit occupancy charts, month-to-date billed/collected/outstanding cards, a six-month rent-billed versus completed-payments chart with a currency selector, recent payments, and active tenancies ending within the API's 30-day expiry window. Financial charts and payment history are shown only when the dashboard API grants financial metrics; occupancy and tenancy information remain available to authorized management roles. The dashboard route is lazy-loaded so chart dependencies do not increase the initial application bundle for unrelated pages.

### Module M — Audit Logging
Accountability and traceability.
- Log: user actions, property changes, ownership changes, tenancy events, payment recording/reversal, permission changes
- Each record: organization, user, action, entity, timestamp, change details
- Accessible only to authorized administrators

---

## 4. Implementation Phases

### Phase 1 — Foundation & Core Management
**Goal:** A working system where you can register properties, add tenants, create tenancies, record payments, and see it all on a dashboard.

What gets built:
- Django project setup with Docker Compose (Django, PostgreSQL, Redis, Celery)
- Custom user model with email auth
- Organization model and membership
- Role-based permission system
- Estate → Building → Property → Unit hierarchy
- Property owner records and ownership relationships
- Management assignment records
- Tenant profiles
- Tenancy creation and lifecycle (draft through active)
- Charge/rent schedule generation
- Manual payment recording and allocation
- Receipt generation
- Management dashboard with real data
- React frontend with management portal shell, auth flow, and all Phase 1 pages
- Seed data with two organizations, realistic Ghanaian context

**End state:** A management user can log in, see their org's properties, create a tenancy for a tenant, record rent payments, and see accurate dashboard stats.

---

### Phase 2 — Resident Experience
**Goal:** Tenants can log in and interact with their own tenancy.

What gets built:
- Tenant invitation and portal activation flow
- Resident portal layout (simplified, mobile-first)
- Tenant dashboard (current property, next unpaid charge, outstanding balances, recent payment/charge activity, and an announcement placeholder pending P2-COMM)
- My Tenancy view with property and lease terms, dates, and private agreement previews
- Payment history and receipt downloads
- Maintenance request submission with category, description, optional private photos, and preferred access time (implemented as P2-MAINT-01)
- Maintenance request status, management responses, and timeline (implemented as P2-MAINT-02)
- Tenant resolution confirmation or reopening with a required reason when reopening (implemented as P2-MAINT-03)
- Estate announcements feed
- Document access (agreements, receipts)
- In-app notification system
- Profile management

**End state:** A tenant can log in, see their tenancy, view payment history, submit a maintenance request, and read estate announcements.

### Phase 3 implementation status
- The standalone operations portal is available on port 5174 as `frontend-operations`, with a responsive operations layout, dedicated sign-in, organization switching, role-based route protection, Docker development and production configuration, and active pages for maintenance, work orders, contractors, inspections, and handovers.
- The operations dashboard loads organization-scoped live maintenance metrics from `GET /api/v1/reports/operations-dashboard/`, including open, submitted, under-review, in-progress, completed, rejected, and 7-day-aged maintenance counts. Its workspace cards link directly to the maintenance queue, work-order pages, contractor directory, and inspection workspace.
- The operations maintenance queue at `/maintenance` loads paginated, organization-scoped resident requests with status, category, and text filters. The detail drawer shows property/unit, tenant, tenancy, access preference, issue details, private photos metadata, and chronological management timeline. Estate officers and authorized management roles can move requests through validated transitions including under review, approved, assigned, in progress, on hold, completed, rejected, reopened, and confirmed, with resident-visible responses and maintenance notifications preserved. Eligible requests link to a preselected work-order creation form.
- Work orders are available at `/work-orders` and through `/api/v1/maintenance/work-orders/`. Each work order is linked one-to-one to an organization-scoped maintenance request, has an immutable work-order reference, priority, status, scheduled date, optional staff assignment, and audit timestamps. The API supports organization-scoped listing/search/filtering, detail reads, creation, updates, and soft deletion of draft/cancelled orders. The operations dashboard now reports live overdue work orders based on scheduled dates.
- Work-order assignment and status actions are available in `/work-orders` and through organization-scoped assignment/status endpoints. Management and operations roles can assign active organization staff or contractors, while contractors can list and update only their own assigned work. Work orders support scheduled, in-progress, on-hold, completed, and cancelled transitions with timestamped lifecycle updates and resident-visible maintenance notes. Completion notes are retained on the work order.
- Work-order cost tracking records immutable labour, materials, and other cost entries with positive Decimal amounts, description, incurred date, submitter, and a currency snapshot from the managing organization. Authorized management staff can review costs and totals by category; contractors can view/add costs only on work orders assigned to them. Costs are available under `/api/v1/maintenance/work-orders/{id}/costs/` and in the operations work-order detail drawer.
- Work-order before-and-after evidence is stored through private storage with validated JPEG, PNG, or WebP uploads (up to 10 MB each), a maximum of 10 photos per phase, and authenticated organization/assignment-scoped downloads. Operations users can upload and preview photos from the work-order drawer. The organization-scoped `GET /api/v1/maintenance/properties/{property_id}/maintenance-history/` endpoint and operations history page show newest-first property request history, request/work-order timelines, photo metadata, completion notes, and work-order cost totals; contractors cannot access property-wide history.
- The work-order page is paginated and supports search and status/priority filters. Its detail drawer provides assignment, lifecycle status updates, cost entry and totals, private before/after photo uploads/previews, and property-history navigation. Contractors see only assigned work and do not see management-only work-order creation controls; request/assignee loading failures are surfaced in the UI.
- Contractor profiles have organization-scoped CRUD at `/api/v1/contractors/`, including service-category/status filters, search, contact details, and soft deletion.
- Work orders can be assigned to linked contractor profiles through `/api/v1/maintenance/work-orders/{id}/assign/` using `contractor_id`. The contractor's active organization account is retained as the work-order assignee, and contractor access to work orders and their costs/photos is limited to assignments. Existing staff assignment by `assigned_to` is unchanged.
- The Operations Portal provides contractor directory and detail pages with profile create/edit/delete and contractor-account linking. Contractor role navigation is restricted to “My assigned jobs”; direct access to management operations pages redirects to the assigned work-order workspace.
- The `apps.inspections` app is enabled with organization-scoped CRUD at `/api/v1/inspections/`. Inspections support move-in, routine, move-out, maintenance, and other types; scheduled, in-progress, completed, and cancelled statuses; date, inspector, summary, and notes; and optional property-unit and tenancy links validated against the selected property. The API supports filtering, search, ordering, and soft deletion and is limited to organization administrators, property managers, and estate officers.
- Inspection checklist items are managed under `/api/v1/inspections/{inspection_id}/checklist-items/`. Each item records an area, condition (`NOT_INSPECTED`, `EXCELLENT`, `GOOD`, `FAIR`, `POOR`, or `NOT_APPLICABLE`), comments, required action, and display position; item deletion is soft. Photos are uploaded under each item's `/photos/` endpoint, validated as real JPEG, PNG, or WebP images up to 10 MB, limited to 10 per item, and streamed only through authenticated organization-scoped download endpoints.
- Move-in and move-out inspections with a tenancy can have one handover record at `/api/v1/inspections/{inspection_id}/handover/`. It records keys, overall condition, damage observations, and typed meter readings. Operations staff record the tenant's signed acknowledgement by name and record their own management acknowledgement; each acknowledgement is timestamped and audited. Meter readings are managed through the handover's `/meter-readings/` endpoint.
- The Operations Portal provides inspection history, filtering, creation, and detail pages with editable checklist items and authenticated private photo uploads/previews. Its handover workspace creates and edits handover records, manages typed meter readings and acknowledgements, and lists move-in/move-out history. Property managers can access these workflows alongside estate officers; contractor accounts remain redirected to their assigned-job workspace.

---

### Phase 3 — Estate Operations
**Goal:** Operations staff can manage the day-to-day running of the estate.

What gets built:
- Operations portal layout
- Maintenance management (full lifecycle with assignments)
- Work order creation and tracking
- Contractor management and assignment
- Property inspections with checklists
- Move-in / move-out handover records
- Maintenance cost tracking
- Operations dashboard
- Operational reporting

**End state:** An estate officer can manage maintenance requests end-to-end, conduct inspections, and handle property handovers.

---

### Phase 4 — Advanced Features & Integrations
**Goal:** Financial depth, online payments, owner reporting, and external integrations.

What gets built:
- Online payment integration (Paystack abstraction)
- Webhook handling and payment verification
- Advanced financial reporting (arrears, income analysis, deposit tracking)
- Property sale listings and enquiry management
- Owner portal (property performance, income summaries)
- Scheduled notification delivery (email, SMS)
- Automated reminders (rent due, tenancy expiry)
- Audit log viewer
- Real-time updates (Django Channels) where valuable

**End state:** Full operational platform with online payments, owner visibility, automated reminders, and comprehensive reporting.

---

## 5. Key Business Rules

1. **Organization isolation** — Org A never sees Org B's data. Enforced at queryset level.
2. **Ownership ≠ Management ≠ Occupancy** — Three separate relationships, three separate models.
3. **No overlapping active tenancies** — Same unit cannot have two active tenancies in the same period.
4. **Transaction-based finances** — Every payment is a record, every allocation is a record. No silent edits.
5. **Audit everything financial** — Reversals, not deletions. Reasons and timestamps required.
6. **Permissions at backend** — Frontend hides UI, backend enforces access. Both, always.
7. **Decimal money** — No floating-point arithmetic for financial calculations.
8. **Idempotent scheduled tasks** — Rent charge generation checks before creating. No duplicates.
9. **Tenant data privacy** — ID documents and personal records have strict access controls.
10. **Receipts only for confirmed payments** — No completed-payment receipt for unverified online payments.

---

## 6. Seed Data Context

All seed data uses fictional Ghanaian context:
- Ghanaian names (Kwame, Ama, Kofi, etc.)
- Ghanaian locations (Accra, Kumasi, East Legon, etc.)
- Currency: Ghana Cedi (GHS / GH₵)
- Payment methods: Mobile Money (MTN MoMo, Vodafone Cash), bank transfer, cash
- Two separate organizations to verify data isolation
- Test accounts for every role with documented credentials
- Mix of active tenancies, expired tenancies, partial payments, outstanding balances, and maintenance requests
