"""
Centralized configuration. All secrets come from environment variables —
never hardcoded, never committed. See .env.example for required keys.
"""
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List

PLACEHOLDER_SECRET_KEY = "CHANGE_ME_IN_ENV"
DEFAULT_DATABASE_URL = "postgresql+asyncpg://smartnrw:smartnrw@postgres:5432/smartnrw"


class Settings(BaseSettings):
    PROJECT_NAME: str = "SmartNRW"
    ENVIRONMENT: str = "development"

    # Database
    DATABASE_URL: str = DEFAULT_DATABASE_URL

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"

    # Security — override in .env, never use this default in production
    SECRET_KEY: str = PLACEHOLDER_SECRET_KEY
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ALGORITHM: str = "HS256"

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]

    # Path to the trained anomaly-detection model artifact. Configurable
    # rather than derived from __file__ parent traversal, because Docker
    # Compose only mounts apps/api into the container — a relative path
    # climbed from inside app/ai/ would try to escape the container's
    # filesystem entirely. See docker-compose.yml for the matching volume
    # mount (./ml/models -> /app/ml_models).
    MODEL_PATH: str = "/app/ml_models/anomaly_model.joblib"

    # A device with no heartbeat inside this window is reported OFFLINE
    # (see api/routes_devices.py). 180s = 3 missed heartbeats at the
    # gateway's expected 60s interval — long enough to tolerate one slow
    # network blip without flapping, short enough that "online" still
    # means "we heard from it within the last few minutes," not the last
    # hour.
    DEVICE_OFFLINE_THRESHOLD_SECONDS: int = 180

    model_config = SettingsConfigDict(env_file=".env")

    @model_validator(mode="after")
    def _reject_placeholder_secret_in_production(self) -> "Settings":
        # A named, previously-documented gap, closed here rather than left
        # as a permanent "known limitation": running with ENVIRONMENT=
        # production and the default placeholder SECRET_KEY would mean
        # every JWT is signed with a publicly-known value committed to
        # this repository's own README — an attacker could forge valid
        # tokens for ANY user, including admin, without ever touching the
        # database. Failing startup is the correct response, not a
        # warning log that's easy to miss in a deployment's noise.
        if self.ENVIRONMENT == "production" and self.SECRET_KEY == PLACEHOLDER_SECRET_KEY:
            raise ValueError(
                "SECRET_KEY is still the placeholder value while ENVIRONMENT=production. "
                "Generate a real secret (e.g. `openssl rand -hex 32`) and set it in .env "
                "before running in production. Refusing to start with a publicly-known "
                "signing key."
            )
        return self

    @model_validator(mode="after")
    def _reject_default_database_credentials_in_production(self) -> "Settings":
        # Same class of gap as the SECRET_KEY check above, closed for the
        # same reason: docker-compose.yml's own default DATABASE_URL
        # (smartnrw/smartnrw) is committed to this public repository. A
        # production deployment that never overrides it is running with
        # a database password anyone who has read this codebase already
        # knows — found during a hardening review that correctly pointed
        # out the SECRET_KEY check alone doesn't cover this identical
        # risk on the database credential.
        if self.ENVIRONMENT == "production" and self.DATABASE_URL == DEFAULT_DATABASE_URL:
            raise ValueError(
                "DATABASE_URL is still the default smartnrw/smartnrw credential while "
                "ENVIRONMENT=production. Set a real DATABASE_URL (with a real, non-default "
                "password) in .env before running in production. Refusing to start with a "
                "publicly-known database password."
            )
        return self


settings = Settings()
