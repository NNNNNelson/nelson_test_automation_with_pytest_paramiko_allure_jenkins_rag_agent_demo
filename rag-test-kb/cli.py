"""RAG 测试知识库命令行入口。

用法：
    python cli.py ingest              # 摄入 data/ 文档，构建向量库
    python cli.py ask "性能测试 2000 文件的验收标准是什么"
    python cli.py chat                # 交互式问答
"""

from __future__ import annotations

import sys

from config import load_settings
from src.chain import RagChain
from src.ingest import build_vectorstore


def _check_api_key(settings) -> None:
    if not settings.ark_api_key:
        print(
            "[提示] 尚未配置 ARK_API_KEY：摄入/检索可离线准备，生成答案需要在 .env 填入 API key。"
        )


def cmd_ingest() -> None:
    build_vectorstore(load_settings(), rebuild=True)


def cmd_ask(question: str) -> None:
    settings = load_settings()
    _check_api_key(settings)
    chain = RagChain(settings)
    result = chain.answer(question)
    print("\n=== 回答 ===")
    print(result.text)
    print("\n=== 参考来源 ===")
    for source in sorted({c.source for c in result.sources}):
        print(f"- {source}")


def cmd_chat() -> None:
    settings = load_settings()
    _check_api_key(settings)
    chain = RagChain(settings)
    print("进入测试知识库问答（输入 exit / quit 退出）")
    while True:
        try:
            question = input("\n你: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in {"exit", "quit", "退出"}:
            break
        if not question:
            continue
        result = chain.answer(question)
        print(f"\n助手: {result.text}")
        sources = {c.source for c in result.sources}
        if sources:
            print(f"参考来源: {', '.join(sources)}")


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        return
    command = sys.argv[1]
    if command == "ingest":
        cmd_ingest()
    elif command == "ask":
        if len(sys.argv) < 3:
            print('用法: python cli.py ask "你的问题"')
            sys.exit(1)
        cmd_ask(" ".join(sys.argv[2:]))
    elif command == "chat":
        cmd_chat()
    else:
        print(f"未知命令: {command}\n{__doc__}")


if __name__ == "__main__":
    main()
