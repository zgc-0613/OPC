# 研究助手工作区稳定性修正

日期：2026-07-26

上一生产版本为 `20260725-215634`。
交付状态:部署和生产检测，在发放中 `20260726-015858`

## 范围

这一通行稳定了现有的Vue 3和Spring Boot Assistant研究工作区.它不添加代理工具，改变提供商，将模型调用进入浏览器或取代当前的支持MySQL的助手运行时。

完成的片段涵盖了专门的助理路线  ,响应性研究资料，原子首次提交，请求绑定无权，稳定的历史页面化，陈旧反应拒绝，独立 active/latest运行恢复,可信式行业匹配，一次性自动标题，清除障碍，清除审计，迁移回收，配额呈现，草案，滚动，对话框，可访问性以及统一的行业组合盒。

## 缺陷的根源和决策

| 区域 | 根本原因 | 决议 |
| --- | --- | --- |
| 路径高度和滚动 | 标准公页标题和固定视角减小都使用了工作区高度。 | `/assistant`现在使用了专用全身  ,其余空间拥有flex/grid,`min-height: 0`,安全的视角倒退和一个主要对话卷所有者。 |
| 研究资料 | 五个列遵循视角宽度而不是元件的真正容器。 | 集装箱查询将普通桌面表格封闭在三个列，使用两个中宽的列和一个在电话上。goal/resources共享第二个桌面行. |
| 首次提交 | 浏览器创建了一个会议，然后发送一个单独的消息，| `POST /api/ai/research/sessions/start` 创建一个可回滚数据库边界中的会议，第一条消息，自动标题，运行和预订。 `received` 工人仍然是真理的来源。 |
| 无能 | 复试键不被绑定到完整的请求，浏览器可以取代悬而未决的钥匙。 | 键是与用户，操作类型，适用的会议，正常化内容哈希，定律配置文件哈希和会话内容生成联系在一起.重复返回相同的 IDs;不匹配返回控制 `409`. |
| 历史页面 | 采用可变的 `last_message_at` | 第一个页面捕获数据库时间标签水印。 每个页面都使用该水印上  结的消息活动和与用户，范围和正常查询绑定的签名缓冲器。 |
| 要求的比赛 | 晚期A会，准备和行业的回应可能会更新目前选择的B会。 | 废除控制器和单调增长请求代码，页面化，搜索，准备性，行业和使用写字。 |
| 运行恢复 | `activeRun`也取代了最新的终端结果，重新尝试依赖于内存文本。 | 活跃和终端运行使用单独的查询.重试文本仅从所有运行链接用户消息中加载，并在内容清除后被遗漏。 |
| 产业匹配 | 新的工作区不持续使用可信和人工智能解决标签。 | Exact/alias/fuzzy 根据人工智能的要求，在提交标准标签 ID之前需要明确用户确认。 |
| 自动标题 | 后来的用户信息可以自动再生标题。 | 只有第一个有效的用户消息才能设置自动标题.手册标题和现有自动标题永远不会被覆盖。 |
| 永久删除 | 取消的作品仍然可以在清除后写晚上 tool/provider内容. | `content_generation`运行发电快照，租  所有权，终端状态和 `purged_at` 在每条内容载有的写作路径上都形成了清除屏障。 |
| 迁移恢复 | 部分应用的工作区迁移可能会包含列，但错过历史标题后填写或保留相同名称的误序索引。 | 稳定向前迁移独立运行边界后填充，每次重复执行时修复准确的指数签名。 |
| 使用显示 | 介面显示未使用在提交检查中使用的活性预订组件。 | 现在从共享账本中收回`/usage`,已结算 `usedTokens`,已活跃 `reservedTokens`,提交规则 `remainingTokens`, `dailyLimit`和 `resetAt`. |
| 产业选择器 | 搜索可用的组合框使用了与本地选择器无关的文本三角形和视觉指标。 | 基于AI的选择器和组合框共享了字段代码。 `ChevronDown`,键盘导航，列表盒语义，明确的人工智能建议状态，触摸尺寸和减少运动行为保留了所有search/free-input功能. |

## API 合同

