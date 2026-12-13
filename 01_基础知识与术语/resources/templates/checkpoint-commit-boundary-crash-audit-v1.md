# Checkpoint 原子提交边界异常退出审计模板（56.312）

- 日期 / CI run：
- OS / Python：
- 文件系统（若可识别）：
- checkpoint durability mode：
- 故障阶段：replace 前 / replace 后目录同步前
- 子进程退出码：
- 目标 checkpoint 当前可见版本：
- checkpoint 完整性摘要：
- replace 前旧 checkpoint 字节是否完全保留：
- 临时文件数量与命名：
- 恢复 loader 是否成功：
- 恢复后 resume_count：
- 旧版本 / 新版本是否可区分：
- 是否完成父目录同步（本任务注入后预期：否）：
- 可见性与持久性是否明确区分：
- 是否有系统重启 / 掉电测试（本任务预期：否）：
- 是否修改生产 schema / 协议 / 默认 interval（预期：否）：
- 结论与未覆盖风险：
