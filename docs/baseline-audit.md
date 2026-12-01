# SoloFirm 可信数据与 AI 基线审计

## 审计快照

- 审计日期：2026-07-23（Asia/Shanghai）
- 当时的仓库路径：`C:\Users\ACha_\Documents\GitHub\OPC`
- Git HEAD：`b54b5e0`
- 生产公众站点：`https://findopc.online`
- 生产管理站点：`https://admin.findopc.online`
- 第 13 阶段前的生产版本：`/opt/opc/releases/20260723-212947`
- 第 13 阶段前的生产备份：`/opt/opc/backups/20260723-212947`
- CodeGraph：182 个文件、3,423 个节点、7,045 条边

审计时的工作区含有用户和此前实施留下的未提交改动。核对可部署基线时需要同时考虑这些改动和 Git HEAD。

## 当时的运行环境

| 模块 | 实现 |
| --- | --- |
| 前端 | Vue 3、Vue Router、Vite、Axios |
| 后端 | Spring Boot 3.5.15、Java 17、MyBatis-Plus |
| 数据库 | MySQL 8 |
| 公开站 | SoloFirm Prisma Light 公共路由与账号流程 |
| 管理端 | `admin.findopc.online`，管理员各自使用独立会话 |
| 人机校验 | 通过 ALTCHA 后才会发送注册邮箱验证码 |
| 模型服务 | 当时尚待选型和配置 |
| AI 接口 | 当时尚待实现 |
| 数据导入 | 离线通过脚本将 Excel 转成 SQL |

## 公众与管理端的数据权限

| 功能 | 公众行为 | 管理端行为 | 第 13 阶段状态 |
| --- | --- | --- | --- |
| 案例列表、详情 | 服务端只展示 `published`，未发布详情返回未找到 | `/api/admin/cases/**` 可读取各状态 | 已实现并测试 |
| 政策列表、详情 | 服务端只展示 `published`，未发布详情返回未找到 | `/api/admin/policies/**` 可读取各状态 | 已实现并测试 |
| 来源列表 | 服务端只展示 `published` | `/api/admin/sources` 可读取各状态 | 已实现并测试 |
| 数据概览 | 统计与最近更新使用已发布数据 | 管理概览保留运维统计 | 已实现并测试 |
| 政策 Excel 导出 | `/api/public/export/policies.xlsx` 导出已发布政策 | `/api/admin/export/policies.xlsx` 需要管理员会话，导出管理数据 | 第 13 阶段新增 |
| AI 上下文 | 当时无公众模型入口 | 当时无管理员模型入口 | 待建立证据核验和 AI 边界 |

## 当时的数据局限

发布与核验共用状态。历史发布数据还缺少陈述级证据关系，案例的行业、技术与成效指标也尚未标准化。来源快照、内容哈希、不可变修订和内容审核事件当时尚未建设。历史发布数据进入治理流程时使用 `legacy_unverified`，通过核验后才作为可信研究证据。

## AI 基础设计

首个面向用户的 AI 能力是基于证据的案例分析。产品统一提供 SoloFirm 研究助手，能力模式由服务端业务约定决定。

```text
已认证的用户请求
-> AI 任务服务
-> 加载已发布、已核验的修订与证据
-> 带版本的提示词与 JSON Schema
-> 供应商无关的 AiClient
-> 校验结构化输出和证据
-> 保存分析记录
-> Vue 渲染脱敏后的结果
```

统计、排名、覆盖范围和技术评估分数由后端按确定性规则计算。模型负责解释计算结果。

## 当时确定的实施条件

1. 使用现有用户会话机制保护 `/api/ai/**`。
2. 在选定真实模型服务之前，先实现供应商无关的禁用模式和测试替身。
3. 用版本化迁移增加证据存储和核验能力。
4. 人工核对首批评测样本，再让案例分析返回事实。
5. 模型密钥和供应商专用标识放在受保护的服务端配置中。

## 验证命令

```powershell
cd opc-backend
.\mvnw.cmd test

cd ..\opc-frontend
npm run build

cd ..
git diff --check
codegraph status
```
