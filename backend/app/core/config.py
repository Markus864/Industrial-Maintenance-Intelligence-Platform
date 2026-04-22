from typing import Dict, List
from urllib.parse import quote, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


def _inject_redis_password(url: str, password: str) -> str:
    if not url or not password or not url.startswith("redis://"):
        return url

    parsed = urlsplit(url)
    if parsed.password:
        return url

    hostname = parsed.hostname or ""
    port = f":{parsed.port}" if parsed.port else ""
    auth = f":{quote(password, safe='')}"
    netloc = f"{auth}@{hostname}{port}"

    return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    APP_SECRET_KEY: str
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str
    DATABASE_NAME: str = "imip_dev"

    # Redis / Celery
    REDIS_URL: str = "redis://redis:6379/0"
    REDIS_PASSWORD: str = "changeme"
    CELERY_BROKER_URL: str = "redis://redis:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/1"

    # JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 240  # 4 hours per SOW

    # AI / Google Generative AI (Phase 3)
    GEMINI_API_KEY: str = ""
    AI_MODEL: str = "gemini-2.0-flash-001"
    AI_FALLBACK_MODELS: List[str] = ["gemini-2.5-flash-lite"]

    # eMaint CMMS
    EMAINT_API_BASE_URL: str = ""
    EMAINT_API_KEY: str = ""
    EMAINT_SANDBOX_MODE: bool = True

    # Document Storage
    DOCUMENT_STORAGE_BACKEND: str = "local"  # gcp | local
    DOCUMENT_STORAGE_PATH: str = "/data/documents"

    # GCP (dev only)
    GCP_PROJECT_ID: str = ""
    GCP_REGION: str = "us-central1"
    GCP_STORAGE_BUCKET: str = ""

    # Web Search (Phase 3, optional)
    WEB_SEARCH_API_KEY: str = ""
    WEB_SEARCH_ENABLED: bool = False

    # CORS — must be a JSON array in .env: CORS_ORIGINS=["http://localhost:3000"]
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]

    # Edge service API key (Industrial PC → Platform)
    EDGE_API_KEY: str = "changeme-edge-api-key"

    # Demo / prototype PLC bridge
    DEMO_PLC_ASSET_ID_ALIASES: Dict[str, str] = {"MACHINE-001": "PLC-001"}
    DEMO_PLC_AUTO_CREATE_WORK_ORDERS: bool = True
    DEMO_PLC_WORK_ORDER_PREFIX: str = "PLCWO"
    DEMO_PLC_WORK_ORDER_ASSIGNED_USER_ID: int | None = None

    # PostgreSQL user (used by Docker Compose healthcheck)
    DATABASE_USER: str = "imip_user"
    DATABASE_PASSWORD: str = "changeme"

    @property
    def resolved_redis_url(self) -> str:
        return _inject_redis_password(self.REDIS_URL, self.REDIS_PASSWORD)

    @property
    def resolved_celery_broker_url(self) -> str:
        return _inject_redis_password(self.CELERY_BROKER_URL, self.REDIS_PASSWORD)

    @property
    def resolved_celery_result_backend(self) -> str:
        return _inject_redis_password(self.CELERY_RESULT_BACKEND, self.REDIS_PASSWORD)


settings = Settings()

