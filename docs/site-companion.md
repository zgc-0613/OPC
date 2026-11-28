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

## 本机政策向量检索

政策向量库为检索提供已审核的片段，网站业务数据继续由 MySQL `opc_platform` 提供。小助手按 MySQL 当前公开的政策 ID 筛选向量结果。使用装有 FastEmbed 的 Python 3.12 运行 `python scripts/serve_policy_embeddings.py`，向量服务读取已有索引的 BGE 模型和查询前缀，监听 `127.0.0.1:55433`。

启动 Spring Boot 时传入 `OPC_POLICY_RAG_JDBC_URL`、`OPC_POLICY_RAG_USERNAME` 和 `OPC_POLICY_RAG_PASSWORD`。本机测试库地址为 `jdbc:postgresql://127.0.0.1:55432/opc_vector`，只读账号只查询 `policy_search.policy_passage`。向量服务故障时，小助手继续使用现有站内检索。对话仍保存在当前标签页。
