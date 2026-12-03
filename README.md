# 自动化测试实践：基础框架 + RAG 知识库 + AI Agent 调度归因

本仓库围绕 Python 自动化测试组织为三个层次：一套完整的基础自动化测试工程，以及在其之上延伸的两项 AI 辅助测试探索。

- **基础自动化测试工程**：基于 pytest + Paramiko（SSH/SFTP）的集成测试，配合 Allure / pytest-html 双报告体系与 Jenkins Declarative Pipeline CI/CD，覆盖冒烟、集成与 SFTP 批量传输性能基准，体现端到端自动化测试与流水线落地能力。
- **RAG 测试知识库问答**：把测试文档（性能记录、测试场景、CI/CD 报告体系）向量化入库，自然语言提问后基于检索到的资料作答并附来源引用。
- **AI Agent 测试调度与结果归因**：在基础 pytest 工程之上叠加 `agent/` 层，用自然语言识别意图并触发对应测试套件，采集结构化结果后由大模型做失败归因、总结与修复方向建议。

> 大模型统一走**火山方舟（豆包）OpenAI 兼容协议**；未配置 API key 时，AI 两条链路都能以规则 / 本地总结方式离线跑通，配置 key 后启用 LLM 能力。

## 项目一览

| 层次 | 目录 | 被测/语料对象 | 技术栈 | 入口 |
|------|------|---------------|--------|------|
| 基础自动化工程 | `paramiko-agent-tests/` | 本机 WSL SSH/SFTP 文件传输（Paramiko） | pytest + Paramiko + Allure + pytest-html + Jenkins CI/CD | `pytest -m smoke / integration / perf` |
| Agent 调度归因层 | `paramiko-agent-tests/agent/` | 复用上述 pytest 套件 | pytest-json-report + OpenAI SDK + 火山方舟 Chat | `python -m agent.cli` |
| RAG 知识库问答 | `rag-test-kb/` | 测试工程文档（性能记录、测试场景、CI/CD 体系） | LangChain + Chroma + 火山方舟 Embedding/Chat | `python cli.py ingest / ask / chat` |

## 环境准备

- Python 3.12，包管理 `uv`
- 共享虚拟环境位于项目根 `.venv`，可按下方命令重建

重建环境（换机器时）：

```powershell
# 在项目根目录
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r rag-test-kb\requirements.txt
uv pip install --python .venv\Scripts\python.exe openai paramiko python-dotenv pytest pytest-json-report pytest-html allure-pytest pytest-rerunfailures
```

## 配置 API key

复制 `.env.example` 为 `.env`（两个项目各一份，内容一致），填入火山方舟信息：

```
ARK_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
ARK_API_KEY=你的-key
CHAT_MODEL=doubao-seed-2-1-lite-260915   # 或接入点 ID ep-xxxxxxxx
EMBEDDING_MODEL=ep-xxxxxxxxxx-xxxxx      # Embedding 接入点 ID
EMBEDDING_PROVIDER=ark_multimodal       # vision 多模态模型走 /embeddings/multimodal；纯文本模型用 openai_compatible
```

基础工程与 Agent 层还需在 `.env` 配置被测 WSL 的 SSH 凭据：

```
SSH_HOST=127.0.0.1
SSH_USER=你的WSL用户名
SSH_PWD=你的WSL密码
```

## 快速开始

### 1. 基础自动化工程（pytest + Paramiko + Jenkins）

```powershell
cd paramiko-agent-tests

# 全量测试（含 rerun 重跑 + pytest-html + allure-results）
..\.venv\Scripts\python.exe -m pytest

# 按 marker 选择性执行
..\.venv\Scripts\python.exe -m pytest -m smoke        # 冒烟：SSH 命令
..\.venv\Scripts\python.exe -m pytest -m integration   # 集成：SSH + SFTP 上传/下载
..\.venv\Scripts\python.exe -m pytest -m perf         # 性能基准：2000 文件批量传输
```

CI/CD 流水线、Allure 报告、Jenkins 配置与性能基准设计详见 `paramiko-agent-tests/README.md`。

### 2. Agent 测试调度归因

```powershell
cd paramiko-agent-tests
..\.venv\Scripts\python.exe -m agent.cli
```

对话示例：

- "跑一下冒烟测试"
- "帮我跑集成测试，看看文件上传下载有没有问题"
- "做一轮性能压测"
- "分析一下刚才的测试结果，失败可能是什么原因"
- "有哪些测试套件可以跑"

### 3. RAG 知识库问答

```powershell
cd rag-test-kb
..\.venv\Scripts\python.exe cli.py ingest     # 摄入 data/ 文档，构建 Chroma 向量库
..\.venv\Scripts\python.exe cli.py ask "2000 个文件传输的验收标准是什么"
..\.venv\Scripts\python.exe cli.py chat        # 交互式问答
```

## 目录结构

```
nelson_test_automation_with_pytest_paramiko_allure_jenkins_rag_agent_demo/
├── README.md                     # 本总览
├── .venv/                        # 共享 Python 3.12 虚拟环境
├── rag-test-kb/                  # RAG 知识库问答
│   ├── data/                     # 测试知识库语料（由现有工程文档整理）
│   ├── src/                      # providers / ingest / chain
│   ├── cli.py
│   └── README.md                 # 架构、关键实现决策
└── paramiko-agent-tests/         # 基础自动化工程 + Agent 调度归因层
    ├── agent/                    # config / llm / runner / intent / analyzer / orchestrator / cli
    ├── tests/                   # smoke / integration / perf / demo_fail 用例
    ├── conftest.py / constants.py / utils.py
    ├── Jenkinsfile / docs / prompts
    └── README.md                 # 基础工程说明 + AI Agent 层章节
```

## 进一步阅读

- 基础工程与 Agent 层：CI/CD 流水线、双报告体系、性能基准设计，以及意图识别、结构化结果采集、失败归因链路与规则兜底，见 `paramiko-agent-tests/README.md`。
- RAG 项目：文档切分策略、检索召回、防幻觉 Prompt、来源引用等设计说明，见 `rag-test-kb/README.md`。
