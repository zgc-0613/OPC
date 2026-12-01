# 研究助手的接口与证据约定

## 约定维护入口

Java 中的 `AgentResearchContract` 统一定义提示词版本、规划和汇总的输出预算、问题／工具／比较维度／依赖数量上限，以及汇总阶段的陈述、建议、补充信息、引文和证据覆盖上限。完整的结构化结果章节与 Agent v2 诊断码也由它维护。

`AgentToolRegistry` 据此生成初始规划、继续规划和汇总三个独立的封闭 JSON Schema。`AgentOrchestrator` 使用同一组常量做 Java 校验、总量校验、提示词边界和结果规范化。规划阶段只读取规划约定。汇总阶段读取已执行工具的精简证据及最终结果 Schema。

## 规划约定

初始规划包括 `intent`、`researchQuestions`、`toolRequests`、`comparisonDimensions` 和 `outputSections`。字段固定，数组有长度限制，初始工具仅为 `search_cases` 和 `search_policies`，初始 `dependsOn` 为空。搜索参数使用受控关键词和地域范围，地域和行业 ID 由服务端约束。

独立搜索完成后，继续阶段可请求 `compare_cases`、`get_source`、另一次受限的独立搜索、`final` 或 `evidence_insufficient`。依赖请求至少需要本次运行中一个已完成的依赖，其案例 ID 或来源 ID 必须存在于该依赖的精简 `_authorized` 结果中。协议权限限于定义好的参数和工具，禁止 JSONPath、表达式解析及动态代码执行。

模型服务只违反依赖规则时，运行时可消耗剩余轮次中的一轮发起纠正。纠正内容仅列出已完成的请求 ID 和当前获准的案例／来源 ID。再次违反时返回 `INVALID_DEPENDENCIES`。规划错误只公开受控类型，包括 JSON 无效、未知字段、工具请求无效、问题无效、比较维度无效、输出章节无效和依赖无效。服务端舍弃模型的原始错误内容。

## 汇总约定

汇总包含直接回答、主要发现、案例与政策分析、比较、建议、风险、假设、不确定性、后续问题、引文、置信度和证据覆盖。事实必须引用本次运行的来源 ID。推断和方法说明分别标记。规范化阶段丢弃缺乏授权证据的建议。完成结果至少需要一条有效引用。

Schema 的各字段上限合计与 Java 的总量上限一致。封闭对象的 `additionalProperties` 为 `false`。提示词从同一约定生成这些上限。

已执行核验工具且还有模型轮次时，`INVALID_SOURCE_ID`、`UNCITED_FACT`、`UNCITED_RECOMMENDATION` 或 `MISSING_CITATIONS` 最多触发一次受限的汇总纠正。纠正仅包含受控诊断与本次运行的来源白名单。被舍弃的响应不会写入对话，再次失败或出现其他错误时结束执行。

## 证据覆盖

证据覆盖由服务端的 `AgentToolContext` 根据实际运行重新计算，包括案例数、政策数、唯一来源数、精确地区数、上级地区数、全国数、跨地区数，以及充分、部分或不足状态。保存与展示均使用服务端数值。模型值与服务端计算不一致时记录脱敏诊断。证据必须经本次运行授权，且满足已发布和已核验条件。

## 回放与兼容验证

`agent-v2-contract-replays.json` 有 15 个最小脱敏样例，覆盖规划 JSON 无效、规划截断、未知规划字段、问题过长、比较维度过长、输出章节无效、依赖无效、模型服务连接失败、汇总截断、事实缺少引用、建议缺少引用、来源 ID 类型混淆、缺少有效引文、总量上限偏差和伪造证据覆盖。样例只保留触发条件与诊断所需结构，用户问题、生产文本、凭据、Cookie、非公开链接、提示词和完整模型输出均不进入样例。

`AgentContractReplayTest` 验证诊断码和模型服务／工具调用次数。服务和 MySQL 生命周期测试核对运行与模型服务调用的最终状态、实际用量结算、预留额度释放、结果／消息／证据的回滚和回放幂等性。`AgentGoldenEvaluationTest` 覆盖确定性运行协议，`AgentResearchQualityEvaluationTest` 覆盖证据相关性和输出约定。真实模型服务验证在本地按需开启，生产发布之前必须通过隔离候选环境验证。

## 工具结果

持久化使用的完整审计 JSON 按 UTF-8 字节数限制在 128 KiB。给模型的精简结果限制在 12 KiB，先按字段做确定性的 UTF-8 截断，再减少条目。精简结果保留条目标识、来源标识、标题、地区、行业或类别、命中原因及必要摘要。元数据含 `totalCount`、`returnedCount` 和 `truncated`。本次运行的授权集合由 `_authorized` 内的条目组成。

## 数据库和运行预算

该次调整未新增表或索引。可重跑的 `20260727_agent_multiround_budget` 通过前置检查、迁移和后置检查，增加 `ai_analysis_runs.requested_intent VARCHAR(40) NOT NULL DEFAULT 'auto'`。低于 5 轮或 28,000 Token 的设置会提高到下限，管理员设置的更高值予以保留。候选和生产环境使用哈希一致的迁移集。

规划输出上限为 3,200 Token。无效的初始规划和继续阶段的 `UNKNOWN_FIELDS` 最多允许两次受限纠正。服务端确认终止时，从下一阶段 Schema 移除继续操作。汇总阶段获得本次运行中的来源白名单。纠正不得增加授权 ID 或暴露已舍弃的模型输出。

## 服务端执行要求

`requestedIntent` 是兼容现有调用的可选字段。可选值为 `auto`、`policy_lookup`、`case_analysis`、`case_comparison`、`source_verification`、`technology_assessment` 和 `general_research`。省略时用 `auto`，无效值走现有 Bean Validation 错误处理。

`ResearchExecutionRequirements` 为每条消息确定执行要求。它使用经校验的接口意图和当前消息中明确的规则信号。服务端要求的 `POLICY_SEARCH`、`CASE_SEARCH`、`CASE_COMPARISON` 和 `SOURCE_VERIFICATION` 必须按解析出的操作集合执行。该集合用于判断搜索、依赖比较或来源验证是否仍缺失。结构化历史也显示服务端解析后的意图。

预设开场意图是首次提交的客户端元数据。编辑预设文案或发起继续提问时，默认重置为 `auto`，服务端据当前问题重新判定。这个字段独立于不可变的会话档案，地区和行业权限由既有授权决定。

## 意图优先级（2026-07-28）

先采用显式的非 `auto` `requestedIntent`，再考虑 `auto` 下服务端从消息解析出的操作。两者均未确定操作时，才允许使用受支持的模型意图。模型不能给显式 `policy_lookup` 增加 `CASE_SEARCH`、扩大已明确的政策请求，或以 `follow_up` 覆盖显式的 `general_research` 和 `technology_assessment`。

`ResearchExecutionRequirementsTest` 验证意图解析约定。`AgentOrchestratorTest` 验证解析出的操作集合决定工具链何时可结束。提交给模型的最终意图也使用服务端归一后的结果。
