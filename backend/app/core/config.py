from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "NotebookLM Web MVP"
    data_dir: Path = Path("data")
    openai_api_key: str = ""
    openai_base_url: str = ""
    chat_model: str = ""
    local_embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    local_embedding_local_files_only: bool = True
    max_prompt_tokens: int = 18000

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def database_path(self) -> Path:
        return self.data_dir / "app.db"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def parsed_dir(self) -> Path:
        return self.data_dir / "parsed"

    @property
    def faiss_dir(self) -> Path:
        return self.data_dir / "faiss"


@lru_cache
def get_settings() -> Settings:
    return Settings()
