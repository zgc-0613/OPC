# SoloFirm 研究助手第二阶段运行架构

## 交货情况

代理阶段第二部署为 `/opt/opc/releases/20260728-130142`.服务器拥有的工具链，同一批量的真实供应商候选门，生产migration/switch,部署后研究探测和清洁检查都通过.凭证仍然是外部注入的，并没有记录在本文中。

## 关闭的第一阶段修复

- `CaseAnalysisService`消耗完整的`AiProviderResponse`,并区分`stop`,`length`,`content_filter`和异常的结尾原因。
- 案例分析响应合同定义对象属性，类型，所需的字段，`additionalProperties: false`, array/object引用结构,信任限制和content/count限度.
- JSON语法，缺失字段，信任，空白声明，缺失引用和源IDs在证据许可单之外有独立的诊断码。
- 没有证据的案例分析会创建一个无秘密审计行，并返回其 `analysisId`而不存储用户的问题或原始模型反应。
- 删除一个案例或政策引用的标签将返回控制 HTTP 409冲突，而不是暴露出外关例外。
- 政策适用性批次更新每请求限于 100记录。

## 数据模型和迁移

迁移: `deploy/sql/20260725_agent_runtime.sql`加上只前进的，无权的 `20260725_agent_runtime_stabilization.sql`,由 `20260725_agent_runtime_precheck.sql`和统一的 `20260725_agent_runtime_postcheck.sql`保护。

`ai_agent_sessions`拥有一个会议到 `user_id`,存储120-character标题，`active/archived`状态，边界配置文件 JSON,结构化 `research_context_json`,乐观 `version`,活动时间  .研究背景包含pending/resolved字段,澄清数量和最后可见问题。仅通过数据库验证区域和industry/tag IDs输入已解决的状态.用户删除是限制的.公共 DELETE API档案而不是物理删除。

`ai_agent_messages`只存储可见的`user/assistant`消息，具有`pending/completed/failed`状态，稳定`sequence_no`,选项运行链接，有界限引用JSON,创建时间。 `(session_id, sequence_no)`是独特的.物理会话删除将消息  成  ;运行删除设置了选项运行链接为零。

`ai_agent_tool_calls`属于一个真正的 `ai_analysis_runs`行，并存储了一个独特的步骤号码，白名单中的工具名称，验证的边界参数，边界结果总结，证据hash/count,状态，诊断，延迟和时间  .运行删除  到其工具审计中。

`ai_analysis_runs`仍然是统一的账本，并添加了二期session/message链接以及 `lease_owner`, `lease_expires_at`, `heartbeat_at`, `execution_attempts`, `next_attempt_at`, `last_recovery_reason`, `settlement_status`, `provider_dispatched_at`, `settled_at`和 `settlement_version`.生成的非终端保护套涵盖`received` 和`running`.外键限制删除引用的sessions/messages. 独特保护套强制执行一个不终端代理运行每用户，一个每个会议，一个运行每 `(user_id, task_type, idempotency_key)`.

`ai_agent_provider_calls`记录每一个 `(analysis_run_id, round_no)` 时刻，都会有一个内部请求 ID,单独无码的供应商请求 ID,预订和结算状态，prompt/completion/total Token,终点原因，延迟，dispatch/settlement 时间  印，没有原始响应或秘密.它是取消，故障，过期，截止时间或进程恢复后实际或估计使用的无效调整源。

`ai_model_settings` 添加绑束剂设置加上 `agent_rollout_state`, `agent_rollout_changed_at`,和 `agent_rollout_changed_by_admin_id`代理人默认 `false` 和 `explicitly_disabled`; 提供者 `enabled` 无法默认它。 在远移过程中保存了已经明确的代理设置，且随后的更改需要认证管理员流程。 运行时默认仍然 4 子弹，6 电话 8,0 标牌，12 历史信息，120 秒，和 `json_plan`.

迁移是增量性的，可以通过 `information_schema` 的保卫重新运行。 邮政检查需要 4代理表，21代理运行列，10设置列，7外来密钥，8独特索引，所有15预期命名索引，没有意外的代理索引和 0 rollout/settings不一致. 复合指数以不同的指数名称计算。 实际的MySQL 8.4测试包括第一次执行，重复执行，完整后检查，复合指数会计和不完整结构故障。

## 国家机器

外观可观察的状态是`received`, `clarification_needed`, `planning`, `waiting_for_model`, `tool_requested`, `tool_running`, `synthesizing`, `completed`, `evidence_insufficient`, `failed`, `cancelled`和 `expired`.

确定性澄清政策将最新验证的答案，持续会议背景和初始配置合并成该顺序。 如果区域，行业或研究目标缺失或模糊，则会写出一个可见的澄清问题和安全 `clarification_needed`审计，而不需要调用提供商或工具。 答案如 `湖北省` 在规划之前与当前数据库区域进行解决。 清晰化是有限的。尽量填充限制进入 `evidence_insufficient` 而不是循环或发明文本。

