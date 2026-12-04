# PROJECT: PROPERTY MANAGEMENT & OPERATIONS PLATFORM

## 1. PROJECT OVERVIEW

Build a modern, scalable, multi-tenant Property Management & Operations Platform.

The platform should support:

1. Property developers managing their own residential and commercial estates.
2. Property management companies managing properties on behalf of multiple property owners.
3. Independent property owners managing their own property portfolios.
4. Estate management teams managing buildings, apartments, tenants, contractors and day-to-day operations.

The platform must support both rental and sale inventory.

It should be a real operational application with working business logic, database relationships, authentication, role-based permissions, workflows, financial records and user-facing portals.

This is NOT a static dashboard design project.

Do not build pages containing decorative statistics, fake buttons or non-functional forms. Every major feature must be connected to real backend functionality.

The platform should be developed in phases, starting with the core property, ownership, tenancy, tenant and payment management functionality.

The initial implementation must be usable with realistic test data and should be architected so that additional modules can be introduced without rewriting the foundation.

---

# 2. TECHNOLOGY STACK

Use the following technology stack.

## Backend

- Python.
- Django.
- Django REST Framework.
- PostgreSQL.
- Redis.
- Celery.
- Django Channels where real-time functionality is needed.
- Daphne or another appropriate ASGI server.

## Frontend

- React.
- Vite.
- Tailwind CSS.
- React Router.
- Axios.
- Lucide React.
- A suitable charting library such as Recharts.
- React Hook Form or another appropriate form-management solution.

## Infrastructure

- Docker.
- Docker Compose.
- Coolify-compatible deployment.
- Nginx for frontend static serving and reverse proxying where appropriate.

## Future mobile application

Flutter will be introduced later.

Design the backend APIs so that a Flutter application can consume the same APIs without requiring a separate backend.

Do not build the Flutter application in this initial phase.

---

# 3. APPLICATION ARCHITECTURE

Use one Django backend and one React frontend application initially.

The React application should have three distinct role-based experiences:

1. Management Portal.
2. Operations Portal.
3. Resident / Tenant Portal.

These portals can share components, authentication and API infrastructure but should have different navigation, layouts, dashboards and permissions.

Suggested routes:

/login
/management/dashboard
/management/organizations
/management/estates
/management/properties
/management/owners
/management/tenants
/management/tenancies
/management/payments
/management/reports

/operations/dashboard
/operations/maintenance
/operations/inspections
/operations/handover
/operations/contractors
/operations/announcements

/resident/dashboard
/resident/tenancy
/resident/payments
/resident/receipts
/resident/maintenance
/resident/documents
/resident/announcements
/resident/profile

All protected routes must enforce authentication and role-based access.

Do not rely on frontend route protection alone. All permissions must also be validated by the Django backend.

---

# 4. MULTI-TENANCY AND ORGANIZATION STRUCTURE

This is one of the most important architectural requirements.

The platform must support multiple independent organizations.

Examples:

- Organization A: BSK City.
- Organization B: An independent property management company.
- Organization C: An independent property developer.
- Organization D: A landlord managing a personal property portfolio.

Each organization must have its own data boundaries.

An organization must not be able to access another organization's private records.

## Organization model

Fields:

- name
- slug
- organization_type
- logo
- email
- phone
- address
- country
- currency
- timezone
- subscription_status (future-ready)
- is_active
- created_at
- updated_at

Organization types:

- PROPERTY_DEVELOPER
- PROPERTY_MANAGEMENT_COMPANY
- PROPERTY_OWNER
- OTHER

## Organization membership

A user may belong to one or more organizations.

Create an OrganizationMembership model.

Fields:

- organization
- user
- role
- status
- joined_at

Support different roles within an organization.

A user belonging to two organizations must be able to switch between their authorized organizations without mixing their data.

## Important distinction

Do not assume every property owner is an organization user.

A property owner may be an external person or legal entity whose properties are managed by an organization.

