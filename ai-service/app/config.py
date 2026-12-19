from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ai_internal_key: str = "change-me"
    gemini_api_key: str = ""
    database_url: str = ""


settings = Settings()
