# ARCHITECTURE — Property Management & Operations Platform

## 1. System Overview

A multi-tenant Property Management & Operations Platform built with a monolithic Django backend serving three distinct, standalone React frontend applications. The system manages properties, tenants, tenancies, rent collection, maintenance, inspections, and estate operations across multiple independent organizations.

The platform provides three independent frontend applications, each running on its own container and port:
- **`frontend-management` (Port 5173)** — for administrators, property managers, and finance officers (`manage.bskcity.com`)
- **`frontend-operations` (Port 5174)** — for estate officers, maintenance technicians, and contractors (`ops.bskcity.com`)
- **`frontend-resident` (Port 5175)** — for tenants and authorized occupants with mobile-first UX (`resident.bskcity.com`)

---

## 2. Technology Stack

### Backend
| Technology | Purpose |
|---|---|
| Python 3.12+ | Runtime |
| Django 5.x | Web framework |
| Django REST Framework | API layer |
| PostgreSQL 16 | Primary database |
| Redis | Cache, message broker, Celery backend |
| Celery | Background tasks (reminders, PDF generation, scheduled jobs) |
| Celery Beat | Periodic task scheduling |
| Django Channels + Daphne | WebSocket / real-time (Phase 4) |

### Frontend
| Technology | Purpose |
|---|---|
| React 18+ | UI framework |
| Vite | Build tool and dev server |
| Tailwind CSS | Styling |
| React Router v6 | Client-side routing |
| Axios | HTTP client |
| Lucide React | Icon library |
| Recharts | Charts and data visualization |
| React Hook Form | Form management and validation |

### Infrastructure
| Technology | Purpose |
|---|---|
| Docker | Containerization |
| Docker Compose | Local multi-service orchestration |
| Nginx | Static file serving, reverse proxy |
| Coolify | Production deployment target |

### Future
| Technology | Purpose |
|---|---|
| Flutter | Native mobile resident app |
| Paystack | Online payment integration (Ghana) |
| WhatsApp / SMS APIs | Notification channels |

---

## 3. Project Structure

```
BSK-City/
├── backend/
│   ├── config/                    # Django project settings
│   │   ├── settings/
│   │   │   ├── base.py
│   │   │   ├── development.py
│   │   │   └── production.py
│   │   ├── urls.py
│   │   ├── celery.py
│   │   ├── asgi.py
│   │   └── wsgi.py
│   │
│   ├── apps/
│   │   ├── accounts/              # Custom user model, auth, profiles
│   │   ├── organizations/         # Organizations, membership, roles
│   │   ├── properties/            # Estates, buildings, properties, units
│   │   ├── ownership/             # Property owners, ownership, management assignments
│   │   ├── tenants/               # Tenant profiles, occupants
│   │   ├── tenancies/             # Tenancy/lease lifecycle, documents, events
│   │   ├── finances/              # Charges, payments, allocations, receipts
│   │   ├── maintenance/           # Requests, work orders, contractors
│   │   ├── inspections/           # Inspections, checklists, handovers
│   │   ├── communications/        # Announcements, notifications
│   │   ├── listings/              # Property sale/rent listings, enquiries
│   │   ├── reports/               # Reporting queries and endpoints
│   │   └── audit/                 # Audit logging
│   │
│   ├── common/                    # Shared utilities, mixins, base models
│   ├── manage.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend-management/       # Management Portal (Port 5173 · manage.bskcity.com)
│   ├── src/
│   │   ├── api/                   # Axios client with Token + X-Org-ID
│   │   ├── components/            # Common UI & Management layouts
│   │   ├── contexts/              # Auth & Organization contexts
│   │   ├── pages/                 # Estates, Properties, Tenants, Leases, Finances, Reports
│   │   ├── routes/                # Protected routes (Admin, Manager, Finance)
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── Dockerfile
│   ├── Dockerfile.dev
│   └── package.json
│
├── frontend-operations/       # Operations Portal (Port 5174 · ops.bskcity.com)
│   ├── src/
│   │   ├── api/                   # Axios client
│   │   ├── components/            # Field & Operations layouts
│   │   ├── contexts/              # Auth context
│   │   ├── pages/                 # Maintenance tickets, Inspections, Handovers, Contractors
│   │   ├── routes/                # Protected routes (Estate Officer, Contractor)
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── Dockerfile
│   ├── Dockerfile.dev
│   └── package.json
│
├── frontend-resident/         # Resident Portal (Port 5175 · resident.bskcity.com)
│   ├── src/
│   │   ├── api/                   # Axios client
│   │   ├── components/            # Mobile-first components & resident layouts
│   │   ├── contexts/              # Auth context
│   │   ├── pages/                 # My Home, Pay Rent, Report Issue, Announcements, Profile
│   │   ├── routes/                # Protected routes (Tenant)
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── Dockerfile
│   ├── Dockerfile.dev
│   └── package.json
│
├── docker-compose.yml
├── docker-compose.prod.yml
├── .env.example
├── nginx/
│   └── default.conf
├── ARCHITECTURE.md
├── IMPLEMENTATION.md
└── Master-Tracker.md
```

