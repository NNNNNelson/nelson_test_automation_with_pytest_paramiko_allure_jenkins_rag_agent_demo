"""调度 pytest 并采集结构化测试结果。

设计要点（面试可讲）：
- 通过 subprocess 以当前解释器跑 pytest，与 Jenkins CI 调用方式一致，便于复现；
- 用 pytest-json-report 插件输出 JSON，结构化拿到 passed/failed/skipped 与失败 traceback，
  比解析控制台文本或 Allure HTML 更稳定；
- 失败用例单独抽取 nodeid / outcome / 报错摘要，供 LLM 归因使用；
- 现有 Allure / pytest-html 报告体系保留，互不影响。
"""
from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from agent.config import Settings

# 与 Jenkinsfile 参数 TEST_SUITE 保持一致；demo_fail 为失败归因演示用例
VALID_SUITES = {"all", "smoke", "integration", "perf", "demo_fail"}
FAILURE_OUTCOMES = {"failed", "error", "broken"}

# traceback 摘要截断长度，避免单次喂给 LLM 的上下文过长
_MAX_LONGREPR = 1500


@dataclass
class Failure:
    nodeid: str
    outcome: str
    message: str
    longrepr: str


@dataclass
class TestRunResult:
    suite: str
    returncode: int
    summary: dict
    failures: list[Failure] = field(default_factory=list)
    stdout: str = ""
    report_path: Path | None = None

    @property
    def is_success(self) -> bool:
        return self.returncode == 0 and not self.failures


def _normalize_longrepr(raw) -> str:
    if raw is None:
        return ""
    if isinstance(raw, list):
        raw = "\n".join(str(line) for line in raw)
    text = str(raw).strip()
    return text[:_MAX_LONGREPR] + ("\n…[截断]" if len(text) > _MAX_LONGREPR else "")


def _build_command(settings: Settings, suite: str) -> tuple[list[str], Path]:
    """构造 pytest 命令，并返回本次运行将写入的 JSON 报告精确路径。"""
    report_path = settings.json_report_dir / f"report_{suite}_{datetime.now():%Y%m%d_%H%M%S}.json"
    cmd = [sys.executable, "-m", "pytest", str(settings.tests_dir)]
    if suite != "all":
        cmd += ["-m", suite]
    cmd += [
        "--json-report",
        f"--json-report-file={report_path}",
        "-q",
    ]
    return cmd, report_path


def _parse_report(report_path: Path, suite: str, returncode: int, stdout: str) -> TestRunResult:
    if not report_path.exists():
        return TestRunResult(
            suite=suite,
            returncode=returncode,
            summary={},
            stdout=stdout,
            report_path=None,
        )

    data = json.loads(report_path.read_text(encoding="utf-8"))
    summary = data.get("summary", {}) or {}
    failures: list[Failure] = []

    for case in data.get("tests", []) or []:
        outcome = case.get("outcome", "")
        if outcome not in FAILURE_OUTCOMES:
            continue
        longrepr = case.get("longrepr")
        if longrepr is None and isinstance(case.get("call"), dict):
            longrepr = case["call"].get("longrepr")
        normalized = _normalize_longrepr(longrepr)
        message_lines = [line for line in normalized.splitlines() if line.strip()]
        failures.append(
            Failure(
                nodeid=case.get("nodeid", "unknown"),
                outcome=outcome,
                message=message_lines[0] if message_lines else "",
                longrepr=normalized,
            )
        )

    return TestRunResult(
        suite=suite,
        returncode=returncode,
        summary=summary,
        failures=failures,
        stdout=stdout,
        report_path=report_path,
    )


def run_suite(settings: Settings, suite: str) -> TestRunResult:
    """执行指定测试套件，返回结构化结果。"""
    if suite not in VALID_SUITES:
        raise ValueError(f"未知套件 {suite!r}，可选：{sorted(VALID_SUITES)}")

    settings.json_report_dir.mkdir(parents=True, exist_ok=True)

    command, report_path = _build_command(settings, suite)
    completed = subprocess.run(
        command,
        cwd=settings.json_report_dir.parent.parent,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    stdout = (completed.stdout or "") + (completed.stderr or "")

    return _parse_report(report_path, suite, completed.returncode, stdout)
