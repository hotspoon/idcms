from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Only explicitly selected synthetic offline storage is enabled."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        extra="forbid",
        hide_input_in_errors=True,
        case_sensitive=False,
    )

    app_env: Literal["local", "test"] = "local"
    db_profile: Literal["offline"] = "offline"
    database_url: Literal["sqlite+pysqlite:///:memory:", "sqlite+pysqlite:///data/idcms.sqlite"] = (
        "sqlite+pysqlite:///:memory:"
    )
    source_profile: Literal["fixtures"] = "fixtures"
    business_tz: Literal["Asia/Dubai"] = "Asia/Dubai"
    secret_provider: Literal["local_test"] = "local_test"
    enable_background_jobs: bool = False
    demo_data_only: bool = True
    allow_cloud_integration: bool = False

    @model_validator(mode="after")
    def validate_safety(self) -> Self:
        if not self.demo_data_only or self.enable_background_jobs or self.allow_cloud_integration:
            raise ValueError("IDCMS requires synthetic data, manual operation and no cloud access")
        return self