Create separate property owner records and organization membership records.

---

# 5. USER ROLES AND PERMISSIONS

Implement role-based access control.

Initial roles:

### Platform Super Administrator

- Manage the platform.
- Create and manage organizations.
- Manage platform-wide settings.
- Suspend or activate organizations.
- Access platform-level audit information.

### Organization Owner / Administrator

- Manage their organization.
- Invite users.
- Assign roles.
- Manage estates and properties.
- Manage owners and tenants.
- Manage finances and operational settings.
- Access organization-wide reports.

### Property Manager

- Manage assigned estates and properties.
- Manage tenancy records.
- Review tenant applications.
- Record payments.
- Manage maintenance.
- Access assigned reports.

### Finance Officer

- View financial records.
- Record payments.
- Allocate payments.
- Issue receipts.
- Review outstanding balances.
- Generate financial reports.

Should not have unrestricted access to sensitive tenant documents.

### Estate Officer

- Manage assigned operational activities.
- Conduct inspections.
- Handle maintenance requests.
- Manage property handovers.
- Publish authorized announcements.

### Maintenance Technician / Contractor

- View assigned work orders.
- Update maintenance status.
- Upload photographs.
- Record materials and labour.
- Submit work completion reports.

### Property Owner

- View properties they own.
- View authorized financial summaries.
- View tenancy information for their properties.
- Review property performance.
- View approved documents and reports.

### Tenant / Resident

- Access only their own tenant profile.
- View their active tenancy.
- View rent obligations and payments.
- Download receipts and authorized documents.
- Submit maintenance requests.
- Track maintenance.
- View estate announcements.
- Update permitted profile details.

Implement permission checks at both organization and object level.

A user must never access a property, tenant, payment, document or maintenance request outside their authorized scope.

---

# 6. CORE DOMAIN AND DATABASE DESIGN

Build a well-normalized relational database.

The following entities form the foundation.

## Organization and membership

- Organization
- OrganizationMembership
- User
- Role / Permission configuration

Use Django's custom user model from the beginning.

Use email-based authentication, with secure password hashing and appropriate account verification and recovery workflows.

## Estate and property structure

Create:

### Estate

An estate is a managed development or property community.

Fields:

- organization
- name
- reference_code
- description
- location
- region
- city
- country
- estate_type
- status
- cover_image
- created_at

### Building

A building belongs to an estate.

Fields:

- estate
- name
- building_code
- description
- building_type
- address
- number_of_floors
- status

### Property

Represents a property or separately managed asset.

Fields:

- organization
- estate (optional)
- building (optional)
- property_reference
- property_name
- property_type
- description
- address
- region
- city
- country
- bedrooms
- bathrooms
- floor_area
- plot_size
- status
- listing_status
- created_at
- updated_at

Property types should include:

- HOUSE
- APARTMENT
- OFFICE
- SHOP
- WAREHOUSE
- COMMERCIAL_SPACE
- LAND_PLOT
- OTHER

Property operational statuses:

- ACTIVE
- INACTIVE
- UNDER_MAINTENANCE
- ARCHIVED

Listing statuses:

- NOT_LISTED
- FOR_RENT
- FOR_SALE
- FOR_RENT_AND_SALE
- RESERVED
- SOLD
- LET

Do not confuse operational status, occupancy status and listing status. They represent different business concepts.

### PropertyUnit

A building or property may contain several independently occupied units.

Create a PropertyUnit model for apartments, rooms, office units and other spaces.

Fields:

- property
- unit_reference
- unit_name
- unit_type
- bedrooms
- bathrooms
- floor
- size
- occupancy_status
- notes

Support properties that are standalone units without requiring a separate building.

## Ownership and management relationships

Create a PropertyOwner model.

Fields:

- organization (optional, where owner is represented by an organization)
- owner_type (INDIVIDUAL / COMPANY)
- full_name_or_company_name
- email
- phone
- address
- identification_reference (restricted)
- notes
- created_at

