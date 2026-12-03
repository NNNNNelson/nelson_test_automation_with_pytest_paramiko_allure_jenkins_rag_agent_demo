# 面试口述稿：RAG 测试知识库问答 + AI Agent 测试调度助手

> 用途：面试复盘两个 AI 辅助测试 Demo。按 "先讲定位 → 再讲链路 → 逐模块讲设计理由 → 应对追问 → 主动讲不足" 的顺序组织。
> 定位提醒：这两个是
>
> **学习验证型 Demo**
>
> ，用来证明你理解 RAG / Agent 的工程实现和测试自动化结合点；面试时不要说成生产系统，规模、稳定性、多用户场景要如实说明。



***

## 0. 30 秒电梯陈述（先背这段）

" 我自己做了两个 AI 结合测试的小项目。

第一个是 **RAG 测试知识库问答**：把测试工程里的设计文档、性能记录、场景说明、CI/CD 报告喂进本地向量库，用自然语言提问，系统先做语义检索召回最相关的片段，再让大模型只基于这些片段回答，并附来源文件，无依据时拒答，避免幻觉。

第二个是 **AI Agent 测试调度助手**：在我原有的 Python + pytest + Paramiko 自动化框架上加了一层 Agent。用户用自然语言说 ' 跑一下冒烟测试 '' 分析刚才失败的原因 '，Agent 先做意图识别，再用子进程跑对应 pytest 套件，采集 JSON 报告，最后让大模型对失败用例做归因并给修复方向；LLM 不可用时有关键词规则和本地总结兜底。

技术栈是 Python 3.12、pytest、LangChain、Chroma、Paramiko、火山方舟兼容 OpenAI 接口。"



***

## 1. Demo A：RAG 测试知识库问答

### 1.1 一句话定位

把私有测试文档变成可自然语言问答的知识库；**检索负责找证据，大模型负责基于证据组织答案**，两者解耦，答案可回溯到具体文件。

### 1.2 整体链路（口述时画这条线）



```
文档(data/*.md)
  → ingest：加载文档 → 递归切分 chunk → 向量化 → 持久化 Chroma
提问
  → chain.retrieve：向量相似度检索 top_k 个 chunk
  → 拼 Prompt（上下文 + 防幻觉规则）
  → Chat 模型生成答案
  → 返回答案文本 + 来源文件列表
```

### 1.3 逐模块口述（做什么 + 为什么这么设计）

#### config.py — 集中只读配置



* 用 `frozen=True` 的 dataclass 把所有配置收进一个 `Settings`，`load_settings()` 从 `.env` 读环境变量，读不到用代码默认值。

* **为什么这么设计**：配置集中、运行期不可变，避免散落在代码里；换环境只改 `.env`。数值参数（`chunk_size=500`、`chunk_overlap=80`、`top_k=8`）走 `_int` 转换，保证是整型。

* 路径用 `BASE_DIR / "data"` 拼：`BASE_DIR = Path(__file__).resolve().parent`，保证无论从哪个工作目录启动，都能定位到项目下的 `data` 和 `vectorstore`，而不是依赖当前 shell 所在目录。

#### providers.py — 模型工厂



* `build_chat_model`：造 LangChain 的 `ChatOpenAI`，直连方舟 OpenAI 兼容端点，`temperature=0.2`，`timeout=60`。

* `build_embeddings`：按 `embedding_provider` 分支 —— 多模态向量模型走自定义 `ArkMultimodalEmbeddings`，否则走标准 `OpenAIEmbeddings`。

* **为什么用工厂**：业务链路（加载→切分→检索→生成）不关心具体厂商；换厂商只改 `base_url / key / model`，编排代码不动。

#### ark\_multimodal\_embeddings.py — 自定义向量适配



* 继承 LangChain 的 `Embeddings` 抽象基类，实现 `embed_documents` 和 `embed_query` 两个方法，从而能被 Chroma 当作标准 embedding 函数调用。

* 底层用 httpx POST 到多模态向量接口 `/embeddings/multimodal`；入参是对象数组 `[{"type": "text", "text": text}]`，因为该模型是多模态接口，不接受裸字符串。

* 兼容返回结构：响应 `data` 可能是 dict（单条）或 list（多条），两种都取到 `embedding`。

* **面试要点**：继承抽象基类是为了对齐 LangChain 向量接口契约，方法名是框架约定死的，不能自起；不继承就无法插入 Chroma 的检索链路。

