# 政策材料分类

分类器从政策标题和摘要推荐「正式政策」「征求意见稿」或「政策相关资料」。相关资料包含平台服务、标准参考、报道等。建议结果用于政策录入时的人工核验。

## 本地训练和复现

在项目根目录使用带 BGE 开发依赖的 Python 环境。另安装 `scikit-learn==1.8.0`，使用现有 BGE 模型缓存。训练对本地 MySQL `opc_platform` 仅读取，默认把模型、数据快照和评估结果写入 `outputs/policy-ml/`。

把 MySQL 密码放入当前终端的 `MYSQL_PWD`，训练时指定本机 MySQL 客户端和账号：

```powershell
python scripts/train_policy_classifier.py train --mysql C:/path/to/mysql.exe --mysql-user your-local-user
```

对已保存的数据做同口径复现时，可以直接传入快照。命令仍使用本地 BGE 模型缓存。

```powershell
python scripts/train_policy_classifier.py train --dataset outputs/policy-ml/dataset.json --output outputs/policy-ml-reproduced
```

使用训练生成的模型推荐材料性质：

```powershell
python -X utf8 scripts/train_policy_classifier.py predict --title "关于公开征求人工智能创业支持办法意见的公告" --summary "现就办法草案公开征求社会意见。"
```

输出中的 `scores` 是各类别的模型分数，`low_confidence` 表示最高分低于当前 0.70 的提示阈值。查看 `report.md` 了解结果。`evaluation.json` 保存交叉验证结果，包括可追溯到原材料的逐条预测、各类别表现和混淆矩阵。
