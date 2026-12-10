import os
from collections.abc import Mapping
from pathlib import Path
from typing import Literal, Self
from uuid import UUID

from pydantic import UUID4, BaseModel, FilePath, HttpUrl, SecretStr, model_validator


class Settings(BaseModel):
    url: HttpUrl | None = None
    api_key: SecretStr | None = None
    repository_id: UUID | None = None
    asset_ids: tuple[UUID4, ...] = ()
    ca_file: FilePath | None = None
    database: Path = Path("private/memoir.sqlite3")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "WARNING"
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_api_key: SecretStr | None = None

    @model_validator(mode="after")
    def check_configuration(self) -> Self:
        if self.url and (
            self.url.scheme != "https"
            or self.url.username
            or self.url.password
            or self.url.query is not None
            or self.url.fragment is not None
            or not (self.url.path or "").rstrip("/").endswith("/api")
        ):
            raise ValueError("Expected an HTTPS API base ending in /api")
        group = (self.url, self.api_key, self.repository_id)
        if any((*group, self.asset_ids, self.ca_file)) and not all(group):
            raise ValueError("Incomplete Immich configuration")
        if self.api_key and not all(
            32 < ord(c) < 127 for c in self.api_key.get_secret_value()
        ):
            raise ValueError("Invalid API key")
        if self.database.is_dir():
            raise ValueError("Expected a database filename")
        if (self.llm_model or self.llm_api_key) and not self.llm_provider:
            raise ValueError("LLM configuration requires a provider")
        return self

    @classmethod
    def load(cls, env: Mapping[str, str] = os.environ) -> Self:
        names = {
            "url": "IMMICH_URL",
            "api_key": "IMMICH_API_KEY",
            "repository_id": "IMMICH_REPOSITORY_ID",
            "ca_file": "IMMICH_CA_FILE",
            "database": "MEMOIR_DB",
            "log_level": "MEMOIR_LOG_LEVEL",
            "llm_provider": "MEMOIR_LLM_PROVIDER",
            "llm_model": "MEMOIR_LLM_MODEL",
            "llm_api_key": "MEMOIR_LLM_API_KEY",
        }
        values: dict[str, object] = {k: env[v] for k, v in names.items() if env.get(v)}
        if ids := env.get("IMMICH_ASSET_IDS"):
            values["asset_ids"] = [i.strip() for i in ids.split(",")]
        return cls.model_validate(values)
