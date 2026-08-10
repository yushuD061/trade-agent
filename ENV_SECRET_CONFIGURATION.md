# NanoClaw `.env` 密钥参数配置说明

本文汇总项目根目录 `.env` 中的凭据类参数，并指出它们在 `.env.example` 中的填写位置。

> 安全说明：本文不记录任何真实密钥、密码或令牌。表中的“已填写”仅表示当前 `.env` 中存在非空值。`.env.example` 的行号以当前版本为准；文件调整后请优先搜索变量名。

## 当前已填写的凭据

| 变量名 | 当前状态 | 用途 | `.env.example` 填写位置 | 相关配置 |
| --- | --- | --- | --- | --- |
| `NANOCLAW_API_KEY` | 已填写 | 主 Agent 和询盘字段 LLM 解析使用的大模型 API 密钥 | 第一节“基础运行”，第 15 行 | 模型地址和模型名配置在 `config.json` 及 `agent/business/business_config.json` |
| `NANOCLAW_FEISHU_APP_ID` | 已填写 | 飞书应用身份标识 | 第二节“飞书和 QQ 机器人”，第 62 行 | 使用飞书频道时需要与 App Secret 配套 |
| `NANOCLAW_FEISHU_APP_SECRET` | 已填写 | 飞书应用密钥 | 第二节“飞书和 QQ 机器人”，第 63 行 | 不启用飞书时可留空 |
| `NANOCLAW_QQ_APP_ID` | 已填写 | QQ 机器人应用身份标识 | 第二节“飞书和 QQ 机器人”，第 65 行 | 使用 QQ 频道或邮件 QQ 通知时需要与 App Secret 配套 |
| `NANOCLAW_QQ_APP_SECRET` | 已填写 | QQ 机器人应用密钥 | 第二节“飞书和 QQ 机器人”，第 66 行 | 不启用 QQ 时可留空 |
| `RAG_EMBEDDING_API_KEY` | 已填写 | 外部 Embedding 服务的 API 密钥 | 第十节“外部 Embedding 和 Rerank API”，第 275 行 | 还需填写 `RAG_EMBEDDING_BASE_URL`、`RAG_EMBEDDING_MODEL`，并按需批准远程数据传输 |
| `RAG_RERANK_API_KEY` | 已填写 | 外部 Rerank 服务的 API 密钥 | 第十节“外部 Embedding 和 Rerank API”，第 283 行 | 还需填写 `RAG_RERANK_BASE_URL`、`RAG_RERANK_MODEL`，并按需批准远程数据传输 |

## 其他可选密钥槽位

这些参数当前为空或没有写入 `.env`。只有启用相应功能时才需要填写。

| 变量名 | 当前状态 | 用途 | `.env.example` 填写位置 |
| --- | --- | --- | --- |
| `RAG_PGVECTOR_PASSWORD` | 留空 | pgvector 数据库密码 | 第三节“知识库向量检索”，第 83 行 |
| `RAG_MILVUS_TOKEN` | 留空 | Milvus 应用连接令牌 | 第三节“知识库向量检索”，第 89 行 |
| `RAG_MILVUS_ADMIN_TOKEN` | 留空 | Milvus 管理操作令牌 | 第三节“知识库向量检索”，第 95 行 |
| `RAG_OBSERVABILITY_TOKEN` | 留空 | RAG 健康检查和指标接口令牌 | 第三节“知识库向量检索”，第 98 行 |
| `RAG_ELASTICSEARCH_PASSWORD` | 留空 | Elasticsearch 密码 | 第四节“知识库关键词检索”，第 110 行 |
| `TRADE_OPS_MYSQL_PASSWORD` | 留空 | 外贸业务 MySQL 数据库密码 | 第五节“业务数据库”，第 127 行 |
| `NANOCLAW_CUSTOMER_SESSION_SECRET` | 未配置 | 客户登录会话签名密钥，生产环境应使用至少 32 位随机值 | 第六节“客户门户和客户数据”，第 151 行 |
| `NANOCLAW_WORKSPACE_MEMORY_EMBEDDING_API_KEY` | 未配置 | 双 Agent 记忆使用的外部 Embedding 密钥 | 第七节“双 Agent 记忆”，第 176 行 |
| `NANOCLAW_WORKSPACE_MEMORY_ADMIN_TOKEN` | 未配置 | 工作区记忆管理接口令牌 | 第七节“双 Agent 记忆”，第 187 行 |
| `NANOCLAW_EMAIL_ADMIN_TOKEN` | 未配置 | 内部邮件管理接口令牌 | 第八节“邮件管理和发送”，第 224 行 |
| `NANOCLAW_EMAIL_AUTH_CODE` | 留空 | 邮箱 IMAP/SMTP 授权码，不是邮箱登录密码 | 第九节“邮件 RFQ 收取”，第 250 行 |

