"""编排器：对话入口的总控，串联意图识别 → 调度 pytest → 结果归因。

会话内缓存最近一次 TestRunResult，支持“分析刚才的结果”这类追问。
"""
from __future__ import annotations

from agent import analyzer
from agent.config import Settings
from agent.intent import (
    ANALYZE_LAST,
    LIST_SUITES,
    RUN_SUITE,
    Intent,
    classify,
)
from agent.llm import build_client, chat
from agent.runner import TestRunResult, run_suite

_SUITE_DESCRIPTIONS = {
    "smoke": "冒烟测试 — 主链路可用性（SSH 命令执行）",
    "integration": "集成测试 — SSH 命令 + SFTP 文件上传/下载与 MD5 校验",
    "perf": "性能基准 — 批量文件传输吞吐、平均/P95 耗时与成功率",
    "demo_fail": "失败归因演示 — 故意断言失败的样例，用于验证 Agent 归因分析",
    "all": "全部测试套件",
}


class Orchestrator:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = self._build_client()
        self.last_result: TestRunResult | None = None

    def _build_client(self):
        try:
            return build_client(self.settings)
        except RuntimeError:
            return None

    def handle(self, text: str) -> str:
        intent = classify(self.settings, self.client, text)
        if intent.action == RUN_SUITE:
            return self._run_suite(intent.suite)
        if intent.action == ANALYZE_LAST:
            return self._analyze_last()
        if intent.action == LIST_SUITES:
            return self._list_suites()
        return self._general_chat(text)

    # ---- 动作实现 ----

    def _run_suite(self, suite: str) -> str:
        result = run_suite(self.settings, suite)
        self.last_result = result
        run_summary = self._format_run(result)
        analysis = analyzer.analyze(self.settings, self.client, result)
        return f"{run_summary}\n\n--- 结果归因 ---\n{analysis}"

    def _analyze_last(self) -> str:
        if self.last_result is None:
            return "还没有可分析的测试结果，请先让我跑一轮测试（例如：跑一下冒烟测试）。"
        return analyzer.analyze(self.settings, self.client, self.last_result)

    def _list_suites(self) -> str:
        lines = ["可选测试套件："]
        for key, desc in _SUITE_DESCRIPTIONS.items():
            lines.append(f"- {key}: {desc}")
        return "\n".join(lines)

    def _general_chat(self, text: str) -> str:
        if self.client is None:
            return "未配置 LLM（ARK_API_KEY），我只能执行测试调度与本地结果总结。配置 key 后可进行一般问答。"
        messages = [
            {"role": "system", "content": "你是测试自动化助手，简洁回答与测试、本次工程相关的问题。"},
            {"role": "user", "content": text},
        ]
        return chat(self.client, self.settings.chat_model, messages)

    # ---- 格式化 ----

    @staticmethod
    def _format_run(result: TestRunResult) -> str:
        summary = result.summary or {}
        total = summary.get("total", "?")
        passed = summary.get("passed", 0)
        failed = summary.get("failed", 0)
        skipped = summary.get("skipped", 0)
        error = summary.get("error", 0)
        header = (
            f"执行完成：套件={result.suite}，返回码={result.returncode}\n"
            f"总计={total}，通过={passed}，失败={failed}，错误={error}，跳过={skipped}"
        )
        if not result.failures:
            return f"✅ {header}"
        body = [f"❌ {header}", "失败用例："]
        for failure in result.failures:
            body.append(f"- {failure.nodeid} [{failure.outcome}]: {failure.message}")
        return "\n".join(body)