Create a PropertyOwnership model:

- property
- property_unit (optional)
- owner
- ownership_percentage (optional)
- ownership_start_date
- ownership_end_date
- is_primary_owner

This must allow joint ownership.

Create a PropertyManagementAssignment model:

- property
- property_unit (optional)
- managing_organization
- management_start_date
- management_end_date
- management_fee_type
- management_fee_value
- status

A property owner can own a property while a different organization manages it.

Do not assume ownership and management are the same relationship.

---

# 7. TENANT AND RESIDENT MANAGEMENT

Create a Tenant model or a suitable tenant profile linked to the custom user model.

Fields:

- user (optional for invited tenants)
- organization
- tenant_reference
- first_name
- last_name
- email
- phone
- alternative_phone
- emergency_contact_name
- emergency_contact_phone
- address
- profile_photo
- status
- created_at
- updated_at

Create an Occupant model for additional authorized occupants.

Fields:

- tenancy
- full_name
- relationship
- contact_number (optional)
- is_primary_contact
- is_authorized_occupant
- notes

Support:

- Primary tenant.
- Co-tenants.
- Additional occupants.
- Authorized representatives.

A household should not require a separate rental agreement for every family member.

Allow a tenant profile to exist before the user creates a login account.

The management team should be able to invite a tenant to activate their resident portal.

---

# 8. TENANCY AND LEASE MANAGEMENT

Create a robust tenancy system.

### Tenancy model

Fields:

- organization
- property
- property_unit (optional)
- tenant
- agreement_reference
- tenancy_type
- start_date
- end_date
- rent_amount
- currency
- payment_frequency
- payment_due_day
- security_deposit
- status
- agreement_document
- notes
- created_by
- created_at
- updated_at

Support tenancy types:

- RESIDENTIAL
- COMMERCIAL
- OTHER

Support flexible payment frequencies:

- DAILY
- WEEKLY
- MONTHLY
- QUARTERLY
- HALF_YEARLY
- YEARLY
- CUSTOM

Tenancy statuses:

- DRAFT
- PENDING_APPROVAL
- PENDING_ACTIVATION
- ACTIVE
- EXPIRED
- TERMINATED
- CANCELLED

Implement proper tenancy lifecycle transitions.

Do not allow two active tenancies to occupy the same unit during overlapping periods unless an explicitly supported shared-occupancy arrangement exists.

Implement server-side validation for date overlaps.

### Tenancy events

Maintain a tenancy history containing:

- Created.
- Submitted for approval.
- Approved.
- Activated.
- Renewed.
- Rent terms changed.
- Notice issued.
- Terminated.
- Expired.

Changes to important tenancy terms must be auditable.

Do not silently overwrite historical tenancy agreements.

A renewal should preserve the previous tenancy history and create an appropriate new term or renewal record.

### Tenancy documents

Support uploads for:

- Signed tenancy agreements.
- Identity documents.
- Inspection reports.
- Handover documents.
- Other authorized documents.

Use private file storage. Never expose sensitive files through public static URLs.

---

# 9. RENT SCHEDULES AND FINANCIAL MANAGEMENT

Build a transaction-based financial system.

Do not simply store the total amount paid on the tenancy record.

Create the following models.

### Charge

Represents a financial obligation.

Fields:

- organization
- tenancy
- property
- charge_type
- description
- amount
- currency
- due_date
- billing_period_start
- billing_period_end
- status
- created_at

Charge types:

- RENT
- SECURITY_DEPOSIT
- SERVICE_CHARGE
- UTILITY
- MAINTENANCE
- LATE_FEE
- OTHER

### Payment

Represents money received.

Fields:

- organization
- tenant
- tenancy
- payment_reference
- amount
- currency
- payment_method
- payment_date
- transaction_reference
- payment_status
- recorded_by
- notes
- created_at

Payment methods:

