"""Verify-code generation, SHA-256 PDF hashing, and worker display masking helpers."""

import hashlib
import secrets


def make_verify_code() -> str:
    """Return ~12 URL-safe characters suitable for public /verify/<code> URLs."""
    return secrets.token_urlsafe(9)


def pdf_digest(pdf_bytes: bytes) -> str:
    """Return lowercase SHA-256 hex digest of exact PDF bytes."""
    return hashlib.sha256(pdf_bytes).hexdigest()


def mask_worker_name(full_name: str | None) -> str:
    """Return first name and last initial only (never exposes a full name)."""
    if not full_name:
        return "GigLedger Worker"
    parts = [part for part in full_name.strip().split() if part]
    if not parts:
        return "GigLedger Worker"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0].upper()}."
