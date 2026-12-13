# checkpoint 可信备份与人工恢复审计模板（56.324）

## 备份建立
- 主 checkpoint 路径：
- 备份路径：
- 生成时状态 / resume_count / attempt 数：
- 备份 SHA-256 / 文件大小：
- run-definition fingerprint：
- source fingerprint：
- Python 环境：
- 证据清单存放位置及访问控制：

## 损坏与拒绝
- 主文件损坏方式：
- 主文件 loader 拒绝结果：
- 备份副本损坏方式：
- 证据清单校验结果：
- 备份 loader 拒绝结果：
- 结果文件是否保持未发布：

## 人工恢复
- 操作者 / 审批记录：
- 恢复前再次校验 SHA-256：
- run-definition / source / environment 是否匹配：
- 生产 loader 是否接受：
- 恢复后的 resume_count：
- 备份原件是否保持只读/不变：

## 续算验证
- 最终状态：
- attempt 数：
- attempt_records 与基线是否一致：
- RNG state 与基线是否一致：
- observed fit 与基线是否一致：
- Bootstrap statistic count 是否一致：

## 风险与限制
- 证据清单是否独立保护：
- 是否使用数字签名/外部可信存储：
- 备份是否异机/异域：
- 是否经过实际恢复演练：
