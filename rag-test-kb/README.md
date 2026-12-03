# 项目一：RAG 测试知识库问答 Demo

## 1. 项目背景（简历口径）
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

## 5. 关键实现决策（面试讲这些）

| 决策点 | 怎么做 | 为什么这么做 / 可延伸追问 |
|--------|--------|--------------------------|
| 文档加载 | `TextLoader` 读取 data/ 下 `.md/.txt/.html`，来源文件名写入 metadata | 保留出处才能回溯；接网页可换 WebBaseLoader，接 Confluence 走其 REST API |
| 文本切分 | `RecursiveCharacterTextSplitter`，chunk_size=500，overlap=80，按标题/段落/句子递归切 | overlap 避免一句话被切断；chunk 太大噪声多、太小缺语境，需按文档类型调 |
| 向量库 | Chroma 本地持久化，索引落 `vectorstore/` | 轻量零外部服务；生产可换 Qdrant/PGVector，链路代码不变 |
| Embedding | 工厂模式按 `EMBEDDING_PROVIDER` 分支：`ark_multimodal` 走多模态向量化接口（`/embeddings/multimodal`，入参 `input:[{type:"text",text:...}]`）；`openai_compatible` 走标准 `/embeddings` | 当前账号纯文本 Embedding 未开通，可用的 `doubao-embedding-vision` 是多模态模型、不支持标准文本接口，故自定义 LangChain Embeddings 适配其对象数组入参；换嵌入模型不动业务代码，离线/合规场景可切本地 bge 模型 |
| 检索 | `similarity_search_with_score` 取 top_k=8，返回相似度距离 | top_k 权衡召回与噪声；多意图问题召回太窄会漏掉相关片段；可延伸：BM25 关键词 + 向量混合检索、rerank 重排序 |
| 防幻觉 | Prompt 强制只依据上下文作答，资料不足直接说明，禁止编造；答案附来源 | 测试场景对数字/结论准确性要求高，不能让模型凭常识补；可人工核对出处 |
| 模型接入 | 统一 OpenAI 兼容协议，base_url/model 可配 | 豆包/DeepSeek/通义/OpenAI 仅配置不同，链路一致 |

## 6. 面试高频追问与回答要点

**Q1：RAG 解决了大模型的什么问题？**
大模型训练有截止时间、不掌握内部私有测试文档，直接问会“一本正经地编造”。RAG 先把私有资料检索出来喂给模型，让答案有据可依，也避免把全量文档塞进上下文的超长成本。

**Q2：怎么判断检索得准不准？**
构造一批“问题—标准答案—应命中文档”的评测集，看召回命中率（该命中的 chunk 是否在前 top_k）、答案与标准答案一致率；工程上看检索距离分布。后续可接 LangSmith 记录每次检索片段和生成结果做回归。

**Q3：分块大小怎么定？太大/太小有什么问题？**
太大：单块噪声多、相似度被稀释，还浪费上下文；太小：上下文不完整、语义断裂。一般先按文档结构（标题/段落）切，再用评测集调 chunk_size 和 overlap。

**Q4：如果文档是网页或 Confluence 页面，怎么接？**
Loader 层可替换：网页用 WebBaseLoader，Confluence 用 REST API 拉正文；切分、检索、生成链路不变。定时增量摄入即可保持知识库新鲜。

**Q5：模型回答还是出错了怎么排查？**
先看检索阶段：问题相关的 chunk 有没有被召回（检索不到→优化切分/embedding/检索策略）；检索到了但答错→Prompt 约束、模型能力或上下文排序问题。把“检索问题”和“生成问题”分开定位。

**Q6：Embedding 和 Chat 为什么要分开两个模型？**
Embedding 把文本转成向量用于相似度检索，维度固定、不需要生成能力；Chat 负责理解问题和组织答案。两者模型结构、成本和更新频率不同，分开选型更灵活。本项目 Chat 走 OpenAI 兼容的 `/chat/completions`；当前账号可用的 Embedding 是多模态 vision 模型，走独立的 `/embeddings/multimodal` 接口，入参为对象数组，因此在 Embedding 层做了 LangChain 兼容适配，业务链路不变。

## 7. 可继续演进的方向（展示深度）
- 混合检索：BM25 关键词 + 向量检索融合，加 rerank 重排序提升准确率
- 引用对齐：答案句子级对应到具体 chunk，支持点击溯源
- 评测闭环：LangSmith 追踪检索与生成，沉淀回归评测集
- 文档增量更新：按修改时间只重切变化的文档
