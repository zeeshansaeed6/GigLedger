# Ownership

| Path / schema | Owner | Migrations |
|---|---|---|
| `mobile/`, `core-api/`, `.github/`, `docs/openapi.yaml` | Zeeshan | - |
| schema `public` (+ views) | Zeeshan | Prisma |
| `ai-service/`, schema `ai` | Ajay | Alembic |
| `portal/`, schema `portal` | Mayank | Django |
| `docs/` (rest) | everyone, via PR | - |

**Schema-change rule:** only the schema owner edits it. Need a change elsewhere? Open an issue labelled `schema-change` with table, columns and reason. The three views `v_earnings_confirmed`, `v_expenses`, `v_pool_contributors` are a contract with Mayank: add columns freely, rename or remove only after telling him.
