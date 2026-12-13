# Taskplan-2026-12-13 — 56.301 CLI 独立运行目录唯一化与结果归档规范

## 任务目标

基于 56.300 双进程共享输出竞争结果，制定并实现可重复使用的独立运行目录分配规范，隔离输入快照、checkpoint、输出和日志。

## 执行内容

- 新增标准库工具 prepare_servo_run_directory.py，使用 UTC timestamp + sanitized case slug + random suffix 生成运行目录名。
- 使用 exclusive mkdir 进行最终名称碰撞检查；创建 input/checkpoint/output/logs/metadata 五个子目录。
- 保存输入 JSON 原始字节快照，计算 SHA-256，并写入 versioned run.json manifest。
- 明确 run_directory_id 与 bootstrap replicate run_id 不同，避免字段语义混淆。
- 新增 manifest v1 JSON Schema、8 项单元测试、CI 单测与分配器 smoke 验证。
- 增加目录布局 CSV、清单模板、方法说明、Mermaid 图、首次运行 shell 示例和研究报告。

## 验收要求

1. 输出目录名称唯一性由 exclusive mkdir 保证，而不是依赖随机后缀没有碰撞。
2. 相同 case 和时间重复分配可生成不同目录。
3. 碰撞时可安全换名重试，不覆盖既有 run directory。
4. 输入快照逐字节一致，SHA-256 与原始输入字节匹配。
5. checkpoint/output 父目录预先存在，原 CLI 可直接使用分配结果。
6. POSIX 权限测试验证目录 0700、输入快照与 manifest 文件 0600；日志由启动器创建，需设置 `umask 077` 才保证 0600。
7. 同一次运行恢复时重用相同 run directory；不得重新分配。
8. manifest 不被描述为 checkpoint/output 跨文件事务。

## 验证状态

- 新工具和单元测试已提交到 main。
- CI 最终状态待新 workflow run 验收后补录。

## 不变项

- 仓库：rexyll/RobotServoSystem。
- 分支：main。
- 原 CLI 覆盖语义不变。
- checkpoint schema v2、lock metadata v1、durability policy、默认 interval=5 不变。
- V1.0 冻结基线：23 个一级章节 / 269 个二级任务。
- 根 Taskplan.md 原始整体计划不修改。
