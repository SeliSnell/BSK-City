# BSK City

BSK City is a multi-tenant property management and estate operations platform. It includes a Django REST API and three React portals for management teams, operations staff and contractors, and residents.

## Features

- Organization-scoped property, ownership, tenancy, tenant, and payment management
- Operations workflows for inspections, handovers, contractors, and maintenance
- Resident access to tenancy information, payments, documents, and notifications
- Role-based authentication and organization invitations
- PostgreSQL, Redis, and Celery services
- Docker Compose development environment

See [ARCHITECTURE.md](ARCHITECTURE.md), [IMPLEMENTATION.md](IMPLEMENTATION.md), and [Master-Tracker.md](Master-Tracker.md) for design and project progress.

## Run locally with Docker

Requirements: Docker Desktop with Docker Compose enabled.

1. Copy the example environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Start the development services from the repository root:

   ```powershell
   docker compose up --build
   ```

   The backend applies database migrations before starting. Docker Compose waits for the backend health check before starting the frontends and Celery workers.

3. Open a portal:

   - Management: <http://localhost:5173>
   - Operations: <http://localhost:5174>
   - Resident: <http://localhost:5175>
   - Django admin: <http://localhost:8000/admin/>

To create development demo data, run:

```powershell
docker compose exec -T backend python manage.py seed_demo_data
```

For development-only test users, see [TEST-ACCOUNTS.md](TEST-ACCOUNTS.md). Never use the example environment values or test accounts in a production deployment.

## Production

Production deployment configuration is provided in `docker-compose.prod.yml`. Set strong, unique secrets and deployment-specific environment values before using it. Do not expose development settings or commit a real `.env` file.

## Repository documents

- [ARCHITECTURE.md](ARCHITECTURE.md) — system architecture and data model
- [IMPLEMENTATION.md](IMPLEMENTATION.md) — implementation notes and setup context
- [Master-Tracker.md](Master-Tracker.md) — project task tracker
- [the-chat.md](the-chat.md) and [the-prompt.md](the-prompt.md) — source conversation and generated implementation prompt
