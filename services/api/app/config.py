"""All settings come from the environment. Nothing here has a secret default."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "local"  # local | test | staging | production
    database_url: str = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
    db_pool_max: int = 10
    statement_seconds: int = 20  # the longest one question to the database may take during a request
    web_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"
    admin_url: str = ""  # when set, staff tools answer browsers only from this address
    cors_origins: str = "http://localhost:3000,http://admin.localhost:3001,http://portal.localhost:3002,http://company.localhost:3003,http://localhost:8081"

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

    expo_access_token: str = ""  # phone notifications. Must be set before their switch in the admin panel can go on

    anthropic_api_key: str = ""
    assistant_model: str = "claude-opus-5-6"

    clamav_host: str = ""  # uploads stay off until a virus scanner is set
    clamav_port: int = 3310
    storage_bucket: str = "private"
    max_upload_mb: int = 10
    media_bucket: str = "media"  # public: checked pictures, under names nobody can guess

    mux_token_id: str = ""  # Mux stores and plays the videos that merchants upload. Links to YouTube and Vimeo work without it.
    mux_token_secret: str = ""
    mux_webhook_secret: str = ""
    mux_max_videos: int = 10  # all merchants together. Mux's free plan stores 10; raise this only with a paid plan
    mux_max_minutes: int = 20  # for one video

    # Paystack takes online payments. A test key (sk_test_) moves no real money and is refused in production; a live key works only there.
    paystack_secret_key: str = ""
    paystack_webhook_secret: str = ""  # whsec_..., from Developers, API configuration
    paystack_url: str = "https://api.paystack.co"  # another address only for the stand-in on your own computer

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
    def push_ready(self) -> bool:
        return bool(self.expo_access_token)

    @property
    def pictures_enabled(self) -> bool:
        """Pictures are drawn again from their pixels, so nothing hidden in the original file is kept. That needs no virus scanner."""
        return bool(self.supabase_secret_key)

    @property
    def videos_enabled(self) -> bool:
        return all((self.mux_token_id, self.mux_token_secret, self.mux_webhook_secret))

    @property
    def payments_test(self) -> bool:
        return not self.paystack_secret_key.startswith("sk_live_")

    @property
    def payments_ready(self) -> bool:
        return bool(self.paystack_secret_key and self.paystack_webhook_secret) and self.payments_test == (self.environment != "production")

    @property
    def uploads_enabled(self) -> bool:
        return bool(self.clamav_host and self.supabase_secret_key)


@lru_cache
def settings() -> Settings:
    s = Settings()
    if s.is_live and not s.require_staff_mfa:
        raise RuntimeError("REQUIRE_STAFF_MFA cannot be turned off outside local development")
    if s.is_live and s.paystack_url != "https://api.paystack.co":
        raise RuntimeError("PAYSTACK_URL can only point elsewhere during local development")
    return s
