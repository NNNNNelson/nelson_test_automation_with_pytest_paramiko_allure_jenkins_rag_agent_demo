"""大模型客户端工厂与对话封装。

选型说明（面试可讲）：
- Agent 层直接用 OpenAI SDK 直连火山方舟兼容端点，链路短、依赖少、便于调试；
- 客户端按 Settings 构造，换厂商只改 base_url / key / model，不改业务编排；
- 对话场景压低 temperature，让意图判断和归因结论更稳定。
"""
from __future__ import annotations

from openai import OpenAI

from agent.config import Settings


def build_client(settings: Settings) -> OpenAI:
    if not settings.ark_api_key:
        raise RuntimeError("ARK_API_KEY 未配置：请复制 .env.example 为 .env 并填入火山方舟 API key")
    return OpenAI(
        base_url=settings.ark_base_url,
        api_key=settings.ark_api_key,
        timeout=60,
    )


def chat(client: OpenAI, model: str, messages: list[dict], *, temperature: float = 0.2) -> str:
    """单轮对话，返回文本内容。"""
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
    )
    return response.choices[0].message.content or ""
