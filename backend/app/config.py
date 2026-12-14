import json
from typing import Annotated
from urllib.parse import urlsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

INSECURE_DEV_SECRET = "dev-insecure-secret-change-me-0123456789abcdef"

# Outside production, browsers may call the API from the Expo web dev server (port 8081) on this
# machine or the local network. The phone app needs no CORS at all; browsers do.
DEV_WEB_ORIGIN_REGEX = (
    r"^http://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3})"
    r":(8081|19006)$"
)

# The home-screen web app on GitHub Pages (D31). Always allowed, so it works with no Render setting.
WEB_APP_ORIGIN = "https://parthagayen2002.github.io"


class Settings(BaseSettings):
    """Runtime configuration. Every field can be set via env var `SPENDAHEAD_<NAME>` or `.env`."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="SPENDAHEAD_", extra="ignore")

    environment: str = "dev"  # dev | test | prod
    database_url: str = "sqlite:///./spendahead.db"

    jwt_secret: str = INSECURE_DEV_SECRET
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30
    bcrypt_rounds: int = 12

    # Extra browser origins allowed to call the API, e.g. '["https://app.example.com"]'. Read
    # loosely (see _read_origins): a value typed a little wrong must not stop the server starting.
    cors_origins: Annotated[list[str], NoDecode] = []

    # Optional AI rewording of insights / morning summary (D27). Off unless set; users opt in
    # too. The key may instead come from ANTHROPIC_API_KEY or an `ant auth login` profile.
    ai_rephrase: bool = False
    ai_model: str = "claude-opus-5-5"
    anthropic_api_key: str | None = None

    @field_validator("database_url")
    @classmethod
    def _use_psycopg(cls, url: str) -> str:
        """Hosts such as Neon and Render hand out `postgres://` / `postgresql://` URLs; SQLAlchemy
        needs the driver named, and psycopg 3 is the one installed."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix) :]
        return url

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _read_origins(cls, value):
        """A JSON list or comma-separated addresses, quoted or not. Each keeps only its
        scheme://host[:port], lower-cased, because that is all a browser sends as its Origin:
        a trailing slash or a path such as /SAVAMOR-E would otherwise never match."""
        if isinstance(value, str):
            text = value.strip()
            try:
                value = json.loads(text) if text.startswith("[") else None
            except ValueError:
                value = None
            if not isinstance(value, list):
                value = text.strip("[]").split(",")
        origins = []
        for item in value:
            parts = urlsplit(str(item).strip().strip("\"'").strip())
            if parts.scheme and parts.netloc:
                origins.append(f"{parts.scheme.lower()}://{parts.netloc.lower()}")
        return origins

    def allowed_origins(self) -> list[str]:
        return list(dict.fromkeys([WEB_APP_ORIGIN, *self.cors_origins]))

    def cors_origin_regex(self) -> str | None:
        return None if self.environment == "prod" else DEV_WEB_ORIGIN_REGEX

    def validate_for_runtime(self) -> None:
        if self.environment == "prod" and self.jwt_secret == INSECURE_DEV_SECRET:
            raise RuntimeError("SPENDAHEAD_JWT_SECRET must be set in production")
        if len(self.jwt_secret) < 32:
            raise RuntimeError("SPENDAHEAD_JWT_SECRET must be at least 32 characters")