## 填写方法

在项目根目录的 `.env.example` 中找到对应变量，将模板复制为 `.env` 后填写真实值。不要直接把真实值写入 `.env.example`。

```powershell
Copy-Item .env.example .env
```

示例格式：

```dotenv
NANOCLAW_API_KEY=<your-model-api-key>
NANOCLAW_FEISHU_APP_ID=<your-feishu-app-id>
NANOCLAW_FEISHU_APP_SECRET=<your-feishu-app-secret>
NANOCLAW_QQ_APP_ID=<your-qq-app-id>
NANOCLAW_QQ_APP_SECRET=<your-qq-app-secret>
RAG_EMBEDDING_API_KEY=<your-embedding-api-key>
RAG_RERANK_API_KEY=<your-rerank-api-key>
```

填写规则：

1. 等号两侧不要添加空格。
2. 不要在值后添加行内注释；布尔变量必须使用 `true` 或 `false`。
3. 修改 `.env` 后重启后端，已启动的进程不会自动重新加载。
4. 不要提交、截图或发送 `.env`；排查问题时只提供变量名和“是否已填写”。
5. 怀疑密钥泄露时，应立即到对应服务商控制台撤销并重新生成。

## 邮件模型解析相关参数

邮件远程解析除了 `NANOCLAW_API_KEY`，还需要以下非密钥开关：

```dotenv
NANOCLAW_EMAIL_MANAGED_ACCOUNTS_ENABLED=true
NANOCLAW_EMAIL_REMOTE_EXTRACTION_APPROVED=true
NANOCLAW_EMAIL_EXTRACTION_TIMEOUT_SECONDS=60
```

对应位置位于 `.env.example` 第九节“邮件 RFQ 收取”：

- `NANOCLAW_EMAIL_EXTRACTION_TIMEOUT_SECONDS`：第 257 行。
- `NANOCLAW_EMAIL_MANAGED_ACCOUNTS_ENABLED`：第 266 行。
- `NANOCLAW_EMAIL_REMOTE_EXTRACTION_APPROVED`：第 268 行。

`NANOCLAW_EMAIL_REMOTE_EXTRACTION_APPROVED=true` 表示允许将邮件正文发送到配置的大模型服务。开启前应确认数据传输和隐私要求。

## `.env.example` 填写清单（按行号）

下面按模板当前行号排列，直接打开 `.env.example` 搜索变量名即可填写。未列出的变量使用默认值通常可以运行。

### 1. 首次运行

| 行号 | 变量 | 填写要求 |
| ---: | --- | --- |
| 15 | `NANOCLAW_API_KEY` | **必填**。主 Agent 和询盘 LLM 使用。 |

### 2. 飞书 / QQ 机器人

| 行号 | 变量 | 填写要求 |
| ---: | --- | --- |
| 62 | `NANOCLAW_FEISHU_APP_ID` | 启用飞书时填写。 |
| 63 | `NANOCLAW_FEISHU_APP_SECRET` | 启用飞书时填写。 |
| 65 | `NANOCLAW_QQ_APP_ID` | 启用 QQ 时填写。 |
| 66 | `NANOCLAW_QQ_APP_SECRET` | 启用 QQ 时填写。 |

### 3. 向量库 / 关键词库

