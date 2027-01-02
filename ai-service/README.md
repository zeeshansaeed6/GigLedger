# ai-service

FastAPI service (owner: Ajay): screenshot/notification extraction and appeal drafting. Owns schema `ai` (Alembic).

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --port 8001 --reload
ruff check . && pytest
```

Never log screenshot content, notification text, worker statements, or extracted amounts.

## How to migrate

1. Run `docs/db/neon-setup.sql` on your Neon branch first (creates schema `ai` and the `ai_svc` role).
2. Set `DIRECT_URL` in `.env` (non-pooler Neon URL) and run:
   ```bash
   alembic upgrade head
   ```

## Render deployment

- **Root Directory:** `ai-service`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/health`
- **Required Env Vars:** `AI_INTERNAL_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `DATABASE_URL` (pooled Neon URL), `REQUEST_TIMEOUT_SEC=11`, `RATE_LIMIT_PER_MIN=30`, `DAILY_CALL_CAP=1000`.

## Runbook (quota & incidents)

- **Gemini quota / outage:** `extract_from_screenshot` falls back to Tesseract (if `TESSERACT_ENABLED=true`) or an empty manual-entry draft with `needsReview` populated; `parse_notification` falls back to rules or a manual draft; `draft_appeal_letter` falls back to native `en`/`hi`/`te` templates. `core-api` never receives a 500 from Gemini unavailability.
- **Rate / daily cap hit:** Returns `429 RATE_LIMIT_EXCEEDED` or `429 DAILY_QUOTA_EXCEEDED`. Adjust `RATE_LIMIT_PER_MIN` / `DAILY_CALL_CAP` in Render if needed.
- **Key rotation:** Update `GEMINI_API_KEY` or `AI_INTERNAL_KEY` in Render (and `AI_INTERNAL_KEY` in `core-api` simultaneously) and redeploy.
- **Inspecting logs:** Query `ai.extraction_logs` (`kind`, `model`, `prompt_version`, `latency_ms`, `status`, `created_at`).
