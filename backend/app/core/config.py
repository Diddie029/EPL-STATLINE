
import secrets

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "EPL STATLINE"
    environment: str = "development"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/epl_statline"

    jwt_secret_key: str = "change-this-development-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if isinstance(value, str):
            return [
                item.strip()
                for item in value.split(",")
                if item.strip()
            ]
        return value

    @model_validator(mode="after")
    def validate_security_settings(self):
        if self.environment.lower() == "production":
            if (
                self.jwt_secret_key == "change-this-development-secret"
                or len(self.jwt_secret_key) < 32
            ):
                raise ValueError(
                    "Production requires a strong JWT secret of at least 32 characters."
                )

            if self.database_url.endswith(
                "postgres:postgres@localhost:5432/epl_statline"
            ):
                raise ValueError(
                    "Production must use dedicated database credentials."
                )

        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
