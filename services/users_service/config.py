from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DB_URL: str = "sqlite:///./users.db"
    SECRET_KEY: str = 'test-secret-key-for-development-only'
    ALGORITHM: str = 'HS256'
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10
    REDIS_HOST: str = '127.0.0.1'
    REDIS_PORT: int = 6379
    REFRESH_TOKEN_LIFE_DAY: int = 7
    OTP_CHEAT_CODE: str = '1234567'


    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