`POST /api/ai/research/sessions/start`

要求:

```json
{
  "profile": {},
  "content": "Research question",
  "idempotencyKey": "stable-client-key"
}
```

响应数据包含`session`, `messageId`, `runId`和 `status`.具有相同的正常身份的重播返回原始图普尔.使用不同的内容，配置文件，会议，用户或操作类型的重复键被拒绝。

现有终接口仍然兼容.旧的会议 `DELETE`保留了档案语义。明确的 archive/unarchive/trash/restore/permanent终接口仍可用.会话详细返回`activeRun`和`latestRun`.运行状态只可以返回所有的 `retryContent` 可重复终端状态，而原始消息内容仍然存在。

历史缓冲器是不透明的 HMAC签名值.生产必须提供`OPC_ASSISTANT_CURSOR_HMAC_SECRET`至少32字符.缓冲器有效载荷绑定版本，用户，范围，查询哈希，快照水标，号排行，快照活动和会议识别器。

## 数据和迁移

转移: `deploy/sql/20260725_assistant_workspace_stabilization.sql`

添加或正常化数据:

- `ai_agent_sessions.content_generation BIGINT NOT NULL DEFAULT 0`
- `ai_analysis_runs.submission_kind VARCHAR(20) NOT NULL DEFAULT 'message'`
- `ai_analysis_runs.request_content_hash CHAR(64) NULL`
- `ai_analysis_runs.start_profile_hash CHAR(64) NULL`
- `ai_analysis_runs.session_content_generation BIGINT NOT NULL DEFAULT 0`
- `ai_agent_content_purge_audits` 记录清除操作、非内容标识符、操作者类型和 ID、结果、诊断码与时间。

修复或创建的准确指数:

- `idx_agent_sessions_history_active (user_id,deleted_at,pinned_at,last_message_at,id)`
- `idx_agent_sessions_history_archived (user_id,archived_at,last_message_at,id)`
- `idx_agent_sessions_purge_due (purge_after,purged_at,id)`
- `idx_agent_messages_session_created (session_id,created_at,id)`
- `uk_agent_message_sequence UNIQUE (session_id,sequence_no)`
- `idx_agent_purge_audits_session_created (session_id,created_at)`
- `idx_agent_purge_audits_user_created (user_id,created_at)`

推出时间  印在 `app_settings`中保持一次.此边界之前的历史会议将被修复到手动标题所有权，而不会改变推出后自动标题.预检查和后检查验证了场次数，类型，nullability/defaults,限制后填补完成，确切指数order/uniqueness以及故意独立的清除审计表.

## 清除语义

按手动和计划的永久删除  选会议 title/profile/research 文本，消息 bodies/citations,运行结果和请求指纹，工具 arguments/results/evidence 哈希以及提供商内容载有字段.最小运行 ID,终端状态，provider/model,Token,延迟和诊断元数据仍然用于发票和安全审计。

每个迟到的消息，工具，证据，引用或提供商完成写作都必须拥有现场运行租  合同，匹配会议内容生成，目标一个未经清除的会话并保持在允许编写的运行状态.清除增长了会议生成。

## 前端布局和可访问性

工作区保持公共导航，但删除了 `/assistant`的普通页面标题带.桌面使用历史轨道加上一个限制对话阅读列。参考和过程细节随需开放.平板电脑和手机使用集中管理抽  .作曲家留在可用的柔性区域并尊重动态视角口和安全区插入。

研究领域对个人资料容器作出反应:普通桌面上有三个列，中宽两条和手机上的一条.在移动上，个人资料开始崩  .行业组合箱与标准选择几何相匹配，同时保留自由输入，本地建议和确认-前应用AI分辨率。

历史，引用和进程对话陷  关注，关闭逃跑，恢复触发器，惰性背景并暴露对话标签.当前和压缩状态使用ARIA.控制满足 44px移动目标。 IME组合不提交，Shift+Enter插入一个新线，草案由 user/session命名空间,旧消息加载保存滚动  ,减少运动删除非必要的过渡。

## 验证

