"""文档摄入：加载测试文档 → 切分 → 向量化 → 持久化 Chroma 向量库。

关键决策：
- RecursiveCharacterTextSplitter 按标题/段落/句子递归切分，chunk_size 500、overlap 80，
  重叠窗口避免跨块上下文被截断；
- 来源文件名写入 metadata，回答可回溯出处；
- 重建时先清空向量库，避免脏数据干扰检索。
"""
from __future__ import annotations

import shutil
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.document_loaders import TextLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import Settings
from src.providers import build_embeddings

SUPPORTED_SUFFIXES = {".md", ".txt", ".html", ".htm"}


def load_documents(data_dir: Path) -> list[Document]:
    documents: list[Document] = []
    for path in sorted(data_dir.rglob("*")):
        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
            continue
        docs = TextLoader(str(path), encoding="utf-8").load()
        for doc in docs:
            doc.metadata["source"] = path.name
            doc.metadata["source_path"] = str(path)
        documents.extend(docs)
    if not documents:
        raise FileNotFoundError(f"在 {data_dir} 下未找到可摄入文档")
    return documents


def split_documents(documents: list[Document], settings: Settings) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n## ", "\n### ", "\n", "。", "；", " ", ""],
    )
    return splitter.split_documents(documents)


def build_vectorstore(settings: Settings, *, rebuild: bool = True) -> Chroma:
    if rebuild and settings.vectorstore_dir.exists():
        shutil.rmtree(settings.vectorstore_dir)
    settings.vectorstore_dir.mkdir(parents=True, exist_ok=True)

    documents = load_documents(settings.data_dir)
    chunks = split_documents(documents, settings)
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=build_embeddings(settings),
        persist_directory=str(settings.vectorstore_dir),
    )
    print(f"[ingest] 文档 {len(documents)} 份，切分 chunk {len(chunks)} 个 → {settings.vectorstore_dir}")
    return vectorstore


def load_vectorstore(settings: Settings) -> Chroma:
    if not settings.vectorstore_dir.exists():
        raise FileNotFoundError("向量库不存在，请先执行：python cli.py ingest")
    return Chroma(
        persist_directory=str(settings.vectorstore_dir),
        embedding_function=build_embeddings(settings),
    )
