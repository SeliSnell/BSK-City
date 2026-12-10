# Coolify Deployment

This repository deploys as one Docker Compose application with PostgreSQL, Redis, Django, Celery, and three frontend services. The production Compose file intentionally has no `ports:` host bindings and no fixed `container_name` values. Coolify's proxy routes domains to the containers over the Compose network, so this stack does not reserve host ports used by other projects.

## 1. Create the Coolify resource

1. Add this Git repository as a **Docker Compose** resource.
2. Set the base directory to the repository root.
3. Set the Compose file to `docker-compose.prod.yml`.
4. Add the environment variables below in this resource's Environment Variables page. Mark passwords and `SECRET_KEY` as secret values. Save them on the production resource, not only in a preview environment.
5. Under **Advanced > Build**, set build arguments to **Managed manually in Dockerfile**. The management Dockerfile declares its two public portal URL build arguments, while database credentials and Django/email secrets are runtime settings and must not be passed as build arguments.
6. Save the resource before deploying so Coolify can parse the Compose services.

## 2. Configure domains

In the Domains setting for each frontend service, assign a hostname and select the container's internal port **80**:

| Compose service | Example domain | Internal port |
|---|---|---:|
| `frontend_management` | `manage.example.com` | 80 |
| `frontend_operations` | `ops.example.com` | 80 |
| `frontend_resident` | `resident.example.com` | 80 |

Use real domains under your control. Point their DNS records at the Coolify proxy and enable HTTPS for each domain in Coolify. Coolify's generated `sslip.io` test domains use HTTP only; for those temporary test domains set `SECURE_SSL_REDIRECT=False`. Set it to `True` (or omit it) for real HTTPS domains. No port should be published on the host. The backend is intentionally private to the Compose network; each frontend's Nginx proxies `/api/`, `/admin/`, and `/static/` to it.

Set the portal URL variables to those same HTTPS URLs. The management frontend embeds the operations and resident URLs at image build time, so changing either URL requires a redeploy/rebuild.

## 3. Required environment variables

```dotenv
SECRET_KEY=<unique-random-secret-at-least-50-characters>
POSTGRES_DB=bsk_city
POSTGRES_USER=bsk_city
POSTGRES_PASSWORD=<unique-strong-database-password>
ALLOWED_HOSTS=manage.example.com,ops.example.com,resident.example.com
CSRF_TRUSTED_ORIGINS=https://manage.example.com,https://ops.example.com,https://resident.example.com
CORS_ALLOWED_ORIGINS=https://manage.example.com,https://ops.example.com,https://resident.example.com
MANAGEMENT_PORTAL_URL=https://manage.example.com
OPERATIONS_PORTAL_URL=https://ops.example.com/dashboard
RESIDENT_PORTAL_URL=https://resident.example.com/login
```

Generate a distinct Django secret and database password for this deployment. Do not reuse `.env.example` values or commit deployment secrets. Production settings refuse to start with a missing/short Django secret or an empty `ALLOWED_HOSTS`.

Enter actual non-empty values in Coolify. Do not paste only the variable names, leave values blank, or add a trailing `\` to continue lines. If using Developer view, paste ordinary `.env` assignments one per line; `#` comments are fine. A blank value is treated as missing. Compose marks these settings as required and will stop before containers start if one is absent.

For example, replace every `example.com` hostname with the exact hostnames assigned to the three frontend services. `ALLOWED_HOSTS` contains hostnames without `https://`; `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS`, and the three portal URLs use full `https://` URLs. Generate a strong random `SECRET_KEY` (at least 50 characters) and unique database password locally, then paste them directly into Coolify without sharing them in chat.

Email is needed for invitations and password recovery. Set these variables to your SMTP provider's values:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=<smtp-username>
EMAIL_HOST_PASSWORD=<smtp-password>
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=BSK City <noreply@example.com>
```

SMTP is optional for getting the application online. With no SMTP configuration, leave `EMAIL_BACKEND` as `django.core.mail.backends.console.EmailBackend` (the Compose default); messages are written to backend logs, so invitations and password resets are not delivered. Configure SMTP and select the SMTP backend before using those email flows.

## 4. Storage and operations

PostgreSQL data, Redis data, uploaded public media, and private uploaded files use named Compose volumes. Coolify should show these under the resource's persistent storage. Public media is mounted read-only into the frontends for serving; private files stay in the backend-only volume and are downloaded through permission-checked API endpoints. Keep volumes attached during normal redeploys, and configure backups separately; a Docker volume is persistence, not a backup. Back up the database and uploaded files before major upgrades and test restoration.

The backend runs migrations and `collectstatic` at startup. The Django admin and API are reachable through the frontend domains; the backend itself has no public domain or host port. Celery worker and beat are included in the stack. Resident portal deployment is enabled by default.

After the first deployment, check the Coolify health status for all services, then verify:

- `https://manage.example.com/api/v1/health/`
- `https://manage.example.com/admin/`
- login and invitation links from all three portals
- upload and authorized download of a private document

## 5. Port behavior

Do not add `ports:` mappings to `docker-compose.prod.yml`. The `expose:` declarations describe container ports for service discovery; they do not bind host ports. Coolify's reverse proxy handles inbound HTTP/HTTPS on its shared proxy ports and routes traffic by domain to internal port 80. Database, Redis, and Django remain reachable only on the private Compose network.
