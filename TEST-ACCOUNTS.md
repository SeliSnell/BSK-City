# Development Test Accounts

The development-only test accounts are created by:

```powershell
docker compose exec -T backend python manage.py seed_test_accounts
```

Run `python manage.py seed_demo_data` first if the demo organizations do not exist. The accounts use one randomly generated shared password. The command stores the login emails and password in the ignored local file [backend/TEST-ACCOUNTS.local.md](./backend/TEST-ACCOUNTS.local.md); it does not print the password or store it in tracked source.

| Role | Login email | Organization |
|---|---|---|
| Platform Super Admin | `platform.admin@bskcity-demo.example.test` | BSK City demo |
| Organization Admin | `admin@bskcity-demo.example.test` | BSK City demo |
| Organization Admin | `admin@adom-property-services-demo.example.test` | Adom Property Services demo |
| Property Manager | `property.manager@bskcity-demo.example.test` | BSK City demo |
| Finance Officer | `finance.officer@bskcity-demo.example.test` | BSK City demo |
| Estate Officer | `estate.officer@bskcity-demo.example.test` | BSK City demo |
| Contractor | `contractor@bskcity-demo.example.test` | BSK City demo |
| Property Owner | `property.owner@bskcity-demo.example.test` | BSK City demo |
| Tenant / Resident | `tenant@bskcity-demo.example.test` | BSK City demo |

Use the management portal at `http://localhost:5173/login`. The command is restricted to `DEBUG=True`. Use `--rotate-password` to replace the shared password for all listed accounts.

These accounts verify authentication and role routing. Some role experiences, including the owner and contractor workflows, are still placeholders pending their implementation phases.
