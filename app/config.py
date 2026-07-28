from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    database_url: str = "sqlite:///./data/tiktok_reference.db"
    enable_mock_tiktok: bool = True
    enable_dev_controls: bool = True
    secret_key: str = "replace-for-local-development"
    asset_roots: str = ""
    default_operator_email: str = "andy@example.local"
    default_operator_name: str = "Andy"

    @property
    def dev_controls_enabled(self) -> bool:
        return self.app_env == "development" and self.enable_dev_controls


def get_settings() -> Settings:
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///./data/tiktok_reference.db"),
        enable_mock_tiktok=_bool("ENABLE_MOCK_TIKTOK", True),
        enable_dev_controls=_bool("ENABLE_DEV_CONTROLS", True),
        secret_key=os.getenv("SECRET_KEY", "replace-for-local-development"),
        asset_roots=os.getenv("ASSET_ROOTS", ""),
        default_operator_email=os.getenv("DEFAULT_OPERATOR_EMAIL", "andy@example.local"),
        default_operator_name=os.getenv("DEFAULT_OPERATOR_NAME", "Andy"),
    )