信息提交完整锁定会议，保持可见的消息，无权关键，配额保留和运行 `received`,然后返回 `202 Accepted`. 执行者发送只是一个唤醒优化。 计划工作者将可资格的数据库行进行原子租  ,为限期执行窗口续约租  ,在工作期间的心跳，重新启动后恢复过来的租  ,记录每一次恢复 reason/attempt,并将疲劳的工作转移到终端状态。 两家公司不能拥有相同的租  ,

只有这些进展总结是用户可见的:分析要求，规划研究，searching/verifying证据和组织答案. 没有任何链条被要求，存储或返回。 取消即将改变可见运行状态，但不会删除已发送的使用。 迟到的提供商结果可能会无力解决模型服务调用账本和Token总数，而保护状态更新则防止它们覆盖取消，失败或过期状态。

## 工具合同

### `search_cases`

参数:可选的`regionId`, `industryTagId`, `industry` (100字符), `query` (120), `category` (50),和 `limit` (1-10,默认 5).它返回限定的 `caseId`,标题，地区，类别，总结，商业模式，结果，`sourceId`,验证据状态，并匹配理由。 SQL只发布了，验证案例也发表和验证了来源。

### `search_policies`

参数:要求`regionId`;可选 `industryTagId`, `industry` (100), `query` (120),和 `limit` (1-10,默认 5).它搜索了选择的地区及其等级结构，并返回了有限的政策身份，类型，总结，支持措施，`specific/general/unclassified`适用性，地理水平，`sourceId`,与匹配原因。 `unclassified`仅作为区域参考标签，从来没有一个特定行业的政策。

### `get_source`

参数:需要 `sourceId`.该身份证必须由先前的工具结果在同一运行中已经允许.来源仍然必须发布和验证，并且必须存储一个安全文件 HTTP/HTTPS URL.限制响应包含标题，出版商，URL,访问时间和必要笔记。没有任意的 URL或本地文件被接受。

### `compare_cases`

参数为 `search_cases` 已返回的 2–3 个互不相同的 `caseIds`，以及最多六个比较维度，从 `businessModel`、`technicalPath`、`targetCustomer`、`outcome`、`regionalContext`、`evidenceStrength` 中选取。后端按固定规则读取仍已发布、已核验的案例与来源，返回有长度上限的案例摘要及带 `sourceId` 的逐维度结论。

每个工具都有一个提供商中立的元数据定义，用于本地调用，JSON计划目录，JSON方案，运行时间验证，管理员审计标签和自动化测试。 所有物体，包括嵌套的物体都使用`additionalProperties: false`;强大的 DTO/Bean验证执行所需的字段,类型，enums,长度，阵列和结果限制。 在任何工具执行之前，未知 fields/tools, SQL,任意 URLs和未经授权 IDs 作为控制失败进行审计。

## API合同

使用者路线，所有路由已存在的活跃用户会议拦截器保护:

```text
POST   /api/ai/research/sessions
GET    /api/ai/research/sessions
GET    /api/ai/research/sessions/{sessionId}
DELETE /api/ai/research/sessions/{sessionId}
POST   /api/ai/research/sessions/{sessionId}/messages
GET    /api/ai/research/runs/{runId}
POST   /api/ai/research/runs/{runId}/cancel
```

要求提交信件 `content` 最多 2,0 字符和字符 8-64 字符字符字符字符字符 `[A-Za-z0-9_-]+` 应急密钥。 它返回 HTTP 202 与 `sessionId`, `messageId`, `runId`和初始状态。所有权在每次会话中重新检查并运行 read/cancel 。存档会话拒绝新信件。

仅管理员的审计途径:

```text
GET /api/admin/ai-agent-runs?limit=50
GET /api/admin/ai-agent-runs/{runId}
```

它们暴露run/session标识符,隐藏用户身份，状态，provider/model,轮回，工具数量，Token使用时间，终点原因，诊断，请求 ID,时刻印章和有限的工具总结.它们不暴露完整的用户问题，隐藏推理，提供商响应，API关键或未删除的任意论据。

## 提供商，配额，同期货和安全

`AiProviderRequest`/`AiProviderResponse`现在携带提供商中立消息，工具定义，工具调用，终端原因，使用，请求 ID和延迟。 `OpenAiCompatibleAiClient`地图 OpenAI-兼容 `tool_calls`和地图 HTTP 429, 5xx,时间过期和其他上游失败控制诊断.业务服务从未分析供应商特定的 JSON.

