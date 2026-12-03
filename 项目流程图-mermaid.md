# 两个项目流程图（Mermaid 版）

> 用法：把对应代码块贴到支持 Mermaid 的编辑器（VS Code 装 Mermaid 插件、Typora、Obsidian、飞书文档等）即可渲染；节点文字已用引号包裹，避免括号/斜杠解析异常。

---

## 一、RAG 测试知识库问答

```mermaid
flowchart TD
    %% ===== 阶段一：入库（离线一次性） =====
    A["入口 cli.py ingest"] --> B["config.load_settings<br/>chunk_size=500 / overlap=80 / top_k=8"]
    B --> C["load_documents<br/>TextLoader 加载 .md/.txt/.html<br/>metadata 写 source / source_path"]
    C --> D["split_documents<br/>RecursiveCharacterTextSplitter 500/80"]
    D --> E{"build_embeddings 工厂分支"}
    E -->|"ark_multimodal"| F["ArkMultimodalEmbeddings<br/>调 /embeddings/multimodal"]
    E -->|"其他"| G["OpenAIEmbeddings"]
    F --> H["Chroma.from_documents<br/>先 rmtree 清空旧库, 持久化落盘"]
    G --> H
    H --> I[("本地向量库 vectorstore/")]

    %% ===== 阶段二：问答（每次提问） =====
    J["入口 提问 ask / chat"] --> K["RagChain 初始化<br/>load_vectorstore + build_chat_model temp=0.2"]
    K --> L["retrieve<br/>similarity_search_with_score k=8<br/>分数越小越相似"]
    L --> M["_format_context<br/>[来源: 文件] + 文本"]
    M --> N["防幻觉 SYSTEM_PROMPT<br/>只依据上下文, 无依据拒答"]
    N --> O["llm.invoke 基于上下文生成"]
    O --> P(["返回 Answer: 答案 + 参考来源"])

    %% ===== 共用模块标注 =====
    B -.->|"共用 config.py"| K
    E -.->|"共用 providers.py 工厂"| L
```

### 口述走线（背这条顺序）

入库：入口 → 配置 → 加载文档 → 切分 chunk → Embedding 工厂 → Chroma 建库 → 本地向量库。
问答：提问 → 加载库与 Chat 模型 → 检索 top8 → 拼上下文 → 防幻觉 Prompt → 模型生成 → 答案 + 来源。

---

## 二、AI Agent 测试调度助手

```mermaid
flowchart TD
    %% ===== 主干 =====
    A["cli.py main 对话循环"] --> B["Orchestrator.handle<br/>缓存 last_result"]
    B --> C{"classify 意图识别"}
    C -->|"有 client"| D["LLM 结构化 JSON<br/>枚举校验 action / suite, temp=0.0"]
    C -->|"无 key / 异常 / 解析失败"| E["规则关键词兜底"]
    D --> F["Intent(action, suite)"]
    E --> F
    F --> G{"action 分发"}

    %% ===== 支路 1：跑套件 =====
    G -->|"run_suite"| H["套件枚举校验<br/>all/smoke/integration/perf/demo_fail"]
    H --> I["subprocess 跑 pytest<br/>-m suite --json-report -q"]
    I --> J["解析 JSON 报告<br/>longrepr 两层兜底, 截断 1500 字符"]
    J --> K["存 last_result + 执行摘要"]
    K --> L["analyzer.analyze 归因"]

    %% ===== 支路 2：分析上次 =====
    G -->|"analyze_last"| M{"缓存为空?"}
    M -->|"是"| N["返回引导提示: 先跑一轮测试"]
    M -->|"否"| L

    %% ===== 支路 3：列套件 =====
    G -->|"list_suites"| O["拼套件说明列表"]

    %% ===== 支路 4：闲聊 =====
    G -->|"chat"| P{"client 为 None?"}
    P -->|"是"| Q["提示: 仅可调度 / 本地总结"]
    P -->|"否"| R["llm.chat 通用问答"]

    %% ===== 共用归因层 =====
    L --> S["LLM 五段归因: 结论/归类/根因/修复/是否重跑"]
    L --> T["本地规则兜底: 统计 + 失败清单"]
```

### 口述走线（背这条顺序）

主干：对话循环 → 编排器 → 意图识别（LLM 校验 / 规则兜底）→ Intent → 四路分发。
run_suite：枚举校验 → 子进程 pytest → 解析 JSON → 存缓存摘要 → 归因；analyze_last 复用缓存不重跑；list_suites 列说明；chat 通用问答。归因层 LLM 五段结构，挂了退回本地规则总结。

---

## 三、关键节点对照（被追问时定位到文件）

| 模块 | RAG 文件 | Agent 文件 |
|---|---|---|
| 配置 | config.py | agent/config.py |
| 模型/客户端工厂 | src/providers.py | agent/llm.py |
| 数据采集/建库 | src/ingest.py | agent/runner.py |
| 检索/归因链 | src/chain.py | agent/analyzer.py |
| 意图/编排 | — | agent/intent.py、agent/orchestrator.py |
| 入口 | cli.py | agent/cli.py |
