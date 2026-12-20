"""Environment-backed settings shared by the application."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Environment-backed project, partner Gateway and Core simulation settings."""

    app_name: str = "CAAR Open Innovation Platform"
    app_env: str = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./data/caar_open_innovation.db"
    gateway_signing_secret: str = Field(default="", validation_alias="CAAR_GATEWAY_SIGNING_SECRET")
    gateway_issuer: str = Field(default="caar-gateway-academic-simulation", validation_alias="CAAR_GATEWAY_ISSUER")
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=3600, validation_alias="CAAR_ACCESS_TOKEN_TTL_SECONDS")
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600, validation_alias="CAAR_RATE_LIMIT_WINDOW_SECONDS")
    core_request_timeout_seconds: float = Field(default=2.0, gt=0, le=60, validation_alias="CAAR_CORE_REQUEST_TIMEOUT_SECONDS")
    core_max_concurrency: int = Field(default=16, ge=1, le=1000, validation_alias="CAAR_CORE_MAX_CONCURRENCY")
    circuit_failure_threshold: int = Field(default=3, ge=1, le=100, validation_alias="CAAR_CIRCUIT_FAILURE_THRESHOLD")
    circuit_recovery_seconds: float = Field(default=15.0, gt=0, le=600, validation_alias="CAAR_CIRCUIT_RECOVERY_SECONDS")
    simulated_core_mode: str = Field(default="available", validation_alias="CAAR_SIMULATED_CORE_MODE")
    security_admin_token: str = Field(default="", validation_alias="CAAR_SECURITY_ADMIN_TOKEN")
    credential_rotation_days: int = Field(default=90, ge=1, le=3650, validation_alias="CAAR_CREDENTIAL_ROTATION_DAYS")
    anomaly_failure_threshold: int = Field(default=5, ge=1, le=1000, validation_alias="CAAR_ANOMALY_FAILURE_THRESHOLD")
    internal_breach_target_hours: int = Field(default=72, ge=1, le=120, validation_alias="CAAR_INTERNAL_BREACH_TARGET_HOURS")

    ouedkniss_client_id: str = Field(default="ouedkniss-demo", validation_alias="CAAR_OUEDKNISS_CLIENT_ID")
    ouedkniss_client_secret: str = Field(default="", validation_alias="CAAR_OUEDKNISS_CLIENT_SECRET")
    ouedkniss_rate_limit_per_minute: int = Field(default=60, ge=1, validation_alias="CAAR_OUEDKNISS_RATE_LIMIT_PER_MINUTE")
    banks_client_id: str = Field(default="banks-demo", validation_alias="CAAR_BANKS_CLIENT_ID")
    banks_client_secret: str = Field(default="", validation_alias="CAAR_BANKS_CLIENT_SECRET")
    banks_rate_limit_per_minute: int = Field(default=30, ge=1, validation_alias="CAAR_BANKS_RATE_LIMIT_PER_MINUTE")
    garage_client_id: str = Field(default="garage-network-demo", validation_alias="CAAR_GARAGE_CLIENT_ID")
    garage_client_secret: str = Field(default="", validation_alias="CAAR_GARAGE_CLIENT_SECRET")
    garage_rate_limit_per_minute: int = Field(default=30, ge=1, validation_alias="CAAR_GARAGE_RATE_LIMIT_PER_MINUTE")
    telematics_client_id: str = Field(default="telematics-provider-demo", validation_alias="CAAR_TELEMATICS_CLIENT_ID")
    telematics_client_secret: str = Field(default="", validation_alias="CAAR_TELEMATICS_CLIENT_SECRET")
    telematics_rate_limit_per_minute: int = Field(default=120, ge=1, validation_alias="CAAR_TELEMATICS_RATE_LIMIT_PER_MINUTE")
    insurtech_client_id: str = Field(default="insurtech-demo", validation_alias="CAAR_INSURTECH_CLIENT_ID")
    insurtech_client_secret: str = Field(default="", validation_alias="CAAR_INSURTECH_CLIENT_SECRET")
    insurtech_rate_limit_per_minute: int = Field(default=60, ge=1, validation_alias="CAAR_INSURTECH_RATE_LIMIT_PER_MINUTE")
    expert_client_id: str = Field(default="automotive-experts-demo", validation_alias="CAAR_EXPERT_CLIENT_ID")
    expert_client_secret: str = Field(default="", validation_alias="CAAR_EXPERT_CLIENT_SECRET")
    expert_rate_limit_per_minute: int = Field(default=30, ge=1, validation_alias="CAAR_EXPERT_RATE_LIMIT_PER_MINUTE")

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