| 行号 | 变量 | 填写要求 |
| ---: | --- | --- |
| 79 | `RAG_PGVECTOR_HOST` | 仅 `RAG_VECTOR_BACKEND=pgvector` 时填写。 |
| 81 | `RAG_PGVECTOR_DATABASE` | 同上。 |
| 82 | `RAG_PGVECTOR_USER` | 同上。 |
| 83 | `RAG_PGVECTOR_PASSWORD` | 同上，敏感信息。 |
| 88 | `RAG_MILVUS_URI` | 仅 `RAG_VECTOR_BACKEND=milvus` 时填写。 |
| 89 | `RAG_MILVUS_TOKEN` | 同上，敏感信息。 |
| 95 | `RAG_MILVUS_ADMIN_TOKEN` | 仅管理 Milvus 时填写。 |
| 98 | `RAG_OBSERVABILITY_TOKEN` | 启用受保护监控接口时填写。 |
| 110 | `RAG_ELASTICSEARCH_PASSWORD` | 仅 `RAG_KEYWORD_BACKEND=elasticsearch` 时填写。 |

### 4. 业务数据库

| 行号 | 变量 | 填写要求 |
| ---: | --- | --- |
| 119 | `BUSINESS_DATABASE_BACKEND` | 本地保持 `sqlite`；使用 MySQL 改为 `mysql`。 |
| 123 | `TRADE_OPS_MYSQL_HOST` | 仅 MySQL 后端填写。 |
| 126 | `TRADE_OPS_MYSQL_USER` | 仅 MySQL 后端填写。 |
| 127 | `TRADE_OPS_MYSQL_PASSWORD` | 仅 MySQL 后端填写，敏感信息。 |

### 5. 客户门户 / 记忆

| 行号 | 变量 | 填写要求 |
| ---: | --- | --- |
| 138 | `NANOCLAW_CUSTOMER_PORTAL_PUBLIC_URL` | 对外部署客户门户时填写完整 HTTPS 地址。 |
| 151 | `NANOCLAW_CUSTOMER_SESSION_SECRET` | 开启客户认证时填写至少 32 位随机值。 |
| 174 | `NANOCLAW_WORKSPACE_MEMORY_EMBEDDING_BASE_URL` | 使用外部记忆 Embedding 时填写。 |
| 175 | `NANOCLAW_WORKSPACE_MEMORY_EMBEDDING_MODEL` | 同上。 |
| 176 | `NANOCLAW_WORKSPACE_MEMORY_EMBEDDING_API_KEY` | 同上，敏感信息。 |
| 187 | `NANOCLAW_WORKSPACE_MEMORY_ADMIN_TOKEN` | 启用记忆管理接口时填写。 |

### 6. 邮件收取 / 解析 / 发送

| 行号 | 变量 | 填写要求 |
| ---: | --- | --- |
| 224 | `NANOCLAW_EMAIL_ADMIN_TOKEN` | 启用邮件管理 API 时填写。 |
| 247 | `NANOCLAW_EMAIL_ACCOUNT_ID` | 启用邮箱收取时填写。 |
| 248 | `NANOCLAW_EMAIL_ADDRESS` | 填写收件邮箱地址。 |
| 250 | `NANOCLAW_EMAIL_AUTH_CODE` | 填写邮箱授权码，不是登录密码。 |
| 251 | `NANOCLAW_EMAIL_IMAP_HOST` | 使用自定义 IMAP 服务时填写。 |
| 261 | `NANOCLAW_EMAIL_QQ_TARGET_ID` | 开启 QQ 通知时填写。 |
| 266 | `NANOCLAW_EMAIL_MANAGED_ACCOUNTS_ENABLED` | 托管邮箱自动轮询开关。 |
| 268 | `NANOCLAW_EMAIL_REMOTE_EXTRACTION_APPROVED` | 设为 `true` 才使用远程 LLM 解析邮件正文。 |

### 7. 外部 Embedding / Rerank

| 行号 | 变量 | 填写要求 |
| ---: | --- | --- |
| 275 | `RAG_EMBEDDING_API_KEY` | 使用外部 Embedding 时填写。 |
| 276 | `RAG_EMBEDDING_BASE_URL` | 同上。 |
| 277 | `RAG_EMBEDDING_MODEL` | 同上。 |
| 283 | `RAG_RERANK_API_KEY` | 使用外部 Rerank 时填写。 |
| 284 | `RAG_RERANK_BASE_URL` | 同上。 |
| 285 | `RAG_RERANK_MODEL` | 同上。 |
| 290 | `RAG_REMOTE_DATA_TRANSFER_APPROVED` | 确认允许知识内容发送到外部 API 后才设为 `true`。 |
