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
    admin_url: str = ""  # when set, staff tools answer browsers only from this address
    cors_origins: str = "http://localhost:3000,http://admin.localhost:3000,http://portal.localhost:3000,http://localhost:8081"

    supabase_url: str = "http://127.0.0.1:54321"
    supabase_secret_key: str = ""  # server only: storage and account deletion
    supabase_jwt_secret: str = ""  # only for projects still using the legacy shared secret
    require_staff_mfa: bool = True
    reauth_minutes: int = 15

    resend_api_key: str = ""
    resend_webhook_secret: str = ""
    email_from: str = "Afrivexis <no-reply@afrivexis.com>"

    # WhatsApp Business Platform (Meta Cloud API). All must be set before the switch in the admin panel can go on.
    whatsapp_token: str = ""
    whatsapp_phone_id: str = ""
    whatsapp_number: str = ""  # digits only with country code, for the wa.me link
    whatsapp_app_secret: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_api_version: str = ""  # for example v24.0; use the version shown in the Meta dashboard
    whatsapp_template: str = "afrivexis_alert"
    whatsapp_template_language: str = "en"

    anthropic_api_key: str = ""
    assistant_model: str = "claude-opus-5-6"

    clamav_host: str = ""  # uploads stay off until a virus scanner is set
    clamav_port: int = 3310
    storage_bucket: str = "private"
    max_upload_mb: int = 10

    web_server_key: str = ""  # shared with the website server, so its visitors do not share one limit
    requests_per_address: int = 6000  # a minute; phone networks put many people behind one address
    requests_per_session: int = 600
    stats_seconds: int = 300  # how long the public counts are kept
    redis_url: str = ""  # set when running more than one API instance
    sentry_dsn: str = ""
    trust_proxy: bool = False  # true on Railway, where the last X-Forwarded-For entry is the client

    @property
    def is_live(self) -> bool:
        return self.environment in ("staging", "production")

    @property
    def whatsapp_ready(self) -> bool:
        return all((self.whatsapp_token, self.whatsapp_phone_id, self.whatsapp_number, self.whatsapp_app_secret, self.whatsapp_verify_token, self.whatsapp_api_version))

    @property
    def uploads_enabled(self) -> bool:
        return bool(self.clamav_host and self.supabase_secret_key)


@lru_cache
def settings() -> Settings:
    s = Settings()
    if s.is_live and not s.require_staff_mfa:
        raise RuntimeError("REQUIRE_STAFF_MFA cannot be turned off outside local development")
    return s
