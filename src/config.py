from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./sunuprix.db"
    jwt_secret: str = "CHANGE_ME_TO_A_LONG_RANDOM_SECRET_FOR_LOCAL_DEVELOPMENT"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 8
    anomaly_threshold_percent: float = 40.0
    stale_after_days: int = 30
    upload_dir: str = "uploads"
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