#### ingest.py — 文档摄入与建库



* `load_documents`：递归扫描 `data` 下 `.md/.txt/.html/.htm`，用 `TextLoader` 加载，把文件名和路径写进 `metadata`，供答案回溯出处。

* `split_documents`：`RecursiveCharacterTextSplitter`，`chunk_size=500`、`chunk_overlap=80`，分隔符按标题层级（`##`、`###`）→ 段落 → 句子 → 空格递归切。

* `build_vectorstore`：重建前先 `shutil.rmtree` 清空旧向量库，避免脏数据干扰；再 `Chroma.from_documents` 持久化到本地目录。

* `load_vectorstore`：问答时加载已持久化的库；库不存在则提示先跑 `ingest`。

* **两个关键决策**：


  * 重叠 80 字符：相邻 chunk 保留重复窗口，避免一个完整语义被边界切断导致检索不到；设成 0 容易丢跨块语义。

  * 先删旧库：保证增量 / 重复入库不会混入过期内容。

#### chain.py — 检索 + 生成链



* `SYSTEM_PROMPT` 五条规则：只依据 `<context>` 回答、禁止编造数字 / 结论 / 接口；连接类问题要摘出主机、协议、客户端库、凭据来源；引用具体数值；末尾列 "参考来源"；无关问题礼貌拒答。`<context>{context}</context>` 是占位符，检索结果填进去。

* `retrieve`：`similarity_search_with_score` 按 `top_k=8` 召回，封装成 `RetrievedChunk`（content / source / score）。

* `answer`：检索 → 把 chunks 格式化成带 `[来源: 文件]` 的上下文 → 组 system + human 消息 → `llm.invoke` → 返回 `Answer(text, sources)`。

* **防幻觉核心**：模型只看到检索到的片段，Prompt 明确 "上下文没有就回答知识库中未找到相关信息"，不靠模型自带知识硬答。

#### cli.py — 命令行入口



* 三个子命令：`ingest`（建库）、`ask`（单次提问）、`chat`（多轮循环）。

* `ask` 用 `" ".join(sys.argv[2:])` 把命令行参数拼成完整问题，解决问题里带空格被 shell 拆成多个参数的问题。

* `chat` 循环读输入，处理 `EOFError` / `KeyboardInterrupt` 和退出词；来源列表去重排序后展示。

### 1.4 一次提问的完整走查（面试可现场口述）

"用户输入 ' 性能上传下载耗时是多少 '：① 问题先向量化；② Chroma 按余弦相似度召回 top 8 个最相关 chunk；③ 拼成上下文塞进防幻觉 Prompt；④ Chat 模型基于这些片段归纳数值和口径；⑤ 返回答案并列出引用的资料文件；如果库里没有相关内容，就按规则拒答。"

### 1.5 高频追问 Q\&A

**Q1：为什么用向量检索，不直接把所有文档塞给大模型？**

文档总量会超出上下文窗口；直接塞成本高、无关信息干扰大。向量检索只取最相关的前 N 个片段，省 token、降低噪声，且每条答案能追溯到具体来源。

**Q2：**`temperature`**&#x20;为什么取 0.2，改高了会怎样？**

RAG 要求忠实依据材料，低温度抑制自由发挥；改到 1.0 这类高值，模型更容易脱离上下文编造数字和结论，出现幻觉。

**Q3：Chroma 的 score 是越大越相似还是越小越相似？**

这里用的是相似度距离分数，**越小越相似**；`top_k=8` 控制只取距离最小的前 8 条。

**Q4：chunk\_size /overlap 怎么权衡？**

chunk 太大：单块语义杂、检索精度下降；太小：语义不完整、上下文断裂。500/80 是在可读性和召回之间的折中；overlap 用于保住跨块语义。

**Q5：来源引用是怎么实现的？**

入库时文件名写进 `metadata`；检索结果带 `source`；Prompt 要求末尾列参考来源；CLI 层把引用到的文件去重排序展示。

**Q6：这个 RAG 有什么局限？**

当前 `chat` 每轮独立检索，**没有跨轮对话历史**，追问要带全上下文；检索是纯向量相似度，没有重排（rerank）；chunk 策略和 top\_k 是固定值，没做自适应。



***

## 2. Demo B：AI Agent 测试调度助手

### 2.1 一句话定位

在已有 Paramiko/pytest 自动化框架外层加一个对话式调度层：自然语言 → 意图识别 → 跑套件 → 采集结果 → 归因建议；LLM 是增强层，挂了有规则和本地兜底。

