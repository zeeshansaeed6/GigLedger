# portal

Django portal (owner: Mayank): statements and PDF, verify page, pooled insights, WebView pages. Owns schema `portal` (Django migrations). Reads `public` only through the `v_*` views.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
python manage.py runserver 8002
ruff check . && pytest
```

Models and migrations are intentionally empty. Without `DATABASE_URL` it falls back to local sqlite.