- CASH
- MOBILE_MONEY
- BANK_TRANSFER
- ONLINE_CARD
- OTHER

Payment statuses:

- PENDING
- COMPLETED
- FAILED
- REVERSED

### PaymentAllocation

A payment can be allocated against one or more charges.

Fields:

- payment
- charge
- allocated_amount
- created_at

Support:

- Partial payments.
- Multiple payments against one charge.
- One payment allocated to multiple charges.
- Unallocated credit.
- Overpayments.
- Refunds and reversals.
- Outstanding balances.
- Historical payment records.

Use database transactions for payment recording and allocation.

Validate that allocations do not exceed the available payment amount or the remaining charge balance unless a specific credit-handling workflow permits it.

### Receipts

Generate receipts for successfully recorded payments.

Receipt details:

- Receipt number.
- Organization.
- Tenant.
- Property.
- Payment date.
- Amount.
- Payment method.
- Transaction reference.
- Allocated charges.
- Outstanding balance, where appropriate.

Receipts should be downloadable as PDF.

Never issue a completed-payment receipt for an unconfirmed online payment.

### Financial audit

Maintain immutable financial transaction history.

Do not allow ordinary users to delete completed payments.

Use reversals and adjustments with reasons, responsible user and timestamps.

### Financial reporting

Implement:

- Rent collected.
- Rent outstanding.
- Arrears by tenant.
- Income by property.
- Income by estate.
- Income by period.
- Deposit balances.
- Payment method summaries.
- Charge history.

Distinguish cash received from charges billed. These are not the same metric.

---

# 10. ONLINE PAYMENT INTEGRATION

The application must support manual payment recording and online payment integration.

Design a payment provider abstraction.

Potential Ghana-compatible provider integration:

- Paystack.
- Other providers can be introduced later.

Do not hardcode one provider into the financial business logic.

Create provider-specific integration services that can initiate transactions, verify payment status and process webhooks.

Important requirements:

1. A payment must not become COMPLETED merely because the frontend redirects to a success page.
2. Verify payment with the payment provider.
3. Validate webhook signatures.
4. Implement idempotent webhook handling.
5. Prevent duplicate payment records.
6. Store provider transaction references.
7. Do not store card details.
8. Handle failed, pending, reversed and successful transactions.
9. Maintain an audit trail.

Manual payments must remain fully functional even when online payments are disabled.

Keep provider credentials in environment variables.

If payment credentials are unavailable, build the provider abstraction and a clearly labelled test mode. Never simulate a real successful payment in production.

---

# 11. RESIDENT / TENANT PORTAL

Build a complete resident experience.

A tenant should log in and see a personalized dashboard.

Dashboard information:

- Current property.
- Current tenancy.
- Next payment due.
- Outstanding balance.
- Recent payments.
- Recent maintenance requests.
- New announcements.

Tenant functionality:

### My Tenancy

- View tenancy details.
- View rental terms.
- View start and end dates.
- View payment frequency.
- View agreement documents.
- View authorized occupants.

### My Payments

- View charges.
- View outstanding balances.
- View payment history.
- Download receipts.
- Initiate online payment where enabled.
- See pending payment status.

Tenants must not be able to alter official rent charges or payment records.

### Maintenance

- Submit maintenance request.
- Select maintenance category.
- Describe issue.
- Set preferred access times.
- Upload photographs.
- Track status.
- View management responses.
- Confirm resolution or request reopening.

### Documents

- View and download authorized documents.
- Access tenancy agreements.
- Access payment receipts.
- Access relevant inspection and handover documents.

### Announcements

- View estate announcements.
- View announcement dates.
- Mark announcements as read.

### Profile

- Update permitted contact details.
- Manage password.
- Manage notification preferences.

A tenant must only see information associated with their own active or historical tenancies.

---

# 12. MAINTENANCE MANAGEMENT

Build a complete maintenance ticket and work-order workflow.

### MaintenanceRequest

