from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ai_internal_key: str = "change-me"
    gemini_api_key: str = ""
    gemini_model: str = ""
    database_url: str = ""
    direct_url: str = ""
    tesseract_enabled: bool = False
    max_image_mb: int = 8
    request_timeout_sec: int = 11
    log_level: str = "info"
    rate_limit_per_min: int = 30
    daily_call_cap: int = 1000


settings = Settings()