`json_plan`是默认兼容模式，并与杰克逊进行了对闭式方案的解析。 `native`工具调用仅由管理员设置启动。生产模型的官方支持尚未被验证，因此没有能力从其名称中推断。

运行账本保留每次运行的配置最大值与日用用户配额，模型服务调用账本记录发送和结算每个模型轮完全一次。 在发送之前取消预订。 发送的呼叫在可用的时候解决实际使用情况。timeout/crash路径保留有限的估计,而迟到的实际回调可能会无时地取代估算，而不需要重新开启运行或两次充电。 取消，失败和过期使用仍然会计，因此取消不能绕过每日配额。 生成的非终端保护器防止每用户和每个会议同时运行。idempotency返回现有的运行和预订。

系统合同中，用户文本和数据库文本被标记为不可信的数据。 运行时间只接受四个注册工具，闭式参数方案，已知尺寸，运行本地 case/source IDs, published/verified 数据和后端构建的查询。 它拒绝即时注入的工具名称，SQL,任意 URLs,未知的引用，空白引用索赔，缺失引用，陈旧证据，过度 input/history/results,过度 rounds/calls/tokens 和异常供应商结尾。

秘密，原始供应器体，原始完整提示和思想链都不存储.用户消息为多轮连续性和更新恢复而存储.当前删除语义是档案。没有自动化 retention/purge 管理员们看着运营审计，而不是完全私人问题。

## 前端和管理

现有的 `/assistant`路线仍然是SoloFirm研究工作区。 它保留了创业者配置文件和准备性背景，同时添加new/history会议,订购 user/assistant消息,单个澄清问题，202提交，进行民意调查，更新恢复，取消，安全重新尝试新机密钥，阶段总结，有限工具总结，引用数量，可扩展的证据抽  , source/case/policy链接,限制的 model/token元数据,人工智能内容通知和会话档案。

实现保留了Prisma Light paper/ink代币,现有的 Songti/Kaiti/Bookman类型图形,Lucide标志，44px触摸目标，非泡  消息等级，响应性单列布局和减少动作倒退.运动仅限于短暂的 opacity/transform过渡.根据用户指令,Playwright没有被使用。

目前的管理员设置页面添加了有限的代理控制和`AgentRunAuditPanel`对 list/detail检查.它不添加证据突变控制.

## 验证

- 马文全套件: 287测试，0失败，0错误，1跳过选择的真实DeepSeek烟雾。
- MySQLTestcontainers:52对抗MySQL8.4的测试，全部通过。
- 前端Vitest: 22测试在 6文件中，所有通过。专注的`AssistantView`套件贡献10.
- 前端包脚本:所有存储器定义的合同脚本都通过。组件脚本由完整的Vitest运行覆盖。
- 前端构建:通过1,800转换模块。
- 通过Python deployment/migration测试:通过26;通过语法编译。
- 后端执行式 JAR包:经过完整的测试套件之后。
- 仓库检查: `git diff --check`, `.codegraph/`忽略，跟踪构建器件扫描和高可靠的秘密扫描通过。唯一的扫描程序候选环境是变量存在检查和明确测试的假钥匙。
- 确定性黄金评估: 20测试通过.合同合格率1.0,预期完成率1.0,控制失败率8,缺乏证据的案件2,接受未知的引用率0,平均轮回数0.8,平均工具0.7,平均Token12.45,P50 40 ms,P95 60 ms.这些是确定性运行时间合约指标，而不是DeepSeek质量指标。
- 实际的DeepSeek评估:分别的 `AgentDeepSeekSmokeTest`,除非 `OPC_RUN_REAL_DEEPSEEK_EVAL=true`;在本地验证期间没有进行付费电话。

## 变更文件库存

稳定通行额外拥有`20260725_agent_runtime_stabilization.sql`, `AiAgentProviderCall.java`, `AiAgentProviderCallMapper.java`, `AgentRunDispatcher.java`, `AgentRunQueueService.java`, `AgentClarificationDecision.java`, `AgentDeepSeekSmokeTest.java`, 和 `AgentResearchServiceTest.java`.现有生命周期，会议，设置，工具，迁移，部署，评估和助理文件都已更新。没有框架或运行时间被取代。

