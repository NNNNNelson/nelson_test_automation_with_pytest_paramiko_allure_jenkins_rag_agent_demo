# 自动化测试实践：RAG 知识库问答 + Agent 测试调度归因

本仓库包含两个可运行的示例项目，展示在 Python 自动化测试工程中结合大模型能力的两类实践：

1. **RAG 测试知识库问答**：把测试文档（性能测试记录、集成/冒烟场景、CI/CD 报告体系）向量化入库，自然语言提问，模型基于检索到的资料作答并附来源引用。
2. **AI Agent 测试调度与结果归因**：在 Python + pytest + Paramiko 自动化测试框架之上，引入 Agent 做自然语言意图识别，按需触发 smoke / integration / perf 三类 pytest，采集结构化结果后由大模型做失败归因、给出总结与修复方向。

> 大模型统一走**火山方舟（豆包）OpenAI 兼容协议**；未配置 API key 时，两条链路都能以规则/本地总结方式离线跑通，配置 key 后启用 LLM 能力。

## 项目一览

| 项目 | 目录 | 被测/语料对象 | 技术栈 | 入口 |
|------|------|---------------|--------|------|
| RAG 测试知识库问答 | `rag-test-kb/` | 测试工程文档（性能记录、测试场景、CI/CD 体系） | LangChain + Chroma + 火山方舟 Embedding/Chat | `python cli.py ingest / ask / chat` |
| Agent 测试调度归因 | `paramiko-agent-tests/` | 本机 WSL SSH/SFTP 文件传输（Paramiko） | pytest + pytest-json-report + OpenAI SDK + 火山方舟 Chat | `python -m agent.cli` |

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

Agent 项目还需在 `.env` 配置被测 WSL 的 SSH 凭据：

```
SSH_HOST=127.0.0.1
SSH_USER=你的WSL用户名
SSH_PWD=你的WSL密码
```

## 快速开始

### 1. RAG 知识库问答

```powershell
cd rag-test-kb
..\.venv\Scripts\python.exe cli.py ingest     # 摄入 data/ 文档，构建 Chroma 向量库
..\.venv\Scripts\python.exe cli.py ask "2000 个文件传输的验收标准是什么"
..\.venv\Scripts\python.exe cli.py chat        # 交互式问答
```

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

## 目录结构

```
nelson_test_automation_with_pytest_paramiko_allure_jenkins_rag_agent_demo/
├── README.md                     # 本总览
├── .venv/                        # 共享 Python 3.12 虚拟环境
├── rag-test-kb/                  # 项目一：RAG 知识库问答
│   ├── data/                     # 测试知识库语料（由现有工程文档整理）
│   ├── src/                      # providers / ingest / chain
│   ├── cli.py
│   └── README.md                 # 架构、关键实现决策
└── paramiko-agent-tests/         # 项目二：Agent 测试调度归因（现有工程副本）
    ├── agent/                    # config / llm / runner / intent / analyzer / orchestrator / cli
    ├── tests/                    # 现有 smoke / integration / perf 用例
    ├── conftest.py / constants.py / utils.py
    ├── Jenkinsfile / docs / prompts
    └── README.md                 # 自动化工程说明 + AI Agent 层章节
```

## 进一步阅读

- RAG 项目：文档切分策略、检索召回、防幻觉 Prompt、来源引用等设计说明，见 `rag-test-kb/README.md`。
- Agent 项目：意图识别与动作枚举、pytest 结构化结果采集、失败归因链路、规则兜底等设计说明，见 `paramiko-agent-tests/README.md` 的 AI Agent 章节。