- 春季启动: `299`测试执行，`0` failures/errors, `1`选择实供应商测试跳过。
- MySQL 8.4 试验集装箱在春季内:`58`测试通过。
- 确定性代理固定: `20`,合同通过率 `1.0`,接受未知的引用`0`.
- 前端 Vest : `57` 跨 `12` 文件已经通过。
- 前端包脚本:所有 `8`都通过。
- Python migration/deployment套件:在默认运行中执行`63`测试，通过`57`和`6`选择容器案例跳过。明确的MySQL 8.4迁移运行通过`6/6`.
- 春节启动可执行 JAR:成功构建。
- 快速生产: `1,802`模块成功转换。现有的 `621.33 kB`零件警告仍然没有阻塞。
- `npm audit --omit=dev --audit-level=high`: `0` 生产脆弱性。
- 通过了Python语法，`git diff --check`,高安全性生产秘密扫描，跟踪文物扫描和 `.codegraph/`无视检查。

## 部署状态

发布 `/opt/opc/releases/20260726-015858` 生命通过 `/opt/opc/current`时间戳 configuration/database 备份是 `/opt/opc/backups/20260726-015858`后端的反弹器件是 `/opt/opc-backend.rollback.20260726-015858`数据库的垃圾 `/opt/opc/backups/20260726-015858/opc_platform.sql.gz`,和 `/opt/opc/releases/20260725-215634` 申请的前期发布仍然存在。

迁移前检，向前迁移和后检通过了原子交换机之前.部署后的飞行先验证了一项 `opc`后端流程，仅循环回路 `127.0.0.1:8082`,活跃的 Nginx/MySQL/backend服务,有效的Nginx配置以及匹配部署的 frontend/backend哈希斯.生产域和authenticated/anonymous权限探测器都在部署工作流中通过了.

实际的代理调查询问`检索湖北省已核验的人工智能相关政策，并引用证据概括一项可用支持。`,并于 `deepseek` / `deepseek-v4-flash`完成,以终结原因`stop`,2模型轮回,2提供商调用, 1完成工具调用, 1法律引用, 0未知引用, 3,722提示令牌, 699完成令牌, 4,421总代令牌和 7,842 ms延迟. 内部请求 ID `d1028f0c-600a-40be-b80b-469e5238e9a1` 和供应商请求 ID `0efbf351-e03f-4fb3-8a7a-26c4ccf8dc6a` 被独立记录. 助理咨询调查也完成了, `stop` 和 3,276 总计标记。

扩大的临时数据探测器通过了原子启动重播，自动标题，历史 first/second 页面穿越超过 50 记录，搜索，rename/pin, archive/restore垃圾, active/latest 暂时账户和研究数据被删除，`finally`.

在成功部署之前，两次未能释放的试图被安全拒绝。 首先，SSH 包含Python解释的命令 NUL/newline 控制性。第二个暴露出生产外部 YAML 替换 JAR 没有绘制导向机的秘密。 部署脚本现在在回滚之前重新连接，发送字面上 `tr`逃逸，而历史服务直接接受所需的环境变量倒退。 在最后部署之前，两次尝试都恢复了 `/opt/opc/releases/20260725-215634`.

## 文件责任变更

- 后端 controllers/DTOs/services:原子启动，请求绑定重播，标题政策，使用账本，快照缓冲器，运行恢复，重新尝试内容和清除编排。
- 后台entities/mappers/schema:启动指纹，内容生成，保护的写作，精确历史查询，清除审计和可信性方案。
- 后端测试: REST授权，无权，标题所有权，稳定的 MySQL页面化，active/latest运行,配额，清除障碍和保护工具写作。
- 视图 API/view/composables/components:启动 API,持续的悬而未决键，最新请求门户，专用路线  ,响应性配置文件，统一行业组合盒，scroll/draft/IME行为和可访问抽  .
- 视频 tests/scripts:公众行为，keyboard/ARIA,响应合同，陈旧反应拒绝，重新尝试恢复，使用和行业确认。
- SQL/deployment/Python:向前迁移，精确的邮政检查，文物 upload/order,原子探测器 replay/pagination/purge和恢复试验 MySQL 8.4

