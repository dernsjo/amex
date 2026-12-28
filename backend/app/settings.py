from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Configuration from environment variables or backend/.env (see .env.example)."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Absolute path so the DB location doesn't depend on the working directory.
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'expenses.db').as_posix()}"
    cors_origins: list[str] = ["http://localhost:5173"]

    # Supabase Auth. Tokens signed with the project's asymmetric keys are checked
    # against its JWKS; projects still on the legacy shared secret set the secret.
    supabase_url: str | None = None  # https://<project-ref>.supabase.co
    supabase_jwt_secret: str | None = None
    jwt_audience: str = "authenticated"

    # Who may use the app: comma-separated emails. Empty means anyone with a valid
    # token, except on Vercel, where it means nobody.
    allowed_emails: str = ""
    vercel: bool = False  # Vercel sets VERCEL=1

    @field_validator("database_url")
    @classmethod
    def _use_psycopg(cls, url: str) -> str:
        """Hosts hand out postgres:// URLs, which SQLAlchemy would open with a driver we don't ship."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url.removeprefix(prefix)
        return url

    @model_validator(mode="after")
    def _require_a_real_database_on_vercel(self):
        """Vercel can't keep a SQLite file, so fail at startup and say what's missing."""
        if self.vercel and self.database_url.startswith("sqlite"):
            raise ValueError("DATABASE_URL is not set for this deployment: add it in Vercel and redeploy")
        return self

    def may_sign_in(self, email: str) -> bool:
        allowed = {e.strip().lower() for e in self.allowed_emails.split(",") if e.strip()}
        if not allowed:
            return not self.vercel
        return email.lower() in allowed

    @property
    def jwt_issuer(self) -> str | None:
        return f"{self.supabase_url.rstrip('/')}/auth/v1" if self.supabase_url else None


settings = Settings()