---

## 4. Multi-Tenancy Model

The platform uses **organization-scoped data isolation** (not schema-per-tenant).

- Every major model carries an `organization` foreign key.
- All querysets are filtered by the user's active organization.
- A user can belong to multiple organizations via `OrganizationMembership`.
- Organization switching happens at the API level (header or session), never by mixing data.

```
Organization A (BSK City)          Organization B (PropCo Ltd)
├── Estates                        ├── Estates
├── Properties                     ├── Properties
├── Tenants                        ├── Tenants
├── Tenancies                      ├── Tenancies
├── Payments                       ├── Payments
└── ...completely isolated...      └── ...completely isolated...
```

> **Rule:** A user from Org A must never see, query, or modify Org B's data — enforced at the queryset and permission level, not just the frontend.

---

## 5. Database Design — Entity Relationships

### Core Hierarchy
```
Organization
  └── Estate
       └── Building
            └── Property
                 └── PropertyUnit
```

- An **Estate** belongs to one organization and represents a managed development or property community. It has a unique reference code within that organization, descriptive and location fields, an estate type and operational status, and an optional cover image.
- Estate records are available through the organization-scoped `/api/v1/estates/` CRUD API. Organization administrators and property managers can create and modify estates; finance and estate officers can read them.
- A **Building** belongs to one estate and has an estate-unique building code, type, address, floor count, and operational status. Its organization boundary is inherited from the estate, and API validation prevents linking it to an estate outside the active organization.
- Building records are available through the organization-scoped `/api/v1/buildings/` CRUD API. Organization administrators and property managers can create and modify buildings; finance and estate officers can read them.
- A **Property** belongs to one organization and can optionally belong to an estate and/or building; standalone properties are supported. Estate and building links must belong to the active organization, and when both are supplied the building must belong to that estate.
- Property records are available through the organization-scoped `/api/v1/properties/` CRUD API. They include a unique organization-level property reference, property type and dimensions, plus separate operational, listing, and occupancy statuses. Organization administrators and property managers can write; finance and estate officers can read.
- A PropertyUnit represents a separately occupiable space within a property and includes its reference, name, type, floor, size, room counts, notes, and occupancy status. Unit references are unique within each property, and unit ownership and organization scope are inherited through that property.
- Property units are available through the organization-scoped `/api/v1/units/` CRUD API. Units can be created for standalone properties without a building; organization administrators and property managers can write, while finance and estate officers can read.

### Ownership vs Management vs Occupancy
These are three separate relationships — never conflated:

```
PropertyOwner ──owns──> Property/Unit     (via PropertyOwnership)
Organization  ──manages──> Property/Unit  (via PropertyManagementAssignment)
Tenant        ──occupies──> Property/Unit (via Tenancy)
```

