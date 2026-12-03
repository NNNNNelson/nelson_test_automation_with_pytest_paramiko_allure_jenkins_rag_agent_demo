"""测试结果归因：基于 pytest 失败用例与 traceback 生成总结与修复方向。

设计要点（面试可讲）：
- 归因只依据 pytest 实际产出的 summary 和失败 traceback，Prompt 明确禁止编造不存在的细节；
- 输出结构固定：总体结论 → 失败归类 → 可能根因 → 建议修复/排查步骤 → 是否建议重跑；
- 无 API key 时退回本地规则总结，保证离线也能看到统计结果。
"""
from __future__ import annotations

from openai import OpenAI

from agent.config import Settings
from agent.llm import chat
from agent.runner import TestRunResult

_ANALYZE_SYSTEM_PROMPT = """你是一名资深软件测试工程师，擅长分析 pytest 测试失败并给出可执行的排查建议。

基于下面 pytest 实际跑出的结果做归因，遵守：
1. 只能依据给出的 summary 和失败 traceback 推断，不要编造未出现的接口、数据或环境细节；
2. 输出结构固定：
   - 总体结论：本轮是否通过、通过/失败数量；
   - 失败归类：判断属于 环境/连接、断言不符、测试数据、性能/超时、产品缺陷、测试脚本缺陷 中的哪一类；
   - 可能根因：结合 traceback 关键信息说明；
   - 建议修复方向：给出具体的排查或修复步骤；
   - 是否建议重跑：判断是否可能是 flaky（网络抖动/连接超时），给出理由。
3. 语言简洁、分点列出；如果没有失败用例，直接说明本轮全部通过，无需归因。
"""


def _format_result(result: TestRunResult) -> str:
    summary = result.summary or {}
    lines = [
        f"测试套件: {result.suite}",
        f"pytest 返回码: {result.returncode}",
        f"统计: {summary}",
    ]
    if not result.failures:
        lines.append("失败用例: 无")
        return "\n".join(lines)

    lines.append("失败用例明细:")
    for idx, failure in enumerate(result.failures, start=1):
        lines.append(f"\n[{idx}] {failure.nodeid} (outcome={failure.outcome})")
        if failure.message:
            lines.append(f"报错摘要: {failure.message}")
        if failure.longrepr:
            lines.append(f"traceback:\n{failure.longrepr}")
    return "\n".join(lines)


def _fallback_summary(result: TestRunResult) -> str:
    summary = result.summary or {}
    if not result.failures:
        return f"✅ 套件 {result.suite} 全部通过（统计: {summary}）。"
    body = [f"❌ 套件 {result.suite} 存在 {len(result.failures)} 个失败用例（统计: {summary}）："]
    for failure in result.failures:
        body.append(f"- {failure.nodeid} [{failure.outcome}]: {failure.message}")
    body.append("（未配置 LLM，仅展示本地规则总结；配置 ARK_API_KEY 后可获得根因分析与修复建议）")
    return "\n".join(body)


def analyze(settings: Settings, client: OpenAI | None, result: TestRunResult) -> str:
    """生成结果总结与归因建议。"""
    context = _format_result(result)

    if client is None:
        return _fallback_summary(result)

    messages = [
        {"role": "system", "content": _ANALYZE_SYSTEM_PROMPT},
        {"role": "user", "content": context},
    ]
    try:
        return chat(client, settings.chat_model, messages, temperature=0.2)
    except Exception as exc:
        return f"⚠️ LLM 归因调用失败（{exc}），本地规则总结如下：\n\n{_fallback_summary(result)}"
