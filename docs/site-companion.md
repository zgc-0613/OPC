# 网站智能助手（第一版）

新助手在网站公共页面右下角显示，和原有创业研究助手分开。访客可直接提问；每个来源 IP 每 10 分钟最多 8 次。对话只暂存于当前浏览器标签页的 `sessionStorage`，关闭标签页后不在服务器保留。

## Spring AI 接入流程

1. 后端引入 Spring AI `spring-ai-openai` 与 `spring-ai-client-chat`（当前版本 1.1.2）。
2. 在**服务器环境变量**中设置 `OPC_COMPANION_DEEPSEEK_API_KEY`。密钥不放进 Vue、Git 或接口响应。默认模型为 `deepseek-flash`，可用 `OPC_COMPANION_DEEPSEEK_MODEL` 调整。
3. 后端通过 `OpenAiApi` 指向 DeepSeek 的 `https://api.deepseek.com/chat/completions`，由 `ChatClient` 发送系统要求、对话历史和站内检索结果。
4. `SiteKnowledgeService` 检索 `opc_platform` 中的公开政策、案例、高校 OPC 和平台。配置政策向量检索后，政策问答会从 pgvector 取回相关片段，与站内检索结果一起交给 `ChatClient`。`SiteSearchTool` 复用同一检索入口。引用附有来源链接、资料类型和可用的页码。
5. 联网搜索通过 `WebSearchProvider` 接口接入；当前实现为 Tavily。设置 `OPC_COMPANION_TAVILY_API_KEY` 后启用“联网”选项。未配置时该选项不可点击，站内检索仍可使用。

也可沿用当前数据库中已经启用的 DeepSeek 模型配置；独立环境变量优先。没有 DeepSeek 密钥时，助手会明确说明当前仅展示站内检索结果，不会伪称已经生成 AI 回答。

## 接口

- `GET /api/public/companion/status`：返回模型和联网搜索是否可用，不返回密钥。
- `POST /api/public/companion/chat`：接收 `message`、`mode`（`auto`、`site`、`web`）和最近 6 条 `history`，返回 `answer` 与可点击的 `references`。

## 团队开发环境

准备 Docker Compose 和 Python 3.12。在仓库根目录执行以下 PowerShell 命令。首次运行会下载数据库镜像和 BGE 模型。

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r scripts/requirements-policy-rag-dev.txt
docker compose -f compose.dev.yml up -d --wait
.venv/Scripts/python.exe scripts/bootstrap_policy_rag_dev.py prepare
.venv/Scripts/python.exe scripts/bootstrap_policy_rag_dev.py serve
```

macOS 或 Linux 使用 `python3.12 -m venv .venv`，并将 `.venv/Scripts/python.exe` 换为 `.venv/bin/python`。首次设置时将 `.env.example` 复制为 `.env`，已有 `.env` 时补齐项目所需的变量。

`prepare` 将三条公开政策摘要写入本机 MySQL `opc_platform`，用同一批政策 ID 把摘要向量写入 PostgreSQL `opc_vector`，并用只读账号验证三条示例查询。样本包含可追溯来源，独立于线上数据。MySQL、PostgreSQL 和 BGE 分别监听 `127.0.0.1` 上的 `53306`、`55442`、`55443`。

启动网站需要 JDK 17、Maven 和 Node.js。让 BGE 在原终端继续运行，在另一终端启动 Spring Boot：

```powershell
.venv/Scripts/python.exe scripts/bootstrap_policy_rag_dev.py backend
```

在第三个终端进入前端目录并启动 Vue：

```powershell
Set-Location opc-frontend
npm.cmd ci
npm.cmd run dev
```

打开终端提示的本地网址，在经纬小助手切换到「站内」，输入「杭州的 OPC 创业支持里面有哪些算力券和数据资源措施？」应看到杭州政策和可点击的资料来源。`.env` 中的 `OPC_COMPANION_DEEPSEEK_API_KEY` 留空时会展示检索结果。需要体验生成回答时，在本机 `.env` 填入自己的密钥并重启后端。

从仓库根目录运行 `docker compose -f compose.dev.yml down` 可停止数据库并保留卷。换端口时同步更新 `.env` 中的端口与对应 JDBC 地址。改 BGE 端口时，同时更新 `OPC_POLICY_RAG_EMBEDDING_URL`，并给 `serve` 命令传入 `--port`。

已有政策向量库的开发者可以继续单独运行 `python scripts/serve_policy_embeddings.py`，该入口默认读取原先的索引并监听 `127.0.0.1:55433`。Spring Boot 通过 `OPC_POLICY_RAG_JDBC_URL`、`OPC_POLICY_RAG_USERNAME`、`OPC_POLICY_RAG_PASSWORD` 和 `OPC_POLICY_RAG_EMBEDDING_URL` 连接对应服务，向量服务故障时继续使用站内检索。

## 本地案例向量索引

案例索引从 MySQL `opc_platform` 读取已发布、已核验且提供公开来源链接的记录。索引内容包括案例摘要、商业模式、AI 工具和实际成效。PostgreSQL `opc_vector` 中的 `case_search.case_passage` 保存案例 ID、证据版本及来源，与政策共用 BGE 模型。助手检索时按 MySQL 当前证据版本过滤，撤回或改写后的旧片段会被排除。

在已有正式案例数据和已初始化的本地 pgvector 环境中，将 MySQL 密码设为当前终端的 `MYSQL_PWD`，执行：

```powershell
.venv/Scripts/python.exe scripts/build_case_vector_index.py --mysql C:/path/to/mysql.exe --mysql-user your-local-user --container opc-pgvector-dev
```

默认使用首批 20 条案例复现试点。扩建时给同一条命令追加 `--scope verified --output outputs/case-vector-verified`，脚本会覆盖当前所有满足条件的案例，并为本批次重建各个案例的片段。结果文件 `index.json` 记录本批覆盖数、类别数及示例问题命中情况。MySQL 默认端口为 `3306`，可用 `--mysql-port` 修改。`--container` 使用本地 pgvector 容器名，`--model-cache` 可指定与政策共用的 BGE 缓存。样本政策开发库只含三条政策，运行案例索引需要连接已有正式案例的本地 MySQL。

导入后，启动后端时设置 `OPC_COMPANION_CASE_RAG_ENABLED=true`。可在助手中试问「哪个案例用机械臂做咖啡，一个员工负责补货巡检？」首页精选卡片通过公开案例接口读取标题和摘要，可以独立浏览。

## 高校与平台向量索引

使用相同的本地 MySQL 凭据、pgvector 容器和 BGE 缓存执行：

```powershell
.venv/Scripts/python.exe scripts/build_directory_vector_index.py --mysql C:/path/to/mysql.exe --mysql-user your-local-user --container opc-pgvector-dev
```

脚本从 `university_opc_records` 读取已核验并带公开来源的高校条目，从 `platform_sites` 读取已发布的目录条目，重建 `directory_search.resource_passage`。现有记录的核验状态会保留；未核验的平台资料在助手中标为「平台目录线索（待核验）」。检索时从 MySQL 重新计算有效内容版本，修改或停止公开后重新导入即可同步。覆盖和样例结果见 `outputs/directory-vector-index/index.json`。

启动后端时设置 `OPC_COMPANION_DIRECTORY_RAG_ENABLED=true`。可以试问「宁波哪所高校有港航 AI 微专业，还提供 OPC 创业实践课程？」或「广州海珠区有能提供孵化、算力套餐和融资的 OPC 平台吗？」。