- A **PropertyOwner** represents an individual or company and stores contact details plus an optional link to a platform organization representing a company owner. Owner profiles are scoped to the managing organization so that individual owners, who have no represented organization, remain isolated between tenants.
- Property owner profiles are available through the organization-scoped `/api/v1/owners/` CRUD API. Organization administrators and property managers can create, update, and soft-delete owners; finance and estate officers can read owner profiles. The sensitive identification reference is returned only to organization administrators and property managers and is not included in owner search.
- **PropertyOwnership** links an owner to a property or an optional unit, with optional percentage, start/end dates, and a primary-owner flag. Multiple owners may jointly own the same target; percentage shares are limited to 100 across overlapping ownership periods.
- Ownership records are managed through `/api/v1/owners/ownerships/`. The API restricts the property, unit, and owner to the active organization, rejects unit/property mismatches and duplicate active owner-target links, and allows writes only to organization administrators and property managers. Finance and estate officers may read the records.
- **PropertyManagementAssignment** separately links a managing organization to a property or optional unit. The managing organization is the active organization, while the property may belong to another organization. Assignments record start/end dates, status (`PENDING`, `ACTIVE`, `INACTIVE`, or `TERMINATED`), and a fee (`PERCENTAGE` up to 100 or `FIXED_AMOUNT` in the managing organization's currency).
- Management assignments are available through the organization-scoped `/api/v1/owners/management-assignments/` CRUD API. Property managers and organization administrators can write; finance and estate officers can read. The API validates active properties and units, unit/property consistency, fee bounds, and date ordering.
- The management portal provides owner list, profile create/edit/detail, and ownership assignment views at `/owners`; owners' joint shares, target unit, effective dates, and primary-owner status are shown on the profile. A separate management assignments page supports creating, editing, reviewing, and removing assignments, including external property IDs.

### Tenant and Occupant Profiles
- A **Tenant** is an organization-scoped profile that can be created before a user account or tenancy exists. It stores a unique organization-level tenant reference, identity/contact and emergency-contact details, optional user link, status, and a private profile photo.
- Tenant profiles are available through the organization-scoped `/api/v1/tenants/` CRUD API. Organization administrators and property managers can write; finance and estate officers can read. Tenant profile photos are served only through an authenticated, organization-scoped endpoint.
- A **Tenancy** links one tenant to a property or optional unit and holds the lease terms, status, and private agreement document. Its data model is in place as the foundation for occupants; the tenancy CRUD API and lifecycle workflows remain in P1-LEASE-01 and subsequent lease tasks.
- An **Occupant** is an additional authorized household member linked to a tenancy, rather than a separate rental agreement. The organization-scoped `/api/v1/occupants/` CRUD API supports co-tenants, household members, and representatives, including optional contact details, authorization, and a primary-contact flag. Multiple occupants can belong to one tenancy; at most one active occupant may be the primary contact.
- The management portal includes searchable tenant list, create/edit, and detail pages. Occupant UI remains pending until P1-LEASE-01 exposes tenancies to the portal.

### Financial Model
```
Tenancy ──generates──> Charge (RENT, DEPOSIT, SERVICE_CHARGE, etc.)
Tenant  ──makes──>     Payment
Payment ──allocated──> Charge (via PaymentAllocation)
Payment ──produces──>  Receipt
```

- One payment can be split across multiple charges.
- One charge can receive multiple partial payments.
- Allocations are tracked individually for audit.

### Maintenance Flow
```
Tenant ──submits──> MaintenanceRequest
MaintenanceRequest ──creates──> WorkOrder(s)
WorkOrder ──assigned to──> Contractor / Staff
```

Contractor profiles are organization-scoped records with contact details, a service category, and active/inactive status. A profile may link to one active contractor membership in the same organization. Profiles are managed through `/api/v1/contractors/`, and work orders reference both the contractor profile and its account for assignment scoping. Contractor accounts can access only their assigned work orders and related costs/photos; staff assignment remains user-based.

---

## 6. Authentication & Authorization

### Authentication
- Custom Django user model with **email-based login**.
- Token-based authentication (DRF TokenAuth initially, JWT migration path available).
- Password reset and account activation flows.

### Authorization Layers

| Layer | Mechanism |
|---|---|
| **Role-based** | User's role within an organization (Admin, Property Manager, Finance Officer, Estate Officer, Contractor, Owner, Tenant) |
| **Organization-scoped** | All queries filtered to active organization |
| **Object-level** | A property manager only sees assigned properties; a tenant only sees their own tenancy |

### Roles
| Role | Portal Access |
|---|---|
| Platform Super Admin | Platform-wide admin |
| Org Owner / Admin | Management Portal (full) |
| Property Manager | Management Portal (scoped to assigned properties) |
| Finance Officer | Management Portal (financial features) |
| Estate Officer | Operations Portal |
| Maintenance Tech / Contractor | Operations Portal (assigned jobs only) |
| Property Owner | Owner Portal (own properties only) |
| Tenant / Resident | Resident Portal (own tenancy only) |

---

## 7. API Design

### Conventions
- Base path: `/api/v1/`
- Django REST Framework viewsets or function-based views (consistency over dogma)
- Standard response envelope:
```json
{
  "message": "Success",
  "data": {},
  "errors": null
}
```
- Pagination on all list endpoints
- Filtering, search, and ordering support
- Proper HTTP status codes

### Endpoint Domains
```
/api/v1/auth/           — login, register, password reset, me
/api/v1/organizations/   — org CRUD, membership, switching
/api/v1/estates/         — estate management
/api/v1/buildings/       — building management
/api/v1/properties/      — property CRUD, photos, documents
/api/v1/units/           — property unit management
/api/v1/owners/          — property owner profiles
/api/v1/owners/ownerships/ — owner-to-property/unit ownership records
/api/v1/owners/management-assignments/ — organization-to-property/unit management assignments
/api/v1/tenants/         — tenant profiles
/api/v1/tenancies/       — tenancy lifecycle, documents, occupants
/api/v1/charges/         — financial charges/obligations
/api/v1/payments/        — payment recording, allocation
/api/v1/receipts/        — receipt generation, download
/api/v1/maintenance/     — maintenance requests, work orders
/api/v1/contractors/     — contractor profiles
/api/v1/inspections/     — inspections, checklists, handovers
/api/v1/announcements/   — estate communications
/api/v1/notifications/   — user notifications
/api/v1/reports/         — dashboard data, financial reports
/api/v1/audit/           — audit log access (admin only)
```

### Business Logic Separation
Complex operations live in **service functions**, not in views or serializers:
- `services/tenancy_service.py` — activation, renewal, termination
- `services/payment_service.py` — recording, allocation, reversal
- `services/charge_service.py` — rent schedule generation
- `services/receipt_service.py` — PDF generation
- `services/notification_service.py` — notification dispatch

---

## 8. Frontend Architecture (Three Dedicated Applications)

Instead of a single monolithic frontend with complex role-switching, the platform is divided into three purpose-built applications:

### 1. `frontend-management` (Port 5173 · `manage.bskcity.com`)
- **Audience:** Platform Super Admins, Organization Owners, Property Managers, Finance Officers.
- **Form Factor:** Desktop-first B2B dashboard.
- **Modules:** Estates, Buildings, Properties, Property Units, Owners, Tenant Directory, Tenancy Contracts, Rent Schedules, Payment Recording, Financial Arrears, Portfolio Reports.
- **Layout:** Deep evergreen sidebar navigation, multi-filter data tables, modal drawers.

### 2. `frontend-operations` (Port 5174 · `ops.bskcity.com`)
- **Audience:** Estate Officers, Maintenance Technicians, Handover Officers, External Contractors.
- **Form Factor:** Tablet & desktop operational interface.
- **Modules:** Maintenance Ticket Queue, Work Order Assignment & Execution, Contractor Directory & Profiles, Material & Labour Costs, Property Inspections & Checklists, Unit Move-In/Move-Out Handovers, Estate Announcements.
- **Layout:** Action-oriented task boards, status filters, photo uploaders.

### 3. `frontend-resident` (Port 5175 · `resident.bskcity.com`)
- **Audience:** Tenants and authorized household occupants.
- **Form Factor:** Mobile-first consumer web app (companion to future Flutter app).
- **Modules:** "My Home" overview, Rent due notices, Online Payment (MoMo / Card), Payment History & PDF Receipts, One-tap "Report an Issue" with photo upload, Estate Announcement feed, Personal Profile.
- **Layout:** Bottom navigation bar on mobile, clean card-based layout, instant feedback.

---

## 9. Background Tasks (Celery)

| Task | Trigger |
|---|---|
| Generate rent charges | Scheduled (Celery Beat) — based on tenancy payment frequency |
| Rent due reminders | Scheduled — configurable days before due date |
| Tenancy expiry reminders | Scheduled — configurable days before end date |
| Receipt PDF generation | On payment completion |
| Notification delivery | On event (maintenance update, announcement, etc.) |
| Inspection reminders | Scheduled |

> **Idempotency rule:** Scheduled charge generation must check for existing charges before creating new ones. No duplicate rent charges.

---

## 10. File & Document Storage

- Development: private Django file storage (separate mounted Docker volume outside the public media directory)
- Production: S3-compatible object storage (design the storage layer to swap)
- **Private file access** — property file uploads have no public URLs; downloads stream through authenticated, organization-scoped API endpoints
- Property files are available at `/api/v1/property-files/`, with filtering by property and file type. Photos accept validated JPEG, PNG, or WebP; documents accept validated PDF files. Uploads are limited to 10 MB.
- Files organized by: `/{org_id}/{entity_type}/{entity_id}/{generated_filename}`
- File types: property photos, tenancy agreements, ID documents, inspection photos, maintenance photos, receipts

---

## 11. Deployment Architecture

### Local Development (Docker Compose)
```
┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐
│  frontend-management    │  │  frontend-operations    │  │  frontend-resident      │
│  (React · Vite)         │  │  (React · Vite)         │  │  (React · Vite)         │
│  Port :5173             │  │  Port :5174             │  │  Port :5175             │
└────────────┬────────────┘  └────────────┬────────────┘  └────────────┬────────────┘
             │                            │                            │
             └────────────────────────────┼────────────────────────────┘
                                          ▼
                             ┌─────────────────────────┐
                             │  Django REST API        │
                             │  Port :8000             │
                             └────────────┬────────────┘
                                          │
                   ┌──────────────────────┴──────────────────────┐
                   ▼                                             ▼
          ┌────────────────┐                            ┌────────────────┐
          │  PostgreSQL 16 │                            │  Redis 7       │
          │  Port :5432    │                            │  Port :6379    │
          └────────────────┘                            └───────┬────────┘
                                                                │
                                                 ┌──────────────┴──────────────┐
                                                 ▼                             ▼
                                        ┌────────────────┐            ┌────────────────┐
                                        │  Celery Worker │            │  Celery Beat   │
                                        └────────────────┘            └────────────────┘
```

### Production (Coolify)
- Nginx reverse proxy in front
- Django served via Gunicorn
- React built as static files served by Nginx
- PostgreSQL, Redis as managed or containerized services
- Celery worker + beat as separate containers
- Environment variables for all secrets and config

---

## 12. Key Technical Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Multi-tenancy | Shared DB, org-scoped rows | Simpler ops, sufficient isolation for this product |
| Auth tokens | DRF Token initially | Simple, works well; JWT can be added later |
| Payment model | Charge → Payment → Allocation | Enables partial payments, split allocations, proper audit |
| File storage | Local media → S3-ready abstraction | Start simple, scale later |
| Real-time | Deferred to Phase 4 | Core workflows don't need WebSockets yet |
| Mobile app | Deferred (Flutter) | APIs designed to be consumed by any client |
| Payment providers | Abstracted interface | Paystack first, but never hardcoded |
| Money fields | Decimal (no floats) | Financial accuracy |
| Audit trail | Immutable append-only log | No silent edits to payments or tenancy terms |
