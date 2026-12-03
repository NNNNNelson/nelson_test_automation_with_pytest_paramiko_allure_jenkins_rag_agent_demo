# RAG 测试知识库问答 Demo

## 1. 项目背景

测试文档（性能测试记录、冒烟/集成测试场景、CI/CD 与报告体系）分散在工程文档中，人工翻找成本高。本项目基于 **LangChain + Chroma + 火山方舟 Embedding/Chat** 搭建 RAG 问答助手：把测试文档喂入系统后，测试工程师用自然语言提问，系统先从知识库检索相关片段，再由大模型基于资料生成带来源引用的答案，减少凭记忆答题和翻文档的误差。

## 2. 架构流程

```
测试文档(.md) → Document Loader → 文本切分(RecursiveCharacterTextSplitter)
      → Embedding 向量化 → Chroma 持久化向量库
                                      ↑ 检索 similarity_search(top_k)
自然语言问题 → 检索相关 chunk → 拼 Prompt(防幻觉约束) → LLM 生成 → 答案 + 参考来源
```

## 3. 目录结构

```
rag-test-kb/
├── .env.example            # 火山方舟模型/key/切分参数模板
├── config.py               # 配置集中读取
├── cli.py                  # 命令行入口：ingest / ask / chat
├── requirements.txt
├── data/                   # 知识库语料（由现有测试工程文档整理）
├── vectorstore/            # Chroma 持久化索引（运行后生成）
└── src/
    ├── providers.py        # Chat / Embedding 工厂（对接火山方舟兼容端点）
    ├── ark_multimodal_embeddings.py  # 多模态向量化模型的 LangChain 兼容 Embeddings
    ├── ingest.py           # 加载、切分、建库
    └── chain.py            # 检索 + Prompt + 生成 + 来源引用
```

## 4. 运行步骤

```powershell
# 虚拟环境已在项目根 .venv；换机器先按顶层 README 重建依赖
cd rag-test-kb
..\.venv\Scripts\python.exe cli.py ingest     # 摄入 data/，构建向量库
..\.venv\Scripts\python.exe cli.py ask "2000 文件传输的验收标准是什么"
..\.venv\Scripts\python.exe cli.py chat       # 交互式问答
```

## 5. 关键实现决策

| 决策点 | 怎么做 | 为什么这么做 / 可延伸方向 |
|--------|--------|--------------------------|
| 文档加载 | `TextLoader` 读取 data/ 下 `.md/.txt/.html/.htm`，来源文件名写入 metadata | 保留出处才能回溯；接网页可换 WebBaseLoader，接 Confluence 走其 REST API |
| 文本切分 | `RecursiveCharacterTextSplitter`，chunk_size=500，overlap=80，按标题/段落/句子递归切 | overlap 避免一句话被切断；chunk 太大噪声多、太小缺语境，需按文档类型调 |
| 向量库 | Chroma 本地持久化，索引落 `vectorstore/` | 轻量零外部服务；生产可换 Qdrant/PGVector，链路代码不变 |
| Embedding | 工厂模式按 `EMBEDDING_PROVIDER` 分支：`ark_multimodal` 走多模态向量化接口（`/embeddings/multimodal`，入参 `input:[{type:"text",text:...}]`）；`openai_compatible` 走标准 `/embeddings` | 当前账号纯文本 Embedding 未开通，可用的 `doubao-embedding-vision` 是多模态模型、不支持标准文本接口，故自定义 LangChain Embeddings 适配其对象数组入参；换嵌入模型不动业务代码，离线/合规场景可切本地 bge 模型 |
| 检索 | `similarity_search_with_score` 取 top_k=8，返回相似度距离 | top_k 权衡召回与噪声；多意图问题召回太窄会漏掉相关片段；可延伸：BM25 关键词 + 向量混合检索、rerank 重排序 |
| 防幻觉 | Prompt 强制只依据上下文作答，资料不足直接说明，禁止编造；答案附来源 | 测试场景对数字/结论准确性要求高，不能让模型凭常识补；可人工核对出处 |
| 模型接入 | 统一 OpenAI 兼容协议，base_url/model 可配 | 豆包/DeepSeek/通义/OpenAI 仅配置不同，链路一致 |

## 6. 可继续演进的方向

- 混合检索：BM25 关键词 + 向量检索融合，加 rerank 重排序提升准确率
- 引用对齐：答案句子级对应到具体 chunk，支持点击溯源
- 评测闭环：LangSmith 追踪检索与生成，沉淀回归评测集
- 文档增量更新：按修改时间只重切变化的文档