## 文件的准确库存

- `scripts/deploy_opc.py`:上传并应用稳定性 SQL,在没有命令插入的情况下注射导向机密，在 restart/for 滚动后安全地重新连接，并且探测原子重播，第二页面和清除输出。
- `AI_READINESS.md`:记录部署的稳定状态和实际生产证据。
- `deploy/sql/20260725_assistant_workspace_precheck.sql`:在突变之前报告现有的稳定场所和清除审计结构。
- `deploy/sql/20260725_assistant_workspace_stabilization.sql`:前进，可重复的字段，标题修复，清除审计和精确指数修复。
- `deploy/sql/20260725_assistant_workspace_postcheck.sql`:验证了准确的 types/defaults/backfill/index签名和清除审计隔离.
- `docs/agent-runtime-phase-two.md`:文件提供更强的提交和内容写入界限。
- `docs/assistant-research-workspace.md`:增加了工作区稳定关系和部署区别。
- `docs/assistant-workspace-stabilization.md`:记录此次交付，合同，测试和部署门口。
- `findings.md`:记录缺陷根源和最终的当地证据。
- `progress.md`:记录完成的片段和当前生产边界。
- `task_plan.md`:增加了阶段23及其部署等待状态。
- `opc-backend/src/main/java/com/opc/platform/ai/controller/AgentResearchController.java`: 暴露了验证的原子会议开始，同时保留旧路线。
- `opc-backend/src/main/java/com/opc/platform/ai/dto/AgentSessionStartDTO.java`:验证了第一个 profile/content/idempotency请求.
- `opc-backend/src/main/java/com/opc/platform/ai/entity/AiAgentContentPurgeAudit.java`:最小的，无内容的清除审计领域地图。
- `opc-backend/src/main/java/com/opc/platform/ai/entity/AiAgentSession.java`:增加内容生成和稳定历史活动预测。
- `opc-backend/src/main/java/com/opc/platform/ai/entity/AiAnalysisRun.java`:添加提交身份哈希和会议生成快照。
- `opc-backend/src/main/java/com/opc/platform/ai/mapper/AgentUsageLedgerRow.java`:项目结算和保留本书总额。
- `opc-backend/src/main/java/com/opc/platform/ai/mapper/AiAgentContentPurgeAuditMapper.java`:继续进行清除审计行。
- `opc-backend/src/main/java/com/opc/platform/ai/mapper/AiAgentSessionMapper.java`:执行快照历史顺序，原子标题更新，锁定和清除索赔。
- `opc-backend/src/main/java/com/opc/platform/ai/mapper/AiAgentToolCallMapper.java`:警卫工具 insert/update 通过运营状态，租  ,清理状态和生成。
- `opc-backend/src/main/java/com/opc/platform/ai/mapper/AiAnalysisRunMapper.java`:持续开始身份，分开active/latest查询,项目使用和扫描指纹。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentContentPurgeAuditService.java`写: success/rejected/failed 无内容的清除审计。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentOrchestrator.java`携带: lease/generation-aware 通过模型轮子执行工具。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentOrchestratorInput.java`:添加现场租  和会议生成执行背景。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentProfilePolicy.java`:可нони化和指纹支持的研究资料。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentResearchQueryService.java`:返回独立的active/latest运行和安全持续重试内容.
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentResearchService.java`:拥有原子启动，要求重播和同时无人机会议的反弹。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentResearchStartReceipt.java`:返回稳定的 session/message/run/status tuple.
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentResearchWorker.java`:将索赔的租  和生产转换为配套。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentRunFinalizer.java`:拒绝过时或清除的供应商完成写道。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentRunLifecycleService.java`:保留配额，要求身份和生成元数据。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentSessionHistoryService.java`:标记快照缓冲器，接受外部YAML安全的缓冲环境倒退，报告账本使用和协调审计清除。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentSessionService.java`:锁定所有会议，并限制自动生成标题的第一个有效问题。
- `opc-backend/src/main/java/com/opc/platform/ai/service/AgentSubmissionIdentity.java`模型: operation/content/profile/generation 复制身份。
- `opc-backend/src/main/java/com/opc/platform/ai/tool/AgentToolContext.java`:承担工具租  和发电许可。
- `opc-backend/src/main/java/com/opc/platform/ai/tool/AgentToolRegistry.java`:使用保护工具审计写和拒绝恢复过时内容。
- `opc-backend/src/main/java/com/opc/platform/ai/vo/AgentRunStatusVO.java`:仅在安全运行投影中暴露重试内容。
- `opc-backend/src/main/java/com/opc/platform/ai/vo/AgentUsageVO.java`:将活跃保留的Token添加到公开配额合同中。
- 按下 `opc-backend/src/main/resources/application.yaml`:绑定所需的助理线程表格 HMAC秘密。
- `opc-backend/src/main/resources/db/schema.sql`:镜像稳定场，审计表和新装的准确指数。
- `opc-backend/src/test/java/com/opc/platform/ai/controller/AgentResearchControllerTest.java`:涵盖启动授权，验证和响应合同。
- `opc-backend/src/test/java/com/opc/platform/ai/service/AgentGoldenEvaluationTest.java`:更新确定性工具审计，以使用保护的书籍。
- `opc-backend/src/test/java/com/opc/platform/ai/service/AgentOrchestratorTest.java`:验证了监护的管弦乐团成功和限制。
- `opc-backend/src/test/java/com/opc/platform/ai/service/AgentProfilePolicyTest.java`:涵盖了法典资料排序和指纹。
- `opc-backend/src/test/java/com/opc/platform/ai/service/AgentResearchServiceTest.java`:覆盖开始 replay/mismatch 并且正常的信息无能。
- `opc-backend/src/test/java/com/opc/platform/ai/service/AgentSessionHistoryServiceTest.java`:涵盖签署的线程定位，配额投影和清除过渡。
- `opc-backend/src/test/java/com/opc/platform/ai/tool/AgentToolRegistryTest.java`:保护的封面insert/update拒绝和正常工具审计.
- `opc-backend/src/test/java/com/opc/platform/integration/PhaseOneMySqlIntegrationTest.java`:涵盖实质MySQL开赛，快照页面化，标题，active/latest,配额和清除障碍。
- `opc-frontend/scripts/test-assistant-workflow.mjs`:检查了标准行业确认和准备性消费。
- `opc-frontend/src/api/ai.js`增加原子发射和稳定 history/run 合同。
- `opc-frontend/src/components/assistant/AssistantCitationDrawer.vue`:添加了以重点管理的标签引用对话行为。
- `opc-frontend/src/components/assistant/AssistantComposer.vue`:增加了IME安全的发送，取消和可访问控制。
- `opc-frontend/src/components/assistant/AssistantConversation.vue`:保留卷轴所有权，旧消息  和回归到底的行为。
- `opc-frontend/src/components/assistant/AssistantHistorySidebar.vue`:增加可访问的current/pinned/menu状态和移动抽  行为。
- `opc-frontend/src/components/assistant/AssistantResearchProfile.vue`:实现集装箱布局和统一可搜索的行业组合盒。
- `opc-frontend/src/components/assistant/AssistantRunProgress.vue`:区分面向用户的终端和恢复状态。
- `opc-frontend/src/components/assistant/__tests__/AssistantCitationDrawer.spec.js`:验证引用重点，逃跑和触发恢复。
- `opc-frontend/src/components/assistant/__tests__/AssistantComposer.spec.js`:验证了输入，Shift+Enter, IME和 send/cancel状态.
- `opc-frontend/src/components/assistant/__tests__/AssistantConversation.spec.js`:验证卷轴跟踪和  结保存。
- `opc-frontend/src/components/assistant/__tests__/AssistantHistorySidebar.spec.js`:验证current/pinned状态和历史相互作用.
- `opc-frontend/src/components/assistant/__tests__/AssistantResearchProfile.spec.js`:验证three/two/one-column合同,Chevron/listbox语义和人工智能确认.
- `opc-frontend/src/components/assistant/__tests__/AssistantRunProgress.spec.js`:验证了不同的clarification/quota/provider/error状态.
- `opc-frontend/src/composables/__tests__/useAssistantDrafts.spec.js`:验证per-user/per-session草案和悬而未决的密钥隔离.
- `opc-frontend/src/composables/useAssistantDrafts.js`:由认证用户的名称空间草案，个人资料和未经验证的启动键。
- `opc-frontend/src/layouts/MainLayout.vue`:删除`/assistant`的普通页面标题带和外部卷链。
- `opc-frontend/src/layouts/__tests__/MainLayout.spec.js`:验证助理特定路线  合同。
- `opc-frontend/src/utils/assistantWorkflow.js`:验证了标准的产业解决方案和明确的建议确认。
- `opc-frontend/src/utils/focusTrap.js`:集中对话焦点控制，逃跑和触发恢复。
- `opc-frontend/src/views/AssistantView.vue`:原子启动，请求生成，投票，草案，抽  ,滚动和响应工作区状态。
- `opc-frontend/src/views/__tests__/AssistantView.spec.js`:涵盖原子重试密钥，A到B竞赛，运行恢复，使用，草图，滚动和responsive/accessibility合同.
- `scripts/deployment_hardening.py`:验证原子重播，分离线索页面，清除屏障记录和线索秘密strength/safety.
- `scripts/test_ai_stabilization_migration.py`:验证独立的监护人员，标题修复和精确的schema/index邮政检查.
- `scripts/test_assistant_workspace_mysql.py`:回复first/repeat/interrupted/wrong-index的运行与MySQL 8.4.
- `scripts/test_deployment_hardening.py`:验证部署命令，秘密安全的  光器安装和扩展探测器故障门。

