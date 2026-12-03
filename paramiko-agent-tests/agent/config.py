"""环境配置集中读取，业务代码不直接散落 os.getenv。

火山方舟（字节豆包）提供 OpenAI 兼容协议：base_url 固定为
https://ark.cn-beijing.volces.com/api/v3，chat 模型填接入点 ID（ep-xxx）
或模型名，在 .env 中配置，不硬编码。
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    ark_base_url: str
    ark_api_key: str | None
    chat_model: str
    tests_dir: Path
    json_report_dir: Path


def load_settings() -> Settings:
    return Settings(
        ark_base_url=os.getenv("ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3"),
        ark_api_key=os.getenv("ARK_API_KEY") or None,
        chat_model=os.getenv("CHAT_MODEL", "doubao-pro-32k"),
        tests_dir=ROOT_DIR / "tests",
        json_report_dir=ROOT_DIR / "reports" / "json",
    )
