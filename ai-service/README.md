# ai-service

FastAPI service (owner: Ajay): screenshot/notification extraction and appeal drafting. Owns schema `ai` (Alembic).

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --port 8001 --reload
ruff check . && pytest
```

Endpoints are stubs returning `docs/fixtures/` data. Never log screenshot content, notification text or amounts.
