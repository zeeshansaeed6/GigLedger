from fastapi import FastAPI

from app.routes import appeal, extract, health

app = FastAPI(title="GigLedger AI service")
app.include_router(health.router)
app.include_router(extract.router)
app.include_router(appeal.router)
