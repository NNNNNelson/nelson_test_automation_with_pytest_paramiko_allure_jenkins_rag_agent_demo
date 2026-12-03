"""AI Agent 驱动的 pytest 测试调度与结果归因层。

模块划分：
- config:    环境配置集中读取
- llm:       火山方舟（OpenAI 兼容协议）客户端工厂
- runner:    调度 pytest 并采集结构化 JSON 结果
- intent:    自然语言 → 结构化意图（LLM 解析 + 规则兜底）
- analyzer:  基于失败用例与 traceback 做归因总结
- orchestrator: 编排意图识别 → 调度 → 归因 → 会话汇总
- cli:       命令行对话入口
"""
