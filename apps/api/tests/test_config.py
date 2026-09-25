"""
Tests for the production-safety startup checks in core/config.py — the
app must refuse to start with a publicly-known SECRET_KEY or DATABASE_URL
while ENVIRONMENT=production. Found and fixed as a real gap during a
hardening review: the README documented this behavior as "verified for
all three cases," but no automated test actually existed — only a
one-off manual check from an earlier session. These tests close that gap
permanently.

Settings is a pydantic-settings BaseSettings — constructing it directly
with explicit kwargs (rather than relying on the module-level `settings`
singleton, which is built once at import time from whatever the process's
actual environment variables were) is what lets these tests exercise all
three combinations without needing to fork a separate process per case.
"""
import pytest
from pydantic import ValidationError

from app.core.config import Settings, PLACEHOLDER_SECRET_KEY, DEFAULT_DATABASE_URL


def test_production_with_placeholder_secret_key_refuses_to_start():
    with pytest.raises(ValidationError, match="SECRET_KEY is still the placeholder"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY=PLACEHOLDER_SECRET_KEY,
            DATABASE_URL="postgresql+asyncpg://real_user:real_pw@realhost:5432/realdb",
        )


def test_production_with_default_database_url_refuses_to_start():
    with pytest.raises(ValidationError, match="DATABASE_URL is still the default"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="a-real-64-char-hex-secret-not-the-placeholder-value-abcdef0123456789",
            DATABASE_URL=DEFAULT_DATABASE_URL,
        )


def test_production_with_real_secret_and_real_db_starts_normally():
    s = Settings(
        ENVIRONMENT="production",
        SECRET_KEY="a-real-64-char-hex-secret-not-the-placeholder-value-abcdef0123456789",
        DATABASE_URL="postgresql+asyncpg://real_user:real_pw@realhost:5432/realdb",
    )
    assert s.ENVIRONMENT == "production"


def test_development_with_placeholder_values_starts_normally():
    """The checks are production-only, deliberately — a developer running
    the default docker-compose setup locally should never be forced to
    generate a real secret just to run `docker-compose up`."""
    s = Settings(
        ENVIRONMENT="development",
        SECRET_KEY=PLACEHOLDER_SECRET_KEY,
        DATABASE_URL=DEFAULT_DATABASE_URL,
    )
    assert s.ENVIRONMENT == "development"