Fields:

- organization
- property
- property_unit
- tenancy
- tenant
- category
- title
- description
- priority
- status
- submitted_at
- assigned_to
- target_completion_date
- resolved_at
- created_at

Categories:

- PLUMBING
- ELECTRICAL
- STRUCTURAL
- AIR_CONDITIONING
- DOORS_WINDOWS
- PAINTING
- SECURITY
- LANDSCAPING
- GENERAL
- OTHER

Statuses:

- SUBMITTED
- UNDER_REVIEW
- APPROVED
- ASSIGNED
- IN_PROGRESS
- ON_HOLD
- COMPLETED
- REJECTED
- REOPENED

### WorkOrder

A maintenance request can result in one or more work orders.

Fields:

- maintenance_request
- contractor
- assigned_staff
- description
- scheduled_date
- started_at
- completed_at
- status
- labour_cost
- material_cost
- other_cost
- completion_notes

Support:

- Before and after photographs.
- Technician updates.
- Work logs.
- Material usage.
- Cost tracking.
- Tenant feedback.
- Reopening of unresolved issues.

Maintain an immutable activity history for maintenance requests.

---

# 13. CONTRACTOR AND SERVICE PROVIDER MANAGEMENT

Create a Contractor model.

Fields:

- organization
- contractor_name
- company_name
- email
- phone
- service_category
- address
- status
- notes

Support assigning contractors to maintenance work orders.

Contractors should only access jobs explicitly assigned to them.

---

# 14. INSPECTIONS AND PROPERTY HANDOVER

Implement property inspections.

Inspection types:

- MOVE_IN
- ROUTINE
- MOVE_OUT
- MAINTENANCE
- OTHER

Inspection fields:

- property
- property_unit
- tenancy (optional)
- inspection_type
- inspection_date
- inspector
- status
- summary
- notes

Create inspection checklist items.

Examples:

- Walls and paint.
- Doors and locks.
- Windows.
- Plumbing.
- Electrical fittings.
- Kitchen.
- Bathrooms.
- General cleanliness.

Each checklist item should support:

- Condition.
- Comments.
- Photographs.
- Required action.

Implement move-in and move-out handover records.

Include:

- Key handover.
- Meter readings where applicable.
- Property condition.
- Damage observations.
- Tenant acknowledgement.
- Management acknowledgement.

---

# 15. ESTATE ANNOUNCEMENTS AND NOTIFICATIONS

Create an announcement system.

Announcements can target:

- All organization residents.
- Specific estates.
- Specific buildings.
- Specific properties.
- Selected tenants.

Fields:

- organization
- title
- content
- announcement_type
- target_type
- published_at
- expires_at
- created_by
- status

Create in-app notifications.

Use Celery for scheduled tasks such as:

- Rent due reminders.
- Upcoming tenancy expiry.
- Maintenance assignment alerts.
- Maintenance completion notifications.
- New announcements.
- Inspection reminders.

Notification channels should be extensible:

- In-app.
- Email.
- SMS.
- WhatsApp (future integration).

Do not make external messaging credentials mandatory for the core application.

---

# 16. PROPERTY SALES INVENTORY

Although tenancy management is the initial operational priority, the system must support property sale inventory.

Create a separate PropertyListing model.

Fields:

- organization
- property
- listing_type (SALE / RENT / BOTH)
- asking_price
- currency
- availability_status
- listing_description
- published_status
- created_at

Create a PropertyEnquiry model.

Fields:

- organization
- property
- enquiry_type
- prospect_name
- email
- phone
- message
- assigned_to
- status
- created_at

Enquiry statuses:

- NEW
- CONTACTED
- QUALIFIED
- VIEWING_SCHEDULED
- NEGOTIATION
- CLOSED_WON
- CLOSED_LOST

This is a basic inventory and enquiry management capability, not a complete CRM or sales transaction system.

Keep property sale records separate from rental tenancy records.

