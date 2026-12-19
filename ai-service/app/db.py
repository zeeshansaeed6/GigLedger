"""Database engine, session factory, and schema 'ai' ORM models."""

from datetime import datetime
from functools import lru_cache

from sqlalchemy import DateTime, Integer, MetaData, String, create_engine, func
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    metadata = MetaData(schema="ai")


class ExtractionLog(Base):
    """Metadata-only log of AI service calls. Never stores content or PII."""

    __tablename__ = "extraction_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


def normalize_db_url(url: str) -> str:
    """Ensure postgresql URLs use the psycopg v3 driver."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


@lru_cache(maxsize=1)
def get_engine(url: str | None = None) -> Engine | None:
    """Return a cached SQLAlchemy engine, or None when DATABASE_URL is unset."""
    raw_url = url if url is not None else settings.database_url
    if not raw_url:
        return None
    db_url = normalize_db_url(raw_url)
    connect_args = {"connect_timeout": 10} if db_url.startswith("postgresql") else {}
    return create_engine(db_url, pool_pre_ping=True, connect_args=connect_args)


def get_session_factory() -> sessionmaker[Session] | None:
    """Return a sessionmaker bound to the configured engine, or None."""
    engine = get_engine()
    if engine is None:
        return None
    return sessionmaker(bind=engine, expire_on_commit=False)