### 2.2 整体链路（口述时画这条线）



```
用户一句话
  → orchestrator.handle
      → intent.classify：LLM 结构化识别（失败/无 key 退回关键词规则）→ Intent(action, suite)
      → 按 action 分发：
          run_suite    → runner.run_suite：subprocess 跑 pytest → 解析 JSON 报告 → TestRunResult
                       → 缓存 last_result → analyzer.analyze 归因
          analyze_last → 复用缓存 last_result → analyzer.analyze（不重跑）
          list_suites  → 拼套件说明列表
          chat         → llm.chat 通用问答
```

### 2.3 逐模块口述（做什么 + 为什么这么设计）

#### config.py — 配置



* 字段只有 Chat 相关：`ark_base_url / ark_api_key / chat_model / tests_dir / json_report_dir`；**没有 embedding、top\_k**，因为 Agent 不做向量检索。

* `ROOT_DIR = Path(__file__).resolve().parent.parent` 双层 `.parent`：`config.py` 在 `agent/` 下，要回到项目根才能定位 `tests/` 和报告目录；写成单层 `.parent` 会指向 `agent/tests` 这个不存在的路径。

#### llm.py — 客户端工厂与对话封装



* `build_client`：没配 `ark_api_key` 直接抛 `RuntimeError`；否则用 OpenAI SDK 直连方舟兼容端点，`timeout=60`。

* `chat`：单轮对话封装，默认 `temperature=0.2`，返回 `choices[0].message.content or ""`。

* **为什么先判空 key**：把错误前置，避免拿着空 key 进 SDK 才报一个含义不清的底层错；`or ""` 防 `content` 为 `None`，去掉后上层字符串拼接可能遇到 `None`。

* **选型说明**：Agent 层直接用 OpenAI SDK，链路短、依赖少、好调试；不像 RAG 走 LangChain 抽象，因为这里没有检索 / 向量需求。

#### runner.py — pytest 调度与结构化采集



* `VALID_SUITES = {all, smoke, integration, perf, demo_fail}`，与 Jenkinsfile 的 `TEST_SUITE` 对齐；`FAILURE_OUTCOMES = {failed, error, broken}` 用来挑失败用例。

* `Failure`（nodeid /outcome/message /longrepr）和 `TestRunResult`（suite /returncode/summary /failures/stdout /report\_path）两个数据类；`is_success` 属性 = 返回码 0 且无失败。

* `_build_command`：`sys.executable -m pytest <tests_dir>`，非 all 套件加 `-m <suite>`，`--json-report` 输出带时间戳的 JSON 报告，`-q` 静默。

* `subprocess.run` 起子进程跑 pytest，采集 stdout/stderr 和返回码。

* `_parse_report`：读 JSON，遍历 `tests`，挑出失败 outcome；`longrepr` 先取顶层，取不到再从 `call.longrepr` 第二层取；`_normalize_longrepr` 截断到 1500 字符，控制喂给 LLM 的上下文长度。

* **关键设计（必答）**：


  * **为什么用 subprocess 而不是进程内&#x20;**`pytest.main`：一是**隔离**—— 测试崩了（断言、连接异常）不会拖垮主 Agent 进程；二是**和 CI 执行方式一致**，复现 Jenkins 上的真实调用；三是退出码和报告干净，便于结构化采集。

  * **为什么用 JSON 报告而不是解析控制台文本**：`pytest-json-report` 给出稳定字段（nodeid /outcome/longrepr /summary）；控制台输出格式易变、不易解析；Allure/HTML 报告保留不动，互不影响。

  * **第二层取 longrepr 的原因**：pytest-json-report 里失败信息有时挂在用例顶层 `longrepr`，有时挂在 `call` 下；只取顶层会漏掉后者的 traceback。

#### intent.py — 自然语言意图识别



* 四个动作枚举：`run_suite / analyze_last / list_suites / chat`；`Intent(action, suite, reason, source)`，`source` 标记来自 `llm` 还是 `rule`。

* **LLM 路径**：system Prompt 固定可选动作和套件含义，要求只输出一个 JSON；`_extract_json_object` 去掉 markdown 代码块、正则抠出 `{...}` 再 `json.loads`；`_llm_classify` 校验 action 必须在枚举内、`run_suite` 的 suite 必须在 `VALID_SUITES` 内，否则返回 `None`。

