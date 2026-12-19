from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError

from app.errors import (
    ApiError,
    api_error_handler,
    http_exception_handler,
    validation_exception_handler,
)
from app.routes import appeal, extract, health

app = FastAPI(title="GigLedger AI service")
app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)

app.include_router(health.router)
app.include_router(extract.router)
app.include_router(appeal.router)
