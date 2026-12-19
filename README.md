# GigLedger

Income record, proof and protection for India's gig workers. Student project (working name `gigledger`).

A React Native app plus a Node.js core API, a Python AI service and a Django portal, all on one Neon Postgres (schemas `public`, `portal`, `ai`).

## Team and ownership

| Member | Role | Owns |
|---|---|---|
| Zeeshan (lead) | Core API, mobile app, reviewer | `mobile/`, `core-api/`, schema `public`, `.github/` |
| Ajay | AI service | `ai-service/`, schema `ai` |
| Mayank | Portal and reports | `portal/`, schema `portal`, Python CI |

Contact: saeedzeeshan2003@gmail.com (Zeeshan)

## Folder map

```
mobile/      React Native + Expo app (development build, not Expo Go)
core-api/    Node.js + Express + Prisma
ai-service/  Python FastAPI (extraction, appeal drafter)
portal/      Django (statements, verify page, insights)
docs/        openapi.yaml, fixtures, architecture, db setup, ownership
.github/     CODEOWNERS, PR template, issue templates, workflows
```

## Run each service

```bash
# core-api  -> http://localhost:4000/v1/health
cd core-api && cp .env.example .env && npm install && npm run dev

# ai-service -> http://localhost:8001/health
cd ai-service && python -m venv .venv && pip install -r requirements-dev.txt
cp .env.example .env && uvicorn app.main:app --port 8001 --reload

# portal -> http://localhost:8002/health
cd portal && python -m venv .venv && pip install -r requirements-dev.txt
cp .env.example .env && python manage.py runserver 8002

# mobile (see mobile/README.md)
cd mobile && npm install && npx expo run:android
```

## Docs

- [API contract](docs/openapi.yaml) and [fixtures](docs/fixtures/)
- [Architecture](docs/architecture.md)
- [Ownership and schema-change rule](docs/ownership.md)
- [Neon setup SQL](docs/db/neon-setup.sql)

## Workflow

Nobody pushes to `main`. One branch per task, small PRs, CI green, review by Zeeshan, squash merge.
Details in [CONTRIBUTING.md](CONTRIBUTING.md).
