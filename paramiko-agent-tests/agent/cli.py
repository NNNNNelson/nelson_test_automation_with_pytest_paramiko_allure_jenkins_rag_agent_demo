"""AI Agent 测试调度助手命令行入口。

运行：
    python -m agent.cli

示例对话：
    跑一下冒烟测试
    帮我跑集成测试，看看文件上传下载有没有问题
    做一轮性能压测
    分析一下刚才的测试结果，失败的可能是什么原因
    有哪些测试套件可以跑
"""
from __future__ import annotations

from agent.config import load_settings
from agent.orchestrator import Orchestrator

EXIT_WORDS = {"exit", "quit", "退出", "q"}


def main() -> None:
    settings = load_settings()
    agent = Orchestrator(settings)

    print("🤖 AI Agent 测试调度助手（输入 exit 退出）")
    print("可以说：跑冒烟/集成/性能测试、分析刚才结果、列出可用套件\n")

    while True:
        try:
            text = input("你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见")
            break
        if text.lower() in EXIT_WORDS:
            print("再见")
            break
        if not text:
            continue
        reply = agent.handle(text)
        print(f"\n助手: {reply}\n")


if __name__ == "__main__":
    main()