- 部署和文档: `scripts/deploy_opc.py`增加了代理迁移，语义探测，清理和反弹关闭。`scripts/test_deployment_hardening.py`涵盖新的部署要求。`task_plan.md`, `findings.md`, `progress.md`, `AI_READINESS.md`,以及本文件记录决策，验证，隐私限制和部署状态。三个`deploy/sql/20260725_agent_runtime*.sql`文件提供预检查，迁徙和后检查。
- 现有AI provider/settings/audit文件:`AiCapabilitiesController.java`,`AiModelSettingsUpdateDTO.java`, `AiAnalysisRun.java`, `AiModelSettings.java`, `AiResponseValidationException.java`, `AiAnalysisRunMapper.java`, `AiProviderRequest.java`, `AiProviderResponse.java`, `OpenAiCompatibleAiClient.java`, `AiSettingsService.java`, `CaseAnalysisService.java`和 `AiModelSettingsVO.java`添加代理设置，提供商中立的 messages/tool通话,多轮审计领域，详细响应诊断以及安全案例分析关闭行为。
- 关闭第一阶段文件: `PolicyApplicabilityBatchDTO.java`和 `PolicyService.java`执行100-row批量限制。`TagMapper.java`和 `TagService.java`将引用标签删除转化为控制冲突。
- 助手运行时 configuration/API:`AgentRuntimeExecutorConfig.java`, `AgentResearchController.java`, `AdminAgentRunController.java`, `AgentMessageCreateDTO.java`, 和 `AgentSessionCreateDTO.java` 加上有限的异步终点和执行器设置。
- 持续时间: `AiAgentSession.java`, `AiAgentMessage.java`, `AiAgentToolCall.java`, `AiAgentSessionMapper.java`, `AiAgentMessageMapper.java`, `AiAgentToolCallMapper.java`, `AgentEvidenceToolMapper.java`, 和 `AdminAgentRunMapper.java` 实施所有会议，稳定订单，run/tool 审计，证据查询和安全的管理员预测。
- 提供商中立代理合同: `AgentRuntimeConfig.java`, `AgentRuntimeConfigProvider.java`, `AiProviderException.java`, `AiProviderMessage.java`, `AiProviderToolCall.java` 和 `AiToolDefinition.java`定义了限定的运行时间设置，模型消息，工具 definitions/calls,和上游诊断。
- 编排和生命周期: `AdminAgentRunService.java`, `AgentCitation.java`, `AgentClarificationPolicy.java`, `AgentOrchestrator.java`, `AgentOrchestratorException.java`, `AgentOrchestratorInput.java`, `AgentOrchestratorOutcome.java`, `AgentOrchestratorProgress.java`, `AgentResearchQueryService.java`, `AgentResearchReceipt.java`, `AgentResearchService.java`, `AgentResearchWorker.java`, `AgentRunFinalizer.java`, `AgentRunLease.java`, `AgentRunLifecycleService.java` 和 `AgentSessionService.java` 实施澄清，提交，有限执行，坚持，投票，取消，配额，重播证据和终端结算。
- 工具层: `AgentTool.java`, `AgentToolRegistry.java`, `AgentToolContext.java`, `AgentToolResult.java`, `AgentToolExecution.java`, 和 `AgentToolException.java` 实现提供商中立的白名单，验证，执行，结果和控制失败合同。`AgentEvidenceHasher.java`, `AgentCaseSearchRow.java`, 和 `AgentPolicySearchRow.java` 提供确定性哈希和有限的持久度预测。`SearchCasesArguments.java`/`SearchCasesTool.java`, `SearchPoliciesArguments.java`/`SearchPoliciesTool.java`, `GetSourceArguments.java`/`GetSourceTool.java`, 和 `CompareCasesArguments.java`/`CompareCasesTool.java` 实施四个强大的DTO仅阅读工具。
- 答案预测: `AdminAgentRunDetailVO.java`, `AdminAgentRunRowVO.java`, `AgentMessageVO.java`, `AgentRunStatusVO.java`, `AgentSessionDetailVO.java`, `AgentSessionVO.java`, 和 `AgentToolCallSummaryVO.java` 只暴露了有限的 user/admin合同.
- 数据库的真相来源: `opc-backend/src/main/resources/db/schema.sql`反映了迁移表，列，限制，索引和设置默认。
- 后端测试: `OpenAiCompatibleAiClientTest.java`, `AiSettingsServiceTest.java`, `CaseAnalysisServiceTest.java`, `PolicyServiceTest.java`,和 `TagServiceTest.java`覆盖更新的  ; `AgentResearchControllerTest.java`, `AgentGoldenEvaluationTest.java`, `AgentOrchestratorTest.java`, `AgentRunLifecycleServiceTest.java`, `AgentToolRegistryTest.java`, `PhaseOneMySqlIntegrationTest.java`,和 `src/test/resources/ai/agent-golden-evaluation.json`覆盖 REST,供应商，配套，工具，实-MySQL persistence/concurrency/transactions,以及20-question评估。
- 前端: `src/api/ai.js`添加session/run/admin调用; `AssistantView.vue`实现持续的研究UI; `AssistantView.spec.js`涵盖其状态和相互作用。`AdminSettingsView.vue`添加代理人 settings/audits; `AgentRunAuditPanel.vue` 和 `AgentRunAuditPanel.spec.js`添加安全管理员运行行为 list/detail.

## 产业部署

