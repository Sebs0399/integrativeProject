from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application security and JWT settings loaded from environment or .env."""

    jwt_secret_key: str = "integrative-project-dev-secret-key-change-me-32b"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    api_role: str = "admin"
    auth_username: str = "admin"
    auth_password: str = "admin123"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