## 准备就绪、结算和互动关闭(释放20260726-0920)

这种集中传递没有添加方案字段或迁移.它只改变了剩下的稳定界限:

- `AssistantView.vue`仍然是全局草案，但时间表industry/readiness仅从地区和法典行业依赖度工作.
- `AssistantComposer.vue`区分一个不持续的第一问题与一个持久的会议连续，而不会改变start/message API 分裂。
- 助手组件 CSS增加了范围粗略指针平板电脑目标。行业列表框箭头导航使用最接近的选项滚动，而不移动页面。
- 提供商的取消工作可能会一次调整实际使用，而永久清除等待在提供商仍在处理。
- 创建自动标题增加历史修改一次。原子启动锁在儿童创建之前修改，所以同时重播不能陷入  局。
- 部署反弹失败将固定的清洁笔记附在原始例外上，而不是取代或默认丢弃它。

验证:春天 `307`与 `1`选择冒烟测试跳过，MySQL 8.4 `63/63`,Vitest `65/65`,前端包脚本 `8/8`,部署Python `53/53`,迁移Python `14/14`,明确的MySQL迁移 `7/7`,Vite和JAR构建，Python语法，diff,忽略，文物，依赖性和范围秘密检查.Vite的主要部分是`622.27 kB`;其现有的尺寸警告仍然不在这种稳定范围之外。

部署:发布 `/opt/opc/releases/20260726-092000`,备份 `/opt/opc/backups/20260726-092000`,倾倒 `/opt/opc/backups/20260726-092000/opc_platform.sql.gz`,滚动 JAR `/opt/opc-backend.rollback.20260726-092000`,之前的版本 `/opt/opc/releases/20260726-080227`.本地和远程 frontend/backend SHA-256值匹配，独立的飞行前确认了三个活跃服务，一个仅循环回归 `opc`后端进程以及新的当前发布。

实体代理探讨: `deepseek` / `deepseek-v4-flash`,终点原因`stop`,内部请求 ID `cbc1ec75-dde5-4cf9-ba87-85292d802884`,提供商请求 ID `c4925d38-fa5b-4f5c-bff8-5f7e63c223b6`, 3模型轮回，3模型服务调用，2完成工具调用，1有效引用，0未知引用，6,254提示令牌，702完成令牌，6,956总Token和 8,593 ms延迟.兼容性咨询探讨完成了请求 ID `2967deb4-aa92-4fee-b34e-7e9011248dcd`,终端原因 `stop` 和 2,996总Token.