两个阶段和助理工作区被部署为发布 `/opt/opc/releases/20260725-215634`,在迁移前检查和后检查通过后，`/opt/opc/current`自动切换.时间印记的备份是`/opt/opc/backups/20260725-215634`,背端滚动原件是`/opt/opc-backend.rollback.20260725-215634`,并且`/opt/opc/releases/20260725-080213`仍然可用作为之前的版本。

实际的 `deepseek` / `deepseek-v4-flash`代理调查完成了3模型轮，2完成证据工具调用，1有效引用，0未知引用，6,254提示令牌，643完成令牌，6,897总代令牌和 7,916 ms延迟。 提供商和内部请求标识符是不同的，存在的。 助理探测也完成了可见的部分证据结果和2,987总Token. 通过了双域，健康，迁移，授权，语义证据，审计和临时数据清理门。

## 助理工作区附加 (2026-07-25)

随后的工作区通行符取代了原始仅为档案的隐私声明和简单的会话选择器.它添加服务器支持的 active/archived/trash历史,严格的缓冲器搜索，最新50加上升级消息页面化，automatic/manual标题, pin/rename,日常使用，`latestRun`, 30-day垃圾保留，恢复和永久对话内容清除.旧的 `GET /sessions` 和 DELETE作为档案路线仍然兼容。

现在，`/assistant`客户端分为历史，研究界限，对话，作曲家，运行进展，会议菜单和citation/process组件. 它使用每次会议的本地草图，延迟首发会议创建，安全的Markdown,文件式答案布局，移动历史抽  ,固定作曲器，旧消息滚动保存和没有制造终端状态的有限网络重新试验。 交付详细信息和取代的验证数量在 `docs/assistant-research-workspace.md`

## 助理稳定补充 (2026-07-26)

随着其助理提交和内容写入边缘的加强，本地验证下一个版本保持相同的代理状态机器和提供商界限。 `/sessions/start` 初始时间 session/message/run/reservation 连接内容，可信性配置文件，用户，操作和会议生成。 `received` 工作者仍然是执行真相的唯一来源。

永久删除内容现在增加了一个会议生成，并且需要每一次晚期 tool/provider/message完成以匹配运行快照,当前租  ,未清除的会话和写入允许运行的状态。 活跃和最新的终端运行是独立查询，重试文本是服务器所有权，使用暴露结算加上保留账本数量。 总体的结果和前向迁移合同记录在 `docs/assistant-workspace-stabilization.md`. 这项补充在 `/opt/opc/releases/20260726-015858`部署。真正的 `deepseek-v4-flash`探测完成了2模型轮，1完成工具调用，1有效引用，0未知的引用和 4,421总Token.

## 接受关闭附加条款 (2026-07-26)

运行时间状态机，供应商界限和工具合同没有变化。 封闭通行证加强了两个周围的一致性边缘:签署历史缓冲器 v2 绑定用户对每位元数据的修订和返回 `HISTORY_CURSOR_STALE` 何时 lifecycle/title/pin 突变使通行无效，而普通消息在固定活动快照下继续。MySQL 竞赛证明，一个活跃的清除请求遵循现有的拒绝规则，并且终端清除后发布的回调不能重新获得内容编写权或两次结算。

发布`/opt/opc/releases/20260726-080227`通过了添加修改 migration/postcheck,生产语义探测和独立的飞行前。 实际的`deepseek`/`deepseek-v4-flash`探测完成了最终原因 `stop`, 3模型轮回，2完成工具调用，3模型服务调用，1有效引用，0未知的引用，7,016总Token和 9,943 ms延迟。 暂时探测器身份现在在任何数据库写入之前都属于自己，即使部分创建失败后也被精确的独特身份删除。

## 结算和自动标题附加 (2026-07-26)

取消仍然是终端用户可见的状态，但已发送的模型服务调用只保留记录迟到实际使用所需的最低状态。 永久清除现在将 `provider_dispatched`结算视为障碍:在取消后没有答案，使用一次被调整，保留的Token达到零，只有那么才能完成内容清除。 控制的MySQL测试证明了这一顺序，使用延迟提供商而不是固定睡眠。

只有当第一个有效的用户消息实际上改变标题时，自动创建标题才能增加每个用户的现有历史修改。 原子开始会话锁定用户修改行之前 idempotency查找和会议创建。这建立了一致的父母-前孩子锁序列，并使同时重播返回相同 session/message/run没有  局或复制修订。 字母标题和后来的信息保持不变。

发布 `/opt/opc/releases/20260726-092000`通过307春季测试，63 MySQL 8.4测试，deployment/migration门口和生产探针.真正的 `deepseek` / `deepseek-v4-flash`运行完成了终点原因 `stop`, 3模型轮，3模型服务调用，2完成工具调用，1有效引用，0未知的引用，6,956总Token和 8,593 ms延迟。

