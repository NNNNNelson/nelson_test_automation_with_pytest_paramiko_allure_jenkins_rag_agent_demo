"""自然语言意图识别：把用户对话解析为结构化动作。

设计要点（面试可讲）：
- 动作枚举固定（run_suite / analyze_last / list_suites / chat），不让模型自由发挥；
- LLM 输出结构化 JSON，解析失败或无 API key 时退回关键词规则兜底，保证链路可用；
- 套件取值与 Jenkins TEST_SUITE 对齐：all / smoke / integration / perf。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from openai import OpenAI

from agent.config import Settings
from agent.llm import chat
from agent.runner import VALID_SUITES

RUN_SUITE = "run_suite"
ANALYZE_LAST = "analyze_last"
LIST_SUITES = "list_suites"
CHAT = "chat"

_SYSTEM_PROMPT = """你是测试自动化助手的意图识别模块。根据用户输入判断要执行的动作，只输出一个 JSON 对象，不要多余解释。

可选动作 action：
- run_suite：用户要求执行/跑一轮某类测试。必须给出 suite，取值 all/smoke/integration/perf/demo_fail。
- analyze_last：用户要求分析/总结刚才或上一次的测试结果、失败原因、修复方向。
- list_suites：用户询问有哪些测试套件/可以跑什么测试。
- chat：与测试执行无关的问候、闲聊或一般问题。

套件含义：
- smoke：冒烟测试，主链路可用性；
- integration：集成测试，SSH 命令与 SFTP 文件传输；
- perf：性能基准测试，批量文件传输吞吐与耗时；
- demo_fail：失败归因演示用例，故意断言失败，用于验证 Agent 归因分析；
- all：全部测试。

输出格式：
{"action": "run_suite", "suite": "smoke", "reason": "简短判断理由"}
"""

# 关键词 → 套件（规则兜底）；demo_fail 放最前，避免被 ssh/传输等词抢走
_SUITE_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("demo_fail", "失败演示", "演示失败", "归因演示", "失败样例", "失败用例演示"), "demo_fail"),
    (("smoke", "冒烟", "主链路", "主流程"), "smoke"),
    (("integration", "集成", "传输", "上传", "下载", "sftp", "ssh"), "integration"),
    (("perf", "性能", "压测", "批量", "吞吐", "并发", "耗时", "benchmark"), "perf"),
    (("all", "全部", "全量", "所有测试"), "all"),
]

_ANALYZE_KEYWORDS = ("分析", "总结", "结果", "失败", "原因", "修复", "归因", "刚才", "上一次", "上次")
_LIST_KEYWORDS = ("套件", "有哪些测试", "可以跑什么", "列表", "list")


@dataclass
class Intent:
    action: str
    suite: str | None = None
    reason: str = ""
    source: str = "llm"  # llm / rule


def _extract_json_object(text: str) -> dict | None:
    text = re.sub(r"```(?:json)?", "", text).strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _rule_classify(text: str) -> Intent:
    lower = text.lower()
    if any(k in text for k in _LIST_KEYWORDS):
        return Intent(action=LIST_SUITES, reason="关键词匹配到套件列表", source="rule")
    if any(k in text for k in _ANALYZE_KEYWORDS):
        return Intent(action=ANALYZE_LAST, reason="关键词匹配到结果分析", source="rule")

    for keywords, suite in _SUITE_KEYWORDS:
        if any(k in lower for k in keywords):
            return Intent(action=RUN_SUITE, suite=suite, reason=f"关键词匹配到 {suite}", source="rule")

    return Intent(action=CHAT, reason="未匹配到明确测试动作", source="rule")


def _llm_classify(client: OpenAI, model: str, text: str) -> Intent | None:
    messages = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": text},
    ]
    raw = chat(client, model, messages, temperature=0.0)
    obj = _extract_json_object(raw)
    if not obj:
        return None

    action = obj.get("action")
    if action not in {RUN_SUITE, ANALYZE_LAST, LIST_SUITES, CHAT}:
        return None

    suite = obj.get("suite")
    if action == RUN_SUITE:
        if suite not in VALID_SUITES:
            return None
        return Intent(action=RUN_SUITE, suite=suite, reason=obj.get("reason", ""), source="llm")
    return Intent(action=action, reason=obj.get("reason", ""), source="llm")


def classify(settings: Settings, client: OpenAI | None, text: str) -> Intent:
    """先尝试 LLM 结构化识别，失败/无 key 时退回规则。"""
    if client is not None:
        try:
            intent = _llm_classify(client, settings.chat_model, text)
            if intent is not None:
                return intent
        except Exception as exc:  # 网络/鉴权/解析异常都退回规则
            return Intent(action=_rule_classify(text).action, reason=f"LLM 识别失败({exc})，已用规则兜底", source="rule")
    return _rule_classify(text)
