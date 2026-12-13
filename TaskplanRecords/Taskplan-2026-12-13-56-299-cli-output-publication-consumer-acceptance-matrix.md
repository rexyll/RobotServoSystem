# 56.299 — CLI checkpoint 与结果文件跨阶段故障状态矩阵

**状态：COMPLETED（证据整合与文档归档；未改生产代码）**

## 完成内容

- 将 56.283–56.298 已验证的 checkpoint 完成、结果文件发布、replace、parent-directory fsync、close 与路径移动故障场景统一为 S0–S7 状态矩阵。
- 区分未发布、旧结果保留、新结果可见但目录持久性未确认、目录同步成功但 close 报错、提交到 displaced directory、并发 last-writer-wins。
- 汇总消费者对 CLI 返回 0 / 非零的检查要求和 checkpoint 恢复规则。
- 明确单文件原子 replace 不构成 checkpoint 与结果文件之间的跨文件事务，也不提供输出路径级 writer 互斥。
- 复用并引用已有测试名和 56.285–56.288 的既有审查记录；不新增重复测试。

## 主要结论

- CLI 返回非零时，结果路径可能是旧文件、没有文件、已替换的新文件或因父目录移动而位于 displaced directory；不能只靠返回码或 basename 存在性判断。
- replace 前失败通常保留旧文件；replace 后目录 fsync 失败则新文件可能已经可见但崩溃持久性未确认。
- checkpoint COMPLETED 与结果发布是两个先后独立的原子提交对象。
- 当 checkpoint 可验证且状态为 COMPLETED，优先以相同运行定义/ checkpoint / 输出路径重启 CLI，复用缓存并完成结果发布。
- 需要保留多次运行历史时，应使用每次运行唯一的输出路径；不同 checkpoint 共享同一输出路径时接受 last-writer-wins 风险。

## 归档资源

- 报告：`01_基础知识与术语/01.01_补充研究_56.299_CLIcheckpoint与结果文件跨阶段故障状态矩阵及消费者验收规则.md`
- CSV：`resources/datasets/servo-cli-checkpoint-output-publication-state-matrix-56-299.csv`
- CSV template：`resources/templates/servo-cli-checkpoint-output-publication-state-matrix-template.csv`
- 方法：`resources/webpages/servo-cli-checkpoint-output-consumer-acceptance-method-2026.md`
- 流程：`resources/diagrams/servo-cli-checkpoint-output-publication-state-matrix-56-299.mmd`

## 不变项

未修改生产实现、测试、checkpoint v2、lock metadata v1、flock、durability policy、默认 interval=5、CLI 参数或 `Taskplan.md` 原始整体计划。V1.0 冻结基线 23/269 不变，只使用 main。

## 数据集校验修正

- 回读 CSV 后发现 S3–S5 三行字段映射/列数错误；已在提交 `6a8dfd53851565af8ec05ee972f11c839327f16e` 修复。
- 最新回读确认表头 12 列，8 条状态数据均为 12 列；字段顺序与报告中的状态矩阵一致。