## 研究编排 v2和原子定居补充 (2026-07-26)

新运行使用`agent-research-v2`; v1运行元数据和消息仍然可读。 V2 计划与综合分开:一个封闭的计划声明意图，研究问题，有限的工具要求，比较尺寸和输出部分。 服务验证工具白清单和参数，以确定性顺序执行独立搜索，并允许 `compare_cases` 或 `get_source` 仅为 IDs 根据此次比赛的早期结果。 因此，默认路径需要一个计划完成和一个合成完成，而不是每个工具的模型完成。

综合是一个版本结构化结果，有直接答案，发现，case/policy的见解,比较，优先推  ,风险，假设，不确定性，下一个问题，引用，信任和证据覆盖。 现实和建议需要当前运行的来源 IDs. `partial`的覆盖范围以明确的边界完成。`insufficient`保留给无法支持核心事实的证据。 根据验证结果生成了兼容性标记答案，而结构化表格仍然可用于历史和证明呈现。

提供商解决方案现在属于 `AgentProviderSettlementService` 在 `REQUIRES_NEW`.它锁定了模型服务调用，自动更改了呼叫和运行，调整估计使用情况，并在运行过渡失败时将整个单元重新滚动.这关闭了观察到的`settled_actual`呼叫加上`provider_dispatched`运行腐败而不改变取消用户可见终端语义。

提供商请求现在可能具有可选的每次请求限量输出预算.只有代理编排设置它:计划的Token1600和合成的代码3200,总是被剩余的 `agent_max_tokens`运行预算限制.其他功能将其遗漏并继续使用管理者的共享设置 `max_output_tokens`

现有的运行时间协议设置仍然有用，但不是质量证据。 `AgentResearchQualityEvaluationTest`增加了十个确定性研究场景并检查意图，计划，region/industry相关性,引用合法性，要求的部分，配置文件意识的建议和有用的部分证据.付费的DeepSeek结果仍然是一个独立的部署门口。

实际部署门拒绝了每一个不有效的阶段 26候选环境，而不改变现场发布，并且在切换之前也停止了预发布提供商连接故障。 缩减导致了紧  的 plan/final方案和单独的请求预算. 虚源事实被降级为推断。 计划和最终部分角色分开，每次序列最大值匹配Java总量上限。 `UNKNOWN_SOURCE_ID`添加了明确的当前使用权限清单加过  ,防止case/policy IDs或任何未经所有数字达到结构化历史或引用。完成仍然需要有效引用。 计划验证报告没有记录原料模型内容的固定无含量分支。

产品检查发现，旧湖北案例控制了人工智能文本证据，但没有直接的正规 `1027`行业关系.现在精确标签搜索将直接关系放在首位，仅使用正规标签名称和注册姓名作为有限的倒退.最终套件执行322春季测试 (`321`通过并跳过选择提供商烟雾),包括`67/67` MySQL 8.4测试。

发行 `/opt/opc/releases/20260726-162930`是直播。 实际的`deepseek-v4-flash` v2探测完成 `stop`,用3轮子，3模型服务调用，2工具，5案例证据条目，2政策证据条目，4有效引用，0未知的引用，11,039Token和 46,160 ms延迟。 备份 `/opt/opc/backups/20260726-162930`,数据库倾倒 `/opt/opc/backups/20260726-162930/opc_platform.sql.gz`,后端滚动 `/opt/opc-backend.rollback.20260726-162930`和之前的版本 `/opt/opc/releases/20260726-092000`都保留。 独立的飞行前确认了匹配哈希，三个活跃服务，一个循环后端进程和恢复临时账户数量。

## 阶段 27预发射合同门

`AgentResearchContract`现在拥有v2规划和合成限制，快速版本，最终输出部分和固定诊断代码。 `AgentToolRegistry`从这些常数构建独立的关闭提供商方案，`AgentOrchestrator`验证与相同常数，边界提示直接将它们呈现出来.运行时间不再具有独立的计划，快速和Java号码，可以在部署之间漂移。

`AgentContractReplayTest` 读取 15 个最小脱敏样例，覆盖规划和最终输出截断、未知字段、数组上限、无引用事实和建议、来源 ID 混淆、无效章节或依赖、缺失引文、覆盖范围不一致和模型服务连接失败。用途是兼容性回归验证。样例不保存真实模型回答，也不充当人工质量评分。

模型覆盖率从未是权威的。 `AgentToolContext`从完成的当前运行的工具中导出案例，政策，独一无二来源，准确，母国，国家和跨地区数量.合成取代了模型数量并标记了以控制诊断替换。 `AgentRegionResolver`接受了一个有限的名字，解决一个数据库目录行，并在 Run 文本中授权该区域。任意数字 IDs仍然被禁止。

