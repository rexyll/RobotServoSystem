# Taskplan Record — 2026-12-13 — 56.302 Run Directory Lifecycle and Retention

## 完成内容
- 实现只读运行目录生命周期盘点器，不执行删除、移动、压缩或写回。
- 以 checkpoint sidecar 非阻塞 flock 识别当前活动锁；锁状态不确定时 fail closed。
- 区分未启动、可恢复/空闲、完成、完成证据不一致、活动锁及未知状态。
- 完成态同时要求 checkpoint 与 output 为 COMPLETED，且 output checkpoint_path 指向本目录 checkpoint。
- 规定完成态 30 天、未启动/中断态 90 天仅进入人工审查；不自动清理。
- 增加输出 schema、CSV 策略数据、审计模板、方法说明、状态图和研究报告。

## 验收
- 10 项 lifecycle inventory 单元测试。
- CI 增加 lifecycle 单测与完成态目录只读 smoke。
- mutated=false 和顶层 read_only=true 为工具输出约束。
- 归档策略要求停止运行、复制完整目录、生成逐文件 SHA-256 清单、验证归档副本并记录审计。
- Lifecycle 10 项单测及真实完成态运行目录只读 smoke 已在 CI 通过；Windows 能力探测与 macOS 目录同步 job 通过。完整 Linux workflow 尚在执行 checkpoint benchmark 后续步骤，最终结论以 run 49091524381 为准。

## 边界
不实现自动 prune，不删除 lock sidecar，不改变 checkpoint schema/CLI 行为；flock 只是瞬时协作锁观察，不覆盖跨主机、NFS/SMB、Windows ACL 或掉电验证。
