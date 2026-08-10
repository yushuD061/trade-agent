# NanoClaw 1000 条 RAGAS 评测

本目录评测当前配置的真实 `trade_rag.RagPipeline`，固定输出：

- 检索：`Hit@3`、`Hit@5`、`MRR@5`。
- 生成：RAGAS `Faithfulness`、`Answer Relevancy`、`Context Recall`。

当前答案链路仍是 `trade_rag/generation.py` 的抽取式前三父块组装；RAGAS 衡量的是这个真实输出，不能写成尚未接入的生成模型效果。

## 1. 隔离安装 RAGAS

RAGAS 0.4.3 所需的 OpenAI/LangChain 版本与主应用不同，因此不要安装到项目 `.venv`：

```powershell
uv venv rag_evaluation\.venv --python .\.venv\Scripts\python.exe
uv pip install --python rag_evaluation\.venv\Scripts\python.exe `
  -r rag_evaluation\requirements-ragas.txt
```

评测依赖固定在 `requirements-ragas.txt`，并包含 RAGAS 0.4.3 与当前 SQLite RAG 所需的 `sqlite-vec`。

## 2. 填写独立裁判配置

已创建本地文件 `rag_evaluation/.env.ragas`，真实密钥受 `.gitignore` 保护。至少填写：

```dotenv
RAGAS_JUDGE_API_KEY=
RAGAS_JUDGE_BASE_URL=
RAGAS_JUDGE_MODEL=
```

同一模型默认也用于生成测试问题。若要分开，填写 `RAGAS_DATASET_*`。

`Answer Relevancy` 需要 Embedding。`RAGAS_EMBEDDING_*` 留空时会读取项目根 `.env` 的 `RAG_EMBEDDING_*`；若裁判服务与项目 Embedding 不同，应显式填写三项评测 Embedding 配置。

生成测试集和运行 RAGAS 都会把知识块、问题、当前回答、参考答案发送到外部 API。核对数据边界后，才能设置：

```dotenv
RAGAS_REMOTE_DATA_TRANSFER_APPROVED=true
```

## 3. 生成正式 1000 条测试集

当前索引有 50 个 child chunk。构建器将 1000 条配额均匀分配到所有块（当前约 20 条/块），要求模型生成事实、条件、比较、场景和边界问题，并保留：

- `relevant_document_ids`、`relevant_parent_ids`、`relevant_child_ids`；
- ACL 所需的 `roles` 和 `business_unit_id`；
- 源父块、子块、内容哈希、难度和问题类型；
- 去重结果、源数据库哈希和生成模型审计信息。

运行：

```powershell
rag_evaluation\.venv\Scripts\python.exe -m rag_evaluation.dataset_builder `
  --size 1000 `
  --output rag_evaluation\datasets\ragas_1000.jsonl
```

每个源块完成后写入 `.partial` 断点；中断后执行同一命令即可继续。成功后生成：

- `datasets/ragas_1000.jsonl`：严格 1000 行、问题唯一；
- `datasets/ragas_1000.audit.json`：语料库哈希、模型和分布审计。

这些样本标记为 `synthetic_pending_human_review`。数量达到 1000 不代表质量已经人工验收；正式对外报告前，应抽检数字、否定条件、跨块问题和高难度样本。

## 4. 先跑离线检索指标

检索阶段不调用裁判 API：

```powershell
rag_evaluation\.venv\Scripts\python.exe -m rag_evaluation.ragas_cli `
  --dataset rag_evaluation\datasets\ragas_1000.jsonl `
  --retrieval-only
```

指标定义：

- `Hit@3`：首个相关父块出现在前 3 的样本比例。
- `Hit@5`：首个相关父块出现在前 5 的样本比例。
- `MRR@5`：首个相关结果的倒数排名，超过第 5 或未命中记 0，再取平均。

生产链路会按父块去重并用父块生成答案，因此自动生成集优先使用 `relevant_parent_ids` 计算检索指标；只有手工数据未提供父块 ID 时，才依次回退到 child ID 和 document ID，避免只含 3 个文档时文档级 Hit 被虚高。

## 5. RAGAS Smoke Test 与完整评测

先用独立目录评测 3 条，验证裁判模型和 Embedding：

```powershell
rag_evaluation\.venv\Scripts\python.exe -m rag_evaluation.ragas_cli `
  --dataset rag_evaluation\datasets\ragas_1000.jsonl `
  --limit 3 `
  --run-dir rag_evaluation\results\smoke
```

Smoke 通过后运行 1000 条：

```powershell
rag_evaluation\.venv\Scripts\python.exe -m rag_evaluation.ragas_cli `
  --dataset rag_evaluation\datasets\ragas_1000.jsonl `
  --run-dir rag_evaluation\results\full-1000
```

同一命令和同一 `--run-dir` 可断点续跑。默认每 20 条写一个 RAGAS checkpoint；可以通过 `.env.ragas` 的 `RAGAS_BATCH_SIZE`、`RAGAS_MAX_WORKERS` 和 `RAGAS_TIMEOUT_SECONDS` 调整。
裁判输出上限由 `RAGAS_JUDGE_MAX_TOKENS` 控制，默认 2048；修改后会记录在 `summary.json`，不同配置不得混为同一基线。

大规模首轮覆盖可增加 `--ragas-new-only`，仅选择还没有任何 RAGAS checkpoint 的行，避免历史超时项占用 `--ragas-limit`。首轮覆盖完成后去掉该参数，即可只补评缺失指标。

每次运行保存：

- `manifest.json`：数据集 SHA-256、行数、Top-K 和重排开关；
- `retrieval_samples.jsonl`：真实检索排名、实际生成上下文和回答；
- `ragas_scores.jsonl`：逐条 RAGAS 分数；
- `details.jsonl`：检索与生成指标合并明细；
- `summary.json`：均值、有效/失败数量和验收结论。

## 6. 验收线

沿用当前项目约定：

| 指标 | 验收线 |
|---|---:|
| Hit@3 | 观察项 |
| Hit@5 | `>= 0.8` |
| MRR@5 | 越大越好 |
| Faithfulness | `> 0.8` |
| Answer Relevancy | `> 0.8` |
| Context Recall | `> 0.7` |

只要生成指标存在缺失行，`generation_complete` 就为 `false`，`overall_pass` 不会被标成通过。1000 条完整 RAGAS 评测会产生较多外部请求，先完成 Smoke Test，并使用固定模型、固定批大小和同一数据集哈希再建立基线。
