# 壹企经纬 SoloFirm（OPC）

壹企经纬是面向 AI + OPC 的资料索引，提供政策、创业案例、高校实践和平台集合的查阅，并通过来源台账追溯原始资料。

## 项目目录

| 位置 | 内容 |
| --- | --- |
| [`opc-frontend/`](opc-frontend/) | Vue 前端。依赖和运行命令见 [`package.json`](opc-frontend/package.json)。 |
| [`opc-backend/`](opc-backend/) | Spring Boot 后端。Maven 配置见 [`pom.xml`](opc-backend/pom.xml)。 |
| [`deploy/`](deploy/) | Nginx、systemd 配置及上线使用的数据库迁移 SQL。 |
| [`data/`](data/) | 政策、案例和平台等批次导入使用的原始资料。 |
| [`scripts/`](scripts/) | 数据导入、来源核验和部署脚本。部分脚本读取 `outputs/` 中的历史批次文件。 |
| [`docs/`](docs/) | 数据导入说明、资料分析口径、助手设计和历史交付记录。 |
| [`opc-site-promo-video/`](opc-site-promo-video/) | 宣传视频工程及其渲染素材。 |

根目录的 [`opc_platform.sql`](opc_platform.sql) 是随仓库保留的数据库快照。`outputs/`、`tmp/` 和 `.local-secrets/` 是本机目录，已由 Git 忽略。历史设计稿位于 `outputs/archive/design/`，旧导入前的数据库备份位于 `outputs/archive/database-backups/`。

前端的 `node_modules/` 是 npm 依赖，`dist/` 可用 `npm.cmd run build` 重新生成。后端的 `target/` 存放 Maven 构建和测试产物，可在 `opc-backend/` 用 `mvn -DskipTests package` 重新打包。2026-10-25 的数据库同步备份已归档到 `outputs/archive/database-backups/db-sync-20261025-202220/`。

重新编辑宣传视频并且需要本地转换工具时，在 `opc-site-promo-video/` 运行 `npm.cmd install --no-save --package-lock=false @ffmpeg-installer/ffmpeg@1.1.0 @ffprobe-installer/ffprobe@2.1.2`。

## 团队本地开发

使用 [本地开发配置](compose.dev.yml) 启动独立的 MySQL 和 PostgreSQL + pgvector，再按 [政策 RAG 开发环境](docs/site-companion.md#团队开发环境) 导入公开样本和启动助手。只体验站内检索时可留空 DeepSeek 密钥。

## 常用文档

- 产品与界面：[产品说明](PRODUCT.md)、[设计约定](DESIGN.md)。
- 数据维护：[政策导入](docs/policy-excel-import-guide.md)、[案例导入](docs/case-excel-import-guide.md)、[高校数据核对](docs/university-opc-data-audit-20260825.md)、[平台目录](docs/platform-directory-20261025.md)。
- 资料分析：[指标口径](docs/analytics-metric-dictionary.md)。
- 助手功能：[研究工作区](docs/assistant-research-workspace.md)、[运行约定](docs/agent-contract-source-of-truth.md)。
- 历史记录：[Agent 交付记录](docs/history/agent-releases/)、[开发记录](docs/history/agent-worklogs/)。

## 数据库约定

- 网站唯一的业务数据库是 MySQL `opc_platform`（下划线，不是 `opc-platform`）。本地后端配置和线上后端都连接此库；新增业务表、迁移和数据导入也以此库为目标，不另建业务数据库。
- 线上 `opc_platform` 中经过筛选的数据是本地政策、案例、高校等资料及账号、运行记录的同步来源。同步前备份目标库并核对库名，同步后核对表结构、记录数和公开接口；不要用本地旧资料覆盖线上筛选结果。
- 本地 `opc` 是另一套旧表结构；`opc_case_v4_test*_20260817` 是历史案例测试与备份库。它们不作为网站的数据源，也不直接合并到 `opc_platform`。
- 平台集合使用 `opc_platform` 中的 `platform_sites` 表。建表和初始数据脚本见 [`deploy/sql/`](deploy/sql/)，文件名以 `20261025_platform_sites` 开头。

历史记录：2026-10-25 同步后，本地 `opc_platform` 共 57 张表，政策 114 条、案例 202 条、高校 106 条、平台 37 条。当时 `platform_sites` 为本地新增表。
