"""火山方舟多模态向量化模型（doubao-embedding-vision）的 LangChain 兼容 Embeddings。

背景：
- 该账号下纯文本 Embedding 模型未开通/即将下线，可用的 doubao-embedding-vision 是多模态模型，
  走独立的多模态向量化接口 `POST /embeddings/multimodal`，入参为对象数组
  `input: [{"type": "text", "text": "..."}]`，与标准 OpenAI `/embeddings` 的字符串数组不同，
  因此不能直接用 OpenAIEmbeddings，需要自定义适配。
- 该模型支持纯文本输入；返回 data.embedding 稠密向量（默认 2048 维）。

实现 LangChain Embeddings 接口：
- embed_documents：批量文档向量化（逐条调用多模态接口）
- embed_query：查询语句向量化
- 文档与查询使用不同 instructions，贴合知识库语义检索场景。
"""
from __future__ import annotations

import httpx
from langchain_core.embeddings import Embeddings

_DOC_INSTRUCTION = "把测试文档片段向量化，用于在测试知识库中做语义检索匹配。"
_QUERY_INSTRUCTION = "把测试相关的用户问题向量化，用于检索最相关的文档片段。"


class ArkMultimodalEmbeddings(Embeddings):
    def __init__(
        self,
        base_url: str,
        api_key: str | None,
        model: str,
        *,
        timeout: float = 30.0,
        doc_instruction: str = _DOC_INSTRUCTION,
        query_instruction: str = _QUERY_INSTRUCTION,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.doc_instruction = doc_instruction
        self.query_instruction = query_instruction

    def _post(self, text: str, instruction: str) -> list[float]:
        payload: dict = {
            "model": self.model,
            "encoding_format": "float",
            "input": [{"type": "text", "text": text}],
            "instructions": instruction,
        }
        response = httpx.post(
            f"{self.base_url}/embeddings/multimodal",
            json=payload,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        data = response.json()["data"]
        # 兼容 data 为 dict（单条）或 list（多条）两种返回结构
        if isinstance(data, dict):
            return data["embedding"]
        return data[0]["embedding"]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._post(text, self.doc_instruction) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._post(text, self.query_instruction)