* **规则兜底**：`_rule_classify` 按关键词匹配 —— 列表词、分析词、套件关键词（demo\_fail 置首，避免被 ssh / 传输等词抢走），都不匹配归为 `chat`。

* `classify`：有 client 先走 LLM；LLM 抛异常、解析失败、无 key，一律退回规则。

* **为什么双层 + 枚举校验**：LLM 理解自然语言灵活，但可能返回枚举外的套件名（比如 `unit`）；不校验的话后面调度时会报未知套件。枚举校验把模型输出约束回合法集合；规则兜底保证无 key / 模型异常时链路仍可用。

* 意图识别 `temperature=0.0`：分类任务要稳定，不要随机性。

#### analyzer.py — 失败归因



* `_ANALYZE_SYSTEM_PROMPT` 固定五段结构：总体结论 → 失败归类（环境 / 连接、断言不符、测试数据、性能超时、产品缺陷、脚本缺陷）→ 可能根因 → 建议修复方向 → 是否建议重跑（判断是否 flaky）；并约束只能依据给定 summary 和 traceback，禁止编造。

* `_format_result`：把套件、返回码、统计、失败明细（nodeid /outcome/ 摘要 /traceback）拼成上下文；全绿直接写 "失败用例：无"，不再拼明细。

* `_fallback_summary`：本地规则总结，无 LLM 时也能展示通过 / 失败统计和失败清单。

* `analyze`：client 为 `None` 直接走兜底；有 client 调 LLM，`try/except` 失败时返回 "⚠️ 提示 + 本地兜底总结"。

* **设计要点**：LLM 是增强层，挂了退回基础能力；用户仍能拿到确定的统计和失败清单自行排查，同时 `⚠️` 明确告知降级状态，不掩盖。

#### orchestrator.py — 总控编排



* `__init__`：存配置；`_build_client` 捕获 `RuntimeError` 返回 `None`；`last_result` 缓存最近一次 `TestRunResult`。

* `handle`：先 `classify` 得到 Intent，按 action 分发到四个私有方法。

* `_run_suite`：跑套件 → 存入 `last_result` → `_format_run` 生成执行摘要 → `analyzer.analyze` 归因 → 两段拼接返回。

* `_analyze_last`：缓存为空给引导提示；有结果直接对缓存归因，**不重跑 pytest**。

* `_list_suites` / `_general_chat`：拼套件文案；闲聊在 client 为 `None` 时提示只能做调度和本地总结，否则走 `chat`。

* **会话缓存的价值**：支持 "刚才失败什么原因" 这类追问，复用上次结果，省去重复跑测试的时间和文件传输副作用，且分析的就是当时那一次结果。

#### cli.py — 对话入口



* `main`：读配置 → 构造 Orchestrator → `while True` 循环 `input` → `agent.handle` → 打印回复。

* 退出词集合；`EOFError`（输入流结束 / Ctrl+D / 管道喂数据读完）和 `KeyboardInterrupt`（Ctrl+C）都走优雅退出。

* **入口形态对比 RAG**：RAG 是命令式工具，动作离散明确，用子命令分发；Agent 是对话式助手，意图运行时才识别，所以整个入口是单循环对话。

### 2.4 一次对话的完整走查

" 用户说 ' 帮我跑一下集成测试，看看上传下载有没有问题 '：① `classify` 先让 LLM 判，输出 `action=run_suite, suite=integration`，枚举校验通过；② `runner` 用子进程跑 `pytest -m integration --json-report`；③ 解析 JSON 得到通过 / 失败统计和失败 traceback，存进 `last_result`；④ `analyzer` 把结果上下文交给 LLM，按五段结构归因；⑤ 返回执行摘要 + 归因建议。如果用户接着说 ' 刚才失败什么原因 '，`analyze_last` 直接复用缓存再归因，不重跑。"

### 2.5 高频追问 Q\&A

**Q1：意图识别为什么 LLM + 规则两层？**

LLM 理解口语化表达灵活；但模型可能超时、鉴权失败、解析不出 JSON、或没配 key。规则兜底保证这些情况下基本动作（跑套件、分析、列套件、闲聊）仍能识别。枚举校验防止模型返回未知套件导致调度报错。

**Q2：为什么归因前要把 traceback 截断到 1500 字符？**

控制单次喂给 LLM 的上下文长度和成本；超长 traceback 多数是重复栈帧，保留关键报错行即可。

