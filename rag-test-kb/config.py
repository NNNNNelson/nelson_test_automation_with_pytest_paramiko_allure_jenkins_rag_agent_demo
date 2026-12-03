"""RAG 配置集中读取。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw else default


@dataclass(frozen=True)
class Settings:
    ark_base_url: str
    ark_api_key: str | None
    chat_model: str
    embedding_model: str
    embedding_provider: str
    chunk_size: int
    chunk_overlap: int
    top_k: int
    data_dir: Path
    vectorstore_dir: Path


def load_settings() -> Settings:
    return Settings(
        ark_base_url=os.getenv(
            "ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3"
        ),
        ark_api_key=os.getenv("ARK_API_KEY") or None,
        chat_model=os.getenv("CHAT_MODEL", "doubao-pro-32k"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "doubao-embedding-large"),
        embedding_provider=os.getenv("EMBEDDING_PROVIDER", "ark_multimodal"),
        chunk_size=_int("CHUNK_SIZE", 500),
        chunk_overlap=_int("CHUNK_OVERLAP", 80),
        top_k=_int("TOP_K", 8),
        data_dir=BASE_DIR / "data",
        vectorstore_dir=BASE_DIR / "vectorstore",
    )