Do not allow a sold property to be automatically treated as an active rental without an appropriate ownership and management update.

---

# 17. MANAGEMENT DASHBOARD

Build a functional organization dashboard.

Display data derived from actual backend records:

- Total estates.
- Total properties.
- Total units.
- Occupied units.
- Vacant units.
- Active tenancies.
- Expiring tenancies.
- Total rent billed.
- Total payments received.
- Outstanding balances.
- Open maintenance requests.
- Completed maintenance requests.

Include:

- Rent collection chart.
- Occupancy chart.
- Recent payments.
- Upcoming rent obligations.
- Upcoming tenancy expirations.
- Maintenance activity.
- Recent organization activity.

Filters:

- Date range.
- Estate.
- Property.
- Property type.
- Tenancy status.

Every statistic and chart must be connected to real backend queries.

Clicking a dashboard statistic should navigate to the corresponding filtered records.

---

# 18. OPERATIONS DASHBOARD

Create a dedicated operations experience.

Include:

- New maintenance requests.
- Urgent maintenance.
- Assigned work orders.
- Overdue jobs.
- Upcoming inspections.
- Move-in activities.
- Move-out activities.
- Contractor assignments.

Estate officers should be able to update operational records without receiving unnecessary financial or administrative permissions.

---

# 19. OWNER PORTAL

Create a property owner experience.

An owner should be able to:

- View properties they own.
- View property occupancy.
- View active tenancies.
- View authorized rent collection summaries.
- View maintenance activity.
- View approved financial reports.
- View documents shared with them.

A property owner must not automatically have access to all organization information.

Access must be restricted to properties and records connected to their ownership relationship.

Support multiple owners for one property.

---

# 20. AUDIT LOGGING

Create an audit log system.

Record important activities such as:

- User login and account changes.
- Property creation and modification.
- Ownership changes.
- Tenancy activation and termination.
- Rent changes.
- Payment recording.
- Payment reversals.
- Maintenance assignments.
- Work-order completion.
- Document uploads.
- Permission changes.

Each audit record should contain:

- Organization.
- User.
- Action.
- Entity type.
- Entity identifier.
- Timestamp.
- Relevant change information.
- IP address where appropriate.

Do not expose audit information to unauthorized users.

---

# 21. API DESIGN

Use Django REST Framework.

Prefer clear, modular API endpoints.

Use function-based API views where practical, following a consistent project convention.

Separate:

- Models.
- Serializers.
- Business services.
- Permissions.
- API views.
- URL routing.
- Background tasks.

Do not put complicated financial or tenancy business logic directly inside frontend code or giant view functions.

Create reusable business service functions for:

- Tenancy activation.
- Rent schedule generation.
- Payment recording.
- Payment allocation.
- Receipt generation.
- Payment reversal.
- Maintenance status transitions.
- Notification creation.

Use database transactions for operations involving multiple related financial records.

## Standard API response format

Follow this response structure consistently:

Successful response:

{
  "message": "Operation completed successfully",
  "data": {},
  "errors": null
}

Failed response:

{
  "message": "Unable to complete operation",
  "data": null,
  "errors": {}
}

Use appropriate HTTP status codes.

Use pagination, filtering, search and ordering for list endpoints.

Do not expose unnecessary model fields.

## API versioning

Use:

/api/v1/

Example endpoints:

/api/v1/auth/
/api/v1/organizations/
/api/v1/estates/
/api/v1/properties/
/api/v1/units/
/api/v1/owners/
/api/v1/tenants/
/api/v1/tenancies/
/api/v1/charges/
/api/v1/payments/
/api/v1/receipts/
/api/v1/maintenance/
/api/v1/work-orders/
/api/v1/inspections/
/api/v1/announcements/
/api/v1/notifications/
/api/v1/reports/

Organize endpoints by business domain.

---

# 22. AUTHENTICATION AND SECURITY

Implement:

