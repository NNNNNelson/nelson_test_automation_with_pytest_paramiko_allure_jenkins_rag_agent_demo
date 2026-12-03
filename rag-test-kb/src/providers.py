"""LLM / Embedding 工厂：基于 LangChain 对接火山方舟 OpenAI 兼容端点。

换厂商只改 base_url / key / model，业务链路（加载→切分→检索→生成）不变。
"""
from __future__ import annotations

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from config import Settings
from src.ark_multimodal_embeddings import ArkMultimodalEmbeddings


def build_chat_model(settings: Settings) -> BaseChatModel:
    return ChatOpenAI(
        model=settings.chat_model,
        base_url=settings.ark_base_url,
        api_key=settings.ark_api_key,
        temperature=0.2,
        timeout=60,
    )


def build_embeddings(settings: Settings) -> Embeddings:
    # 多模态向量化模型（doubao-embedding-vision）走独立 /embeddings/multimodal 接口
    if settings.embedding_provider == "ark_multimodal":
        return ArkMultimodalEmbeddings(
            base_url=settings.ark_base_url,
            api_key=settings.ark_api_key,
            model=settings.embedding_model,
        )
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        base_url=settings.ark_base_url,
        api_key=settings.ark_api_key,
        check_embedding_ctx_length=False,
    )
