from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DB_URL: str = "sqlite:///./events.db"
    USERS_SERVICE_URL: str = "http://localhost:8001"
    WISHLIST_SERVICE_URL: str = "http://localhost:8002"
    SECRET_KEY: str = 'test-secret-key-for-development-only'
    ALGORITHM:str = "HS256"
    EVENT_SERVICE_URL: str = 'http://localhost:8003'

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
