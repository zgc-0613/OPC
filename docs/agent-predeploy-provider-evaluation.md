# 研究助手发布前的模型服务评估

## 验证目标

切换 `/opt/opc/current` 前，候选环境必须用真实模型服务验证规划和汇总的兼容性。本地 Schema 测试可以覆盖已知输入，真实模型的响应长度、Schema 遵循和来源选择需要在候选环境验证。

早期发布在切换版本后才探测，发现过规划或汇总被截断、事实无引用、误把案例或政策 ID 当作来源 ID、输出章节无效，以及数组通过单字段校验却超出总量上限等问题。现行流程将这些检查提前到版本切换前。

## 候选环境流程

1. 本地构建前端和可执行后端 JAR。
2. 创建带时间戳的候选发布目录，上传构建产物并核对哈希。
3. 从生产库复制一个独立的候选数据库，在候选库完成同一批迁移的前置检查、前向迁移和后置检查。
4. 清理候选库中的用户、会话、消息、运行、工具调用、模型服务调用及管理员记录，保留加密模型配置和已发布证据。
5. 创建随机的短期数据库账号和由 root 持有的 `/run` 环境文件。用临时 `opc` systemd 服务在回环端口 18082 启动候选 JAR。
6. 创建临时管理员做模型连通性测试，再创建临时用户分别运行 `agent-research-v2` 的三种场景：政策查询、由搜索进入案例比较、由搜索进入来源核验。
7. 验证每个场景并清理候选身份、数据、运行进程和数据库。候选阶段任何检查失败都在此终止。
8. 全部候选检查通过后，在生产环境创建备份，执行哈希一致的迁移，原子切换当前版本软链接，再重启后端、重新加载 Nginx。
9. 保留上一版本、带时间戳的数据库备份和后端回滚产物，并核查生产健康与授权状态。

## 候选验收

记录实际模型服务和模型、`agent-research-v2`、所需的规划／继续／汇总轮次、轮次与工具数上限、当前运行的授权引用、Token 用量、结算和延迟。成功记录应有可用授权证据，`evidenceCoverage` 的案例、政策和唯一来源计数与脱敏证据接口一致。终态预留额度归零。引用应属于当前运行，且用量为正、前后一致。

政策查询场景允许受控的 `evidence_insufficient`，前提是服务端也判为证据不足。案例比较与来源核验必须用同一运行中较早搜索返回的 ID 执行依赖工具。

报告保留模型服务调用状态、轮次、工具数、Token 总量、结束原因、延迟和 `release_switched=false`。提示词、问题、模型原始输出、工具参数、密钥、Cookie 及私有链接均不进入报告。

候选失败时保留原始受控诊断为主要错误。清理失败只附固定说明，候选身份按精确的随机名称清理。服务器当前通过本机 Socket 以 `mysql -uroot` 管理候选库，权限不可用时发布在切换前停止。

## 第 27–28 阶段历史结果

第 27 阶段通过隔离验证后发布 `/opt/opc/releases/20260726-213258`。保留的备份为 `/opt/opc/backups/20260726-213258`，数据库备份为 `/opt/opc/backups/20260726-213258/opc_platform.sql.gz`，后端回滚文件为 `/opt/opc-backend.rollback.20260726-213258`，上一版本为 `/opt/opc/releases/20260726-162930`。

第 28 阶段部署测试通过 `77/77`，验证候选失败时生产迁移和版本切换调用为零，成功时只执行一次生产迁移及一次切换，且迁移哈希一致。证据不足时也保留同样的脱敏指标。

三轮真实模型候选记录如下：

| 尝试 | 结果 |
| --- | --- |
| 1 | `INVALID_DEPENDENCIES`，2 轮、2 个工具、8,440 Token、19,697 ms。 |
| 2 | `UNCITED_FACT`，2 轮、2 个工具、8,557 Token、17,596 ms。 |
| 3 | 政策通过，案例比较为受控的 `evidence_insufficient`，未验证动态 `search_cases -> compare_cases`，来源核验未运行。 |

前两轮均记录 `release_switched=false`，并据此增加受限纠正。第三轮旧的证据不足分支漏记部分指标，后来补齐并测试。第 28 阶段未进行生产备份、迁移、重启或切换。部署前检查确认生产版本仍为 `/opt/opc/releases/20260726-213258`，哈希和运行状态符合预期，临时身份已清理。

## 2026-07-27 继续验证

24,000 Token 预算下，政策查询通过（3 轮、1 工具、11,488 Token、2 引文、30,427 ms），来源核验通过（3 轮、3 工具、15,264 Token、2 引文、49,436 ms），案例比较在 4 轮、3 工具和实际 25,422 Token 后触发 `AGENT_TOKEN_LIMIT`。这批数据用于确定 5 轮、28,000 Token 的幂等配置迁移。

