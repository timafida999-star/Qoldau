from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings

WEAK_SECRET_MARKERS = ("change-this", "change-me", "changeme", "placeholder", "your-secret")


class Settings(BaseSettings):
    database_url: str = "postgresql://qoldau:qoldau@db:5432/qoldau"
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080
    upload_dir: str = "uploads"
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB per image
    rate_limit_enabled: bool = True
    # Comma-separated list of allowed CORS origins. In the subpath deployment the
    # frontend and API are same-origin, so this can be empty; kept configurable
    # for the split-origin dev setup and any future needs.
    cors_origins: str = "http://localhost:5173"
    # Outgoing email. Without SMTP_HOST messages are written to the log instead,
    # which is how local development reads verification links.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    # Public address of the frontend for links in emails, e.g.
    # https://qoldau-kz.duckdns.org or https://esg.kbtu.kz/qoldau
    public_app_url: str = ""
    # Off by default; turning it on requires SMTP_HOST (checked at startup).
    email_verification_required: bool = False
    email_verification_ttl_hours: int = 24

    class Config:
        env_file = ".env"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @field_validator("jwt_secret_key")
    @classmethod
    def reject_weak_secret(cls, value: str) -> str:
        """Fail closed: refuse to start with a missing, short, or placeholder secret.

        The JWT secret is the only thing stopping anyone from forging a token for
        any user, so a weak value must break startup rather than silently
        downgrade authentication to "anyone can log in as anyone".
        """
        if not value or len(value) < 32:
            raise ValueError("JWT_SECRET_KEY must be set to a random value of at least 32 characters")
        if any(marker in value.lower() for marker in WEAK_SECRET_MARKERS):
            raise ValueError("JWT_SECRET_KEY looks like a placeholder; generate a real random secret")
        return value

    @model_validator(mode="after")
    def require_working_email_setup(self) -> "Settings":
        # Fail at startup instead of locking users out or mailing broken links.
        if self.email_verification_required and not self.smtp_host:
            raise ValueError("EMAIL_VERIFICATION_REQUIRED=true needs SMTP_HOST, otherwise nobody can verify an address")
        if self.smtp_host and not self.public_app_url.strip():
            raise ValueError("PUBLIC_APP_URL must be set when SMTP_HOST is set, otherwise email links are broken")
        return self


settings = Settings()
