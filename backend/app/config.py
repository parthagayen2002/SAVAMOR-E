from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEV_SECRET = "dev-insecure-secret-change-me-0123456789abcdef"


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

    def validate_for_runtime(self) -> None:
        if self.environment == "prod" and self.jwt_secret == INSECURE_DEV_SECRET:
            raise RuntimeError("SPENDAHEAD_JWT_SECRET must be set in production")
        if len(self.jwt_secret) < 32:
            raise RuntimeError("SPENDAHEAD_JWT_SECRET must be at least 32 characters")