- Custom Django user model.
- Email-based login.
- Secure password hashing.
- Token-based authentication initially.
- Password reset.
- Account activation.
- Organization membership permissions.
- Object-level access control.
- Secure file uploads.
- Input validation.
- CSRF protection where applicable.
- Rate limiting for sensitive endpoints.
- Audit logging.

Keep secrets in environment variables.

Never commit credentials to Git.

Do not store payment card information.

Use appropriate file access restrictions for tenant documents, financial documents and identification records.

---

# 23. FRONTEND DESIGN SYSTEM

Create a premium, modern B2B SaaS interface.

Visual direction:

- Clean.
- Professional.
- Structured.
- Minimal but not empty.
- Information-rich.
- Responsive.
- Easy to navigate.

Suggested design:

Primary: Deep evergreen / dark navy.

Secondary: Neutral white, soft grey and warm off-white.

Accent: Restrained emerald or teal.

Use:

- Clean typography.
- Consistent spacing.
- Clear page headings.
- Data tables.
- Filter panels.
- Status badges.
- Confirmation dialogs.
- Side navigation.
- Breadcrumbs.
- Useful empty states.
- Loading skeletons.
- Toast notifications.
- Accessible forms.

Do not use excessive gradients, glassmorphism or oversized decorative cards.

Use separate layouts for:

1. Management.
2. Operations.
3. Resident.

The tenant portal should be simpler and mobile-first.

All forms must include validation, clear errors and loading states.

All destructive actions should require confirmation.

---

# 24. FILE AND DOCUMENT MANAGEMENT

Create a secure document management system.

Support:

- Property photographs.
- Property documents.
- Tenancy agreements.
- Tenant documents.
- Inspection reports.
- Handover documents.
- Maintenance photographs.
- Receipts.

Organize files by their associated records.

Use appropriate file validation, size restrictions and access permissions.

For local development, use a mounted media volume.

Design the storage layer so it can later support S3-compatible object storage.

---

# 25. BACKGROUND TASKS

Use Celery and Redis for:

- Rent schedule generation.
- Rent due reminders.
- Tenancy expiration reminders.
- Notification delivery.
- Receipt PDF generation.
- Scheduled inspection reminders.
- Periodic reporting tasks.

Make tasks idempotent where repeated execution could create duplicate charges, notifications or records.

A scheduled task must not generate the same rent charge twice.

---

# 26. DOCKER AND DEPLOYMENT

Create a complete Docker Compose configuration.

Services should include:

- Django web application.
- PostgreSQL.
- Redis.
- Celery worker.
- Celery beat.
- React frontend.
- Daphne / ASGI service where appropriate.

The application must run locally using Docker Compose.

Provide:

- Dockerfile for backend.
- Dockerfile for frontend.
- docker-compose.yml.
- .env.example.
- PostgreSQL persistence volume.
- Media persistence volume.
- Health checks.
- Appropriate service dependencies.
- Database migration startup handling.
- Static file configuration.
- Production-ready deployment considerations.

Make the project compatible with Coolify deployment.

Do not assume the application will run from a developer's local filesystem in production.

---

# 27. DEVELOPMENT PHASES

Implement this project incrementally.

Do not attempt to generate every module at once.

## PHASE 1 — FOUNDATION AND CORE MANAGEMENT

Build:

1. Django project setup.
2. PostgreSQL integration.
3. Custom user model.
4. Authentication.
5. Organization model.
6. Organization membership.
7. Role-based permissions.
8. Estate management.
9. Building management.
10. Property management.
11. Property units.
12. Property owners.
13. Ownership relationships.
14. Property management assignments.
15. Tenant management.
16. Tenancy management.
17. Rent charges and schedules.
18. Manual payment recording.
19. Payment allocation.
20. Receipt generation.
21. Management dashboard.

At the end of Phase 1, the system should support a complete property-to-tenancy-to-payment workflow.

## PHASE 2 — RESIDENT EXPERIENCE

