"""RAG 问答链：检索相关 chunk → 拼 Prompt → LLM 生成带出处的答案。

防幻觉设计：
- Prompt 强制只依据给定上下文作答，资料不足直接说明，禁止编造数字/结论；
- 答案附检索到的来源文件，便于人工核对；
- top_k 由配置控制，平衡召回覆盖与噪声。
"""
from __future__ import annotations

from dataclasses import dataclass

from config import Settings
from src.ingest import load_vectorstore
from src.providers import build_chat_model

SYSTEM_PROMPT = """你是一名软件测试知识库助手，服务对象是测试工程师。

回答规则：
1. 只能依据下面 <context> 中的资料回答，禁止凭常识编造数字、结论或接口。请充分利用上下文中的所有相关片段进行归纳；只有当上下文中确实没有任何与问题相关的内容时，才回答“知识库中未找到相关信息”。
2. 连接/接入类问题：必须从上下文摘出具体的被测主机/系统、协议、客户端库及版本、连接类名（如 SSHClient/SFTPClient）、凭据来源，逐项列出，不得只给“基于 SSH 体系”这类泛化描述；上下文出现什么就写什么。
3. 尽量引用资料中的具体数值、结论和缺陷号；涉及性能数据时保留并发、响应时间、吞吐、批次等口径。
4. 回答末尾用“参考来源”列出引用到的资料文件名。
5. 问题与测试工作无关时，礼貌说明你只回答测试知识库相关问题。

<context>
{context}
</context>
"""


@dataclass
class RetrievedChunk:
    content: str
    source: str
    score: float | None = None


@dataclass
class Answer:
    text: str
    sources: list[RetrievedChunk]


class RagChain:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.vectorstore = load_vectorstore(settings)
        self.llm = build_chat_model(settings)

    def retrieve(self, question: str) -> list[RetrievedChunk]:
        pairs = self.vectorstore.similarity_search_with_score(question, k=self.settings.top_k)
        return [
            RetrievedChunk(
                content=doc.page_content,
                source=doc.metadata.get("source", "unknown"),
                score=float(score),
            )
            for doc, score in pairs
        ]

    @staticmethod
    def _format_context(chunks: list[RetrievedChunk]) -> str:
        if not chunks:
            return "（无相关资料）"
        return "\n\n".join(f"[来源: {c.source}]\n{c.content}" for c in chunks)

    def answer(self, question: str) -> Answer:
        chunks = self.retrieve(question)
        messages = [
            ("system", SYSTEM_PROMPT.format(context=self._format_context(chunks))),
            ("human", question),
        ]
        response = self.llm.invoke(messages)
        return Answer(text=response.content, sources=chunks)
