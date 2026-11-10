from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DB_URL: str = "sqlite:///./users.db"
    SECRET_KEY: str = 'test-secret-key-for-development-only'
    ALGORITHM: str = 'HS256'
    ACCESS_TOKEN_EXPIRE_MINUTES: str = 30
    REDIS_HOST: str = '127.0.0.1'
    REDIS_PORT: int = 6379
    ACCESS_TOKEN_LIFE_MINUTE: int = 10
    REFRESH_TOKEN_LIFE_DAY: int = 7


    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