扩大预算后，一批候选得到政策 `UNKNOWN_FIELDS`、比较 `TRUNCATED_RESPONSE`，来源核验通过（4 轮、3 工具、23,524 Token、2 引文）。加入受限规划恢复后，下一批出现 `AGENT_TOKEN_LIMIT`、`UNCITED_RECOMMENDATION`、`INVALID_RESEARCH_QUESTIONS`。实际用量只结算一次，预留额度归零，各轮均记录 `release_switched=false`。

仅允许运行到终态的继续规划版本通过本地检查。真实候选在运行三个场景前因 `PROVIDER_CONNECTION_FAILED` 停止，候选资源已清理，生产备份、迁移、重启及切换次数均为零。

## 2026-07-27 正式发布准备

07:08 创建候选 `/opt/opc/releases/20260727-070820`。政策查询使用 `search_policies, search_cases`，4 轮、2 条合法引文、20,747 Token，终态 `settled_actual` 且预留为零。案例比较触发 `CANDIDATE_CASE_COMPARISON_TOOL_SEQUENCE_INVALID`，来源核验独立触发 `CANDIDATE_SOURCE_VERIFICATION_TOOL_SEQUENCE_INVALID`。生产仍为 `/opt/opc/releases/20260726-213258`，临时服务与数据库资源已清理。

问题在于终态逻辑采信模型计划的意图，未落实用户问题要求的更完整工具链。随后增加由服务端持有的执行要求、候选和开场用的可选 `requestedIntent`，并规范化 `resolvedIntent`。

探测报告在工具链检查前填充 `expected_tools`、`actual_tool_sequence`、`missing_tools`、`execution_requirements`、模型和服务端意图、终态、轮次、工具数、引用、Token、结束原因、请求 ID、结算与预留额度。三种场景独立执行后合并脱敏记录。失败时按当前尝试的精确版本名清理未切换的候选，保护当前和上一正式版本，保留历史候选 `20260727-070820`。

本地记录通过 Spring `373`、MySQL `71/71`、Vitest `87/87`、助手 `36/36`、8 项前端脚本、默认 Python `106`、指定 MySQL `7/7`、部署保护 `85/85`，以及 Vite、JAR 构建和仓库检查。

随后一次正式尝试通过部署前核查，三种候选结果如下：

| 场景 | 结果 |
| --- | --- |
| 政策 | `REQUIRED_TOOL_CHAIN_UNSATISFIED`，3 轮、2 个已完成工具、15,679 Token、41,041 ms。因当时报告先检查终态，工具名序列未记录。 |
| 案例比较 | `search_cases, search_policies, compare_cases`，4 轮、3 工具、6 引文、24,165 Token、68,165 ms。 |
| 来源核验 | `search_policies, get_source, get_source`，4 轮、3 工具、2 引文、18,257 Token、45,079 ms。 |

三者均按实际用量结算，预留为零。后两项依赖调用使用当前运行授权的 ID。候选失败后 `release_switched=false`，无残留候选服务、数据库、账号、环境文件及当次候选发布目录，无新增生产备份和回滚产物。生产版本仍为 `/opt/opc/releases/20260726-213258`。后续把工具序列采集移到终态校验之前，部署保护测试通过 `86/86`，Python 共 `107` 项且跳过 7 项。这次报告修复未发布，第二阶段保持开放。

## 2026-07-28 受限候选评估

显式意图优先级修复通过本地检查后，候选尝试包含初始批次、模型服务连接失败后的同构建重试，以及两次修复后重试。生产在三个场景全部通过前维持旧版。

最终纠正批次使用 `deepseek`、`deepseek-v4-flash` 和 `agent-research-v2`：

| 场景 | 预期／实际工具 | 结果 |
| --- | --- | --- |
| 政策 | 预期 `search_policies`；实际 `search_policies, search_policies, search_cases` | 完成。2 轮、3 工具、2 引文、8,765 Token、25,588 ms。 |
| 案例比较 | 预期 `search_cases, compare_cases`；实际 `search_cases, search_policies`，缺少 `compare_cases` | `CANDIDATE_CASE_COMPARISON_EVIDENCE_INSUFFICIENT`。3 轮、2 工具、0 引文、16,362 Token、37,852 ms。 |
| 来源核验 | 预期 `search_policies, get_source`；实际 `search_policies, get_source` | 完成。4 轮、2 工具、2 引文、17,218 Token、42,430 ms。 |

三种场景均按实际用量结算，预留为零。案例比较再次触发诊断，耗尽两次纠正机会。合并记录为 `release_switched=false`。清理后候选服务、数据库与账号、环境文件、18082 监听及当次版本目录均为零。正式版沿用 `20260726-213258` 的产物和备份。
