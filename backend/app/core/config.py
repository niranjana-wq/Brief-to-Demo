"""Environment-based settings. Every value here has a sane local default so
the app boots without a .env file; copy .env.example to .env and fill in
real values (GEMINI_API_KEY especially) before relying on it for anything.
"""

from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- app ---
    environment: str = "development"
    cors_origins: str = "http://localhost:3000"

    # --- database (unused until real models replace the in-memory store —
    # see app/db/session.py and app/db/repository.py) ---
    database_url: str = "postgresql+asyncpg://conjure:conjure@localhost:5432/conjure"

    # --- admin auth ---
    jwt_secret: str = "change-me-in-env"
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = 60 * 8  # 8 hours, mirrors the frontend mock session lifetime

    # --- gemini (single shared GCP project across all 5 agent calls) ---
    gemini_api_key: str = ""
    # gemini-2.5-flash was retired for new projects; the live API's 404
    # error names gemini-3.6-flash as its replacement (confirmed 2026-08-21
    # against the real Gemini API, not from static knowledge).
    gemini_model: str = "gemini-3.6-flash"

    # The google-genai SDK has been observed taking noticeably longer than
    # raw REST for the same prompt/model (16-20s+ vs ~6s in testing) and can
    # occasionally hang well past that with no bound at all. This caps a
    # single call so one slow request can't hang a whole /attempts call
    # forever; raise it if legitimate calls start hitting the ceiling.
    gemini_request_timeout_ms: int = 45_000

    # Free-tier quota is per Google Cloud project, not per API key, so every
    # agent draws from this one shared budget. Raise these once billing is on.
    gemini_rpm_limit: int = 10
    gemini_rpd_limit: int = 1500
    gemini_tpm_limit: int = 250_000

    # --- file storage (local disk placeholder; swap for S3 later) ---
    file_storage_dir: str = "./uploads"

    # --- business rules ---
    max_trials_per_email: int = 3

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def sqlalchemy_database_url_and_connect_args(self) -> tuple[str, dict]:
        """Neon (and most managed Postgres providers) hand out a plain
        postgresql://...?sslmode=require connection string, shaped for the
        sync psycopg2/libpq driver. We use asyncpg instead (real async I/O
        via SQLAlchemy's asyncio extension), which needs +asyncpg in the
        scheme and an `ssl` connect_arg — asyncpg.connect() has no
        `sslmode` kwarg, so leaving it in the URL's query string raises a
        TypeError at connect time instead of enabling TLS.
        """
        parsed = urlsplit(self.database_url)
        scheme = "postgresql+asyncpg" if parsed.scheme in ("postgresql", "postgres") else parsed.scheme

        query = dict(parse_qsl(parsed.query))
        connect_args: dict = {}
        sslmode = query.pop("sslmode", None)
        if sslmode and sslmode != "disable":
            connect_args["ssl"] = True

        normalized = urlunsplit((scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))
        return normalized, connect_args


@lru_cache
def get_settings() -> Settings:
    return Settings()
