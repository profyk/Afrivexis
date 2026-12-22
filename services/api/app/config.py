"""All settings come from the environment. Nothing here has a secret default."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "local"  # local | test | staging | production
    database_url: str = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
    db_pool_max: int = 10
    web_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"
    cors_origins: str = "http://localhost:3000,http://localhost:8081"

    supabase_url: str = "http://127.0.0.1:54321"
    supabase_secret_key: str = ""  # server only: storage and account deletion
    supabase_jwt_secret: str = ""  # only for projects still using the legacy shared secret
    require_staff_mfa: bool = True
    reauth_minutes: int = 15

    resend_api_key: str = ""
    resend_webhook_secret: str = ""
    email_from: str = "Afrivexis <no-reply@afrivexis.com>"

    anthropic_api_key: str = ""
    assistant_model: str = "claude-opus-5-6"

    clamav_host: str = ""  # uploads stay off until a virus scanner is set
    clamav_port: int = 3310
    storage_bucket: str = "private"
    max_upload_mb: int = 10

    redis_url: str = ""  # set when running more than one API instance
    sentry_dsn: str = ""
    trust_proxy: bool = False  # true on Railway, where the last X-Forwarded-For entry is the client

    @property
    def is_live(self) -> bool:
        return self.environment in ("staging", "production")

    @property
    def uploads_enabled(self) -> bool:
        return bool(self.clamav_host and self.supabase_secret_key)


@lru_cache
def settings() -> Settings:
    s = Settings()
    if s.is_live and not s.require_staff_mfa:
        raise RuntimeError("REQUIRE_STAFF_MFA cannot be turned off outside local development")
    return s