部署将在 `127.0.0.1:18082` 上与一个孤立的迁移数据库快照进行候选后端启动。 它保留了配置的Provider/model/runtime环境,但删除了生产用户，会议，运行，消息和管理员。 在当前的释放符号链接移动之前，提供者连接和一个完整的代理v2探测器运行。 申请记录验证提供商的呼叫，轮回，工具，引用，prompt/completion/total代币,延迟，终点原因，结算，零剩余预订，case/policy/source覆盖和 `release_switched=false`. 清除将在 `finally` 中删除候选环境身份，帐户，环境文件，数据库用户和数据库。

最终的本地结果是春天 `341` (`340`通过，一个真正供应商冒烟测试跳过), MySQL 8.4 `68/68`,Vitest `77/77`,所有 8前端脚本，deployment/migration Python `83/83`加上明确 MySQL `7/7`,以及两种生产构建。 单独的候选环境在 `deepseek-v4-flash`之前完成了推出，用2模型轮子，3完成工具，4有效引用，零未知的引用，服务器衍生的 `sufficient`覆盖，实际结算，零预订和 `release_switched=false`.

版本 `/opt/opc/releases/20260726-213258`是现场的.备份 `/opt/opc/backups/20260726-213258`,数据库倾倒 `/opt/opc/backups/20260726-213258/opc_platform.sql.gz`,后端滚动 `/opt/opc-backend.rollback.20260726-213258`,和之前的版本 `/opt/opc/releases/20260726-162930`保留.独立飞行前确认匹配哈希，三个活跃服务，有效的 nginx配置和一个循环背所有后端过程。

## 阶段 28多轮关闭

计划轮 `agent-research-v2` 的初步活动是故意限制在独立的 `search_cases`和 `search_policies`电话。 运行时间在这些通话完成后，只会将限制的 `_authorized`结果投影发送到延续轮中。 搜索可能需要 `compare_cases`, `get_source`,另一个有限的搜索，`final`或 `evidence_insufficient`. 依赖 case/source IDs必须来自已填写的同运行请求，由 `dependsOn`命名。没有历史性运行，猜测数值身份证或未解决的依赖被接受。

会议配置是研究的固定界限。 搜索工具获得了个人资料行业和控制区域范围，而`AgentRegionResolver`选择了数据库支持的地区 IDs. 在留言持久或令牌预订之前，在建立的会议中明确区域或行业变化被拒绝，并指示用户创建新的研究。 要求作为比较时，允许跨区域引用，并且可视地归类为参考材料。

工具持久性和模型背景有独立的界限.一个完整的类型审计 JSON可以使用高达128 KiB,测量为UTF-8字节.该模型最多获得12 KiB的确定性`_authorized`投影包含保留item/source身份和有限的证据领域.截断项目不被授权,不能影响引用或证据数量。

证据 API 保留其原有 items/groups 和添加字段 `availableCount`, `totalCount`, `unavailableCount`, `availableGroups` 和 `totalGroups`现存的记录仅是状态，不能满足报名。 28 没有添加表，列，索引或迁移。

部署命令现在在任何生产备份，迁移，重新启动或流量发布交换之前将迁移和验证一个孤立的候选数据库。

实际候选环境评估显示了两个额外的供应商兼容性形状。 现在一个不有效的延续依赖性收到了一个只包含已完成请求 IDs 和授权 case/source IDs 的纠正轮。拒绝的响应不会被复制到模型历史记录中，并且没有工具运行。 没有引用的消息来源 IDs,未引用的事实，未引用的建议和缺失的引用均有相同的限制。 另一项违规行为仍然是终极的。

最终的本地结果是春天 `357` (`356`通过，一个选择提供商冒烟测试跳过), MySQL 8.4 `70/70`,Vitest `83/83`,所有八个前端脚本，Python部署 `77/77`,迁移 `14/14`,明确 MySQL迁移 `7/7`,以及两种生产构建。 没有任何生产变化。 最后一次尝试通过了政策查询，但返回`evidence_insufficient`进行例比较，因此未能达到源核实，并没有部署Phase 28. 产品仍然 `/opt/opc/releases/20260726-213258`,之前的备份和反弹文物。

## 关闭提供商兼容性 29阶段

衡量的实际候选人显示，four-round/24,0- 候选人限制一旦被否决，25,422 运行时默认值为五轮模拟、六次工具呼叫和 28,0 总计 Tokens; 规划输出用途 3,200 托肯斯，无能者 `20260727_agent_multiround_budget` 迁移只会提高较低的存储值，不会增加任何计划对象。

首次计划和延续 `UNKNOWN_FIELDS` 最多获得两次内容免费恢复.一旦服务器衍生的意图证据是终端，后续从下一个方案中删除，冗余工具请求被转移到终端操作上.合成只收到了当前运行的法律源权限列表。

