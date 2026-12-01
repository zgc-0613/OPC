# 脚本使用说明

这里的脚本支持本地开发、资料维护、研究实验、服务器发布和历史批次复核。日常操作从下表找到入口，参数和环境要求以对应说明为准。

| 要做的事 | 入口 |
| --- | --- |
| 启动团队的本地问答样本 | [bootstrap_policy_rag_dev.py](bootstrap_policy_rag_dev.py) 提供 `prepare`、`serve`、`backend`，步骤见[网站智能助手](../docs/site-companion.md#团队开发环境)。 |
| 导入政策或案例表格 | [import_policy_excel.py](import_policy_excel.py)、[import_case_excel.py](import_case_excel.py)。先看[政策导入说明](../docs/policy-excel-import-guide.md)和[案例导入说明](../docs/case-excel-import-guide.md)。 |
| 提取政策和构建向量 | [build_policy_corpus.py](build_policy_corpus.py) 整理正文，[policy_vector_pilot.py](policy_vector_pilot.py) 生成向量，[import_policy_vectors_pg.py](import_policy_vectors_pg.py) 导入 PostgreSQL。[build_case_vector_index.py](build_case_vector_index.py) 构建案例向量。 |
| 构建高校、平台向量或训练政策材料分类器 | 入口和参数见[网站智能助手](../docs/site-companion.md)及当前工作区的政策分类实验说明。 |
| 执行测试 | `test_*.py` 覆盖部署保护、数据库迁移和助手的 MySQL 场景。测试按用途运行，注意不同脚本的数据库依赖。 |
| 通过 SCP 发布当前构建 | [deploy_current_scp.py](deploy_current_scp.py) 负责上传、切换和健康检查，[deploy_opc.py](deploy_opc.py) 提供共用的发布、远程连接和核验逻辑。 |
| 临时调试接口代理 | [dev_api_proxy.mjs](dev_api_proxy.mjs) 在本机 `8082` 转发站点请求，供临时调试使用。它会占用后端的默认端口。 |

## 历史批次

带日期或批次号的 `prepare_*`、`build_*`、`execute_*`、`verify_*` 通常服务某一次政策、案例或平台更新。一次更新可能分别留下准备数据、应用变更和复核结果三类脚本，所以同一日期会对应多个文件。

历史批次供追查当时的转换规则和上线结果。部分脚本依赖被 Git 忽略的 `outputs/` 批次文件，也可能访问服务器。复用前先核对数据批次、目标数据库和依赖文件。团队日常开发使用上表的常用入口。

## 本地产物目录

| 产物 | 用途 |
| --- | --- |
| `outputs/archive/policy-corpus/V1-20260826/texts/`、`outputs/archive/combined-import/V2-20260929/` | 前者保存抽取的政策原文，后者保存一次导入的 SQL 和检查清单。现有脚本会读取这些文件。 |
| `outputs/policy-ml/`、各类向量目录 | 保存训练样本、评估结果、构建清单或文本片段，便于复核和复现。 |
| 发布包、备份与验证报告 | 用于核对历史发布和恢复，通常包含 JAR、压缩包、数据库快照或校验结果。 |
| 浏览器测试配置、开发日志和解释器缓存 | 测试或开发期间生成。相关进程停止后，可以清理已确认可重新生成的副本。 |

### 历史版本命名

历史产物放在 `outputs/archive/<主题>/V<序号>-<YYYYMMDD>/`。主题名写用途，序号在各主题内独立递增，日期使用批次或发布记录的日期。同一天多次发布时，日期后附加 `-HHmmss`。归档序号用于查找本地产物，服务端发布号和 Git 提交号以各自的记录为准。

- 例如，2026-10-11 的政策导入是 `outputs/archive/policy-import/V4-20261011/`，2026-11-13 的批次是 `outputs/archive/policy-import/V6-20261113/`。
- 2026-08-26 的政策原文和清单在 `outputs/archive/policy-corpus/V1-20260826/`。脚本仍使用该批语料时，保留清单及它引用的正文。
- 2026-12-01 整理的旧核验和发布材料在 `outputs/archive/cleanup-history/V1-20261201/`，可继续按原文件名查找。
- 当前的训练、向量检索和团队本地环境使用固定目录。独立的本地工具在 `outputs/tools/`，样本在 `outputs/samples/`。
