from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Coriot API"
    app_env: str = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    host: str = "0.0.0.0"
    port: int = 8000
    database_url: str = "postgresql+psycopg://coriot:coriot@db:5432/coriot"
    auth_secret: str = "change-this-secret"
    auth_session_seconds: int = 28800
    auth_cookie_secure: bool = False
    application_online_threshold_seconds: int = 360
    device_online_threshold_seconds: int = 360
    influxdb_url: str = "http://172.20.10.190:8086"
    influxdb_token: str = ""
    influxdb_org: str = ""
    influxdb_bucket: str = ""
    influxdb_measurement: str = "coriot_uplink"
    influx_timeout_ms: int = 3000
    influx_query_lookback_days: int = 30
    influx_query_future_hours: int = 0
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_channel: str = "coriot:telemetry"
    telemetry_export_dir: str = "/app/data/exports"
    telemetry_export_retention_days: int = 7
    telemetry_export_timeout_ms: int = 600000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