通过了本地验证，集中orchestration/contract `53/53`,春季 `368` (`367`通过了一种选择冒烟测试跳过), MySQL `70/70`,Vitest `85/85`,所有八个前端脚本，Python发现 `101`与七个明确的MySQL跳转，静态迁移 `14/14`, Vite/JAR构建和仓库门. 实际的候选批次证明了政策和来源检查分别，但不是全绿色三场景门。 最新候选环境在场景之前停留于 `PROVIDER_CONNECTION_FAILED`;清理成功，生产突变仍然为零。 第二阶段仍然开放。

## 目标优先稳定阶段 31

执行要求现在有明确的当局命令。 没有`auto`验证的 `requestedIntent`定义了解决的意图和所需操作。 对于 `auto`,保守的确定性信息操作是权威的。 模型意图仅在服务器源都不提供操作时使用。它不能将无关的工作添加到明确或确定性解决的请求中。 这使得明确的政策，比较，一般研究和技术评估要求保持稳定。

终端资格仍然是服务器所有权，并在源合同修复之前进行评估.一个结果的比较搜索可以要求更广泛的独立搜索。无效工具参数暴露continuation/final方案;源合约恢复仍限于两次尝试，所有全球 round/tool/Token caps都没有改变。

地方结果是集中编排 `32/32`,春季 `380`与一个选择提供者跳转，MySQL 8.4 `71/71`,Vitest `87/87`,八个前端脚本，Python `109`和七个跳转加上明确的 MySQL `7/7`,Vite/JAR构建和仓库门. 最后允许的纠正候选环境通过了政策和来源验证，但比较在 `search_cases, search_policies` 之后返回了控制证据不足，因此没有`compare_cases` 的证明或生产推广。 产量仍然存在 `/opt/opc/releases/20260726-213258`;所有目前试图的候选资源都被删除。

## 阶段 32确定性运行时间和生产关闭

比较评估器在允许更广泛的搜索之前不再返回不足。 `AgentOrchestrator`保留容量，并通过 `AgentToolRegistry`确定性执行缺失所需的搜索，比较和源验证。没有添加未经审计的工具路径.需要的搜索参数是服务器正常化的，案例身份是不同的，请求范围，可选工具不能消耗所需的容量。

审计结果添加一个安全的`_diagnostic`投影，具有 request/dependency身份,范围，query/category存在,限制，返回数量和累积授权数量.持续的审计参数编辑query/category文本.候选报告在终端门前阅读此投影并独立保留每个场景.

比较尺寸是共享的有限合同.除 `businessModel`, `technicalPath`, `targetCustomer`, `outcome`, `regionalContext`和 `evidenceStrength`之外的供应商建议被丢弃。一个空置验证集合回到 `businessModel, outcome`.

最后的全绿色候选环境使用`deepseek/deepseek-v4-flash`:政策 `search_policies`在 2 rounds/7,503 Tokens/19,955 ms;比较 `search_cases, compare_cases`在 2 rounds/10,281 Tokens/34,003 ms;来源验证 `search_policies, get_source`在 4 rounds/18,544 Tokens/65,468 ms.每个都返回了 2有效引用，确定的实际使用和零保留。

生产转换一次到 `/opt/opc/releases/20260728-130142`.三个独立的生产探测器重复了所需链条，具有法律流动运行引用，定制使用和零预订.服务，Nginx, auth, history/latestRun,证据计数，迁移后检查，哈希，单循环背端和清理通过.备份，倾倒，滚动背端和上一版本是`/opt/opc/backups/20260728-130142`,`/opt/opc/backups/20260728-130142/opc_platform.sql.gz`,`/opt/opc-backend.rollback.20260728-130142`和`/opt/opc/releases/20260726-213258`.

## 第三阶段桥 (2026-08-01)

代理阶段仍然是部署的生产基线和第三阶段下面的强制性运行时间合同.目前的本地仓库将该基线扩展到第三阶段 taskContext持久性，分支材料重复使用，明确偏好，报告生命周期，反  ,质量整合，分析快照以及受保护的 Analytics工作区。这些添加具有本地证据但尚未部署。

目前的第三阶段工作树进行本地验证是Spring Boot `444`测试 (`0`故障，`0`错误，`1`选择实际的 DeepSeek冒烟测试跳过), MySQL 8.4 `76/76`,前端Vitest `119/119`,所有现有的前端npm脚本，Vite生产构建和 Spring Boot执行式 JAR包装。 没有第三阶段部署，迁移执行，Python部署命令证据或生产调查结果。 在此次轮到底执行和记录之前，`/opt/opc/releases/20260728-130142`仍然是最后一个权威的生产运行时间状态。