**Q3：Agent 怎么判断一轮测试成功还是失败？**

`is_success`：pytest 返回码为 0 **且** 失败列表为空；只看返回码不够，也要看有没有 failed/error/broken 用例。

**Q4：归因依据什么，会不会让模型瞎编？**

只喂 pytest 实际产出的 summary 和失败 traceback；Prompt 明确禁止编造未出现的接口、数据、环境细节。

**Q5：LLM 挂了系统会崩吗？**

不会。`client=None` 或调用异常时，意图退回关键词规则，归因退回本地规则总结，调度和统计结果照常返回，只是少了 LLM 的根因分析。

**Q6：测试套件和 CI 是什么关系？**

套件 marker（smoke/integration/perf）与 Jenkinsfile 的 `TEST_SUITE` 参数对齐，CI 上按套件选择执行；`demo_fail` 是单独的归因演示样例，不挂常规三套件，保证常规套件保持全绿。

**Q7：这个 Agent 有什么局限？**



* 归因目前只吃 JSON summary + 失败 traceback，**perf 的耗时 / P95 / 吞吐等性能指标没有进归因上下文**；

* 失败归因目前只有 `demo_fail` 一个样例覆盖；

* 报告里 deselected 用例数偶有口径偏差，是 LLM 转述 summary 字段所致，不影响通过 / 失败结论；

* 意图规则是关键词匹配，表达很绕时可能误判到 `chat`；

* 没有多轮上下文记忆，`last_result` 只缓存最近一次结果。



***

## 3. 两个项目的共性设计（可主动总结）



1. **配置集中只读**：都用 dataclass 从 `.env` 读配置，默认值兜底，业务代码不散落硬编码。

2. **工厂模式造模型 / 客户端**：业务编排与厂商解耦，换端点 / 模型只改配置。

3. **分层降级兜底**：RAG 靠 Prompt 约束无依据拒答；Agent 在意图、归因、对话三处都有 LLM → 规则 / 本地的降级路径，LLM 不可用不影响基本功能。

4. **防幻觉**：都要求模型只依据给定材料（检索片段 /pytest 结果）作答，禁止编造。

5. **结构化优先**：Agent 用 JSON 报告采集结果，不靠解析控制台文本；RAG 用 metadata 保留来源。

6. **低 temperature**：生成 / 分类场景压低温度，结论更稳定、可复现。

## 4. 主动讲不足 + 改进方向（被问 "还能怎么优化" 时用）



| 现状不足             | 改进方向（口述）                                              |
| ---------------- | ----------------------------------------------------- |
| RAG 对话无跨轮历史      | 维护多轮消息历史，追问时带上上文；必要时做问题改写（query rewrite）再检索           |
| 纯向量检索，无重排        | 检索后加一层 rerank 模型对 top\_k 重排，提升精度；可混合关键词检索（BM25）+ 向量检索 |
| chunk /top\_k 固定 | 按文档类型调参，或做自适应切片；评估召回率、答案准确率                           |
| Agent 归因未纳入性能指标  | 把 perf 的耗时、P95、吞吐、成功率结构化进归因上下文                        |
| 失败归因样例单一         | 补充连接类、数据类、超时类多种失败样例，验证归因覆盖度                           |
| 意图规则靠关键词         | 可引入更细的意图槽位校验，或把历史对话纳入识别；规则与 LLM 结果做置信度取舍              |
| 缓存只存最近一次结果       | 可保留多轮结果列表，支持 "分析上上个失败用例"                              |
| 未做评测闭环           | 可建一套问答 / 归因评测集，用 LangSmith 之类跑通过率、幻觉率、归因准确率，持续回归      |

## 5. 面试表达注意事项



* **先链路后细节**：被问项目，先讲清整体数据流，再按模块展开设计理由；不要一上来扎进某个函数。

* **如实定位**：Demo 是学习验证项目，单用户、本地跑通；不要承诺生产级的并发、持久化、权限控制。

* **讲清取舍**：每个设计都讲 "为什么这么选、备选是什么、代价是什么"，比只列用了什么技术更能体现理解。

* **不会的别硬编**：遇到框架内部细节答不上，可说 "这块我目前理解到 X 层，深入实现还需要再看源码"，比临场编造安全。

* **结合测试本职**：把两个 Demo 落回测试价值 ——RAG 沉淀测试知识、减少重复答疑；Agent 降低跑测试和初判失败的门槛，让人聚焦真正需要排查的问题。