Build:

1. Tenant invitations.
2. Resident authentication.
3. Resident dashboard.
4. Tenancy information.
5. Payment history.
6. Receipts.
7. Document access.
8. Maintenance requests.
9. Announcements.
10. Notifications.

## PHASE 3 — ESTATE OPERATIONS

Build:

1. Maintenance management.
2. Work orders.
3. Contractor management.
4. Inspections.
5. Property handover.
6. Maintenance costs.
7. Operational reporting.

## PHASE 4 — ADVANCED FEATURES

Build:

1. Online payments.
2. Payment provider integrations.
3. Advanced financial reporting.
4. Property sale inventory.
5. Property enquiries.
6. Scheduled notifications.
7. Owner reporting portal.
8. Additional integrations.

---

# 28. SEED DATA AND DEMONSTRATION ENVIRONMENT

Create realistic fictional seed data for local development.

Include:

- Two independent organizations.
- At least two estates.
- Multiple properties.
- Multiple buildings.
- Several property units.
- Multiple property owners.
- Tenants.
- Active and expired tenancies.
- Rent charges.
- Partial and completed payments.
- Outstanding balances.
- Maintenance requests.
- Contractors.
- Announcements.

Use Ghanaian context where appropriate:

- Ghanaian names.
- Ghanaian locations.
- Ghana Cedi (GHS / GH₵).
- Mobile Money.
- Bank transfers.

All seed data must be explicitly fictional.

Do not seed real BSK tenant, owner, payment or property records.

Create development-only test accounts for each role and document the login credentials.

Test organization isolation by verifying that users from Organization A cannot access Organization B's data.

---

# 29. TESTING REQUIREMENTS

Write meaningful backend tests.

Prioritize:

- Authentication.
- Organization isolation.
- Role permissions.
- Property ownership.
- Property management assignments.
- Tenant access.
- Tenancy overlap validation.
- Tenancy activation.
- Rent schedule generation.
- Partial payments.
- Payment allocation.
- Duplicate payment prevention.
- Payment reversals.
- Receipt generation.
- Maintenance workflow.
- Document access restrictions.

Test financial calculations using decimal arithmetic.

Do not use floating-point values for money.

Use database transactions for multi-record financial operations.

Ensure that concurrent payment allocation or rent generation cannot create inconsistent records.

---

# 30. IMPLEMENTATION INSTRUCTIONS FOR THE AI CODING AGENT

Work in clearly defined implementation phases.

Before writing code:

1. Inspect the existing repository.
2. Identify existing working functionality.
3. Preserve working components.
4. Identify architectural issues.
5. Produce a proposed project structure.
6. Identify the database models and relationships.
7. Outline the API structure.
8. Explain how the frontend portals will work.

Then implement Phase 1.

Do not stop after generating a design or project plan.

Write the actual backend and frontend code.

Do not create a fake frontend that uses hardcoded dashboard numbers while the backend is empty.

Do not implement every feature as a placeholder.

For every completed feature:

- Create the database model.
- Create the migration.
- Create the API.
- Implement permission checks.
- Connect the frontend.
- Add validation.
- Add error handling.
- Test the workflow.

When a feature depends on another unfinished feature, clearly document the dependency instead of pretending it works.

Do not silently change the architecture or replace the selected technology stack.

Use clean, reusable, maintainable code.

Avoid enormous components, duplicate business logic and unnecessary dependencies.

At the end of each phase, provide:

1. What was implemented.
2. Files created or modified.
3. Database migrations.
4. API endpoints.
5. Working user workflows.
6. Test results.
7. Known limitations.
8. Instructions to run and test the application.
9. Recommended next phase.

**START WITH PHASE 1 ONLY.**

The immediate objective is to deliver a working multi-organization property, ownership, tenant, tenancy and rent-management foundation with manual payment recording.

Do not begin Phase 2 until Phase 1 has been implemented and tested successfully.