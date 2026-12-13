# Taskplan 2026-12-13 — 56.306 TOCTOU 与锁交接验证

## 完成内容
- 审查生产 CLI，确认其在恢复时重新获取 sidecar 排他 flock，并在锁内重新读取、校验 checkpoint；不使用只读预检返回的 Python 对象。
- 将只读预检共享 flock 持有至完整预检结束，避免读取结束到兼容性判定之间出现合作写入者更新。
- 增加 checkpoint 读取前后 device/inode 检查，记录 canonical SHA-256、device、inode、size。
- 增加排他 writer 锁竞争测试，以及预检后 checkpoint 原子替换、run fingerprint 不匹配时生产 loader 拒绝恢复测试。
- 扩展预检输出 schema 和 CI smoke 断言；新增研究报告、流程图、策略 CSV、审计模板。

## 验证边界
- 预检快照不是生产恢复授权令牌；生产 loader 再次读取与校验是最终门槛。
- 测试覆盖本机 POSIX flock 合作进程模型，不代表跨主机/NFS/SMB 租约或防御同 UID/root 恶意写入。
- 不修改 checkpoint v2 schema、生产恢复协议或 V1.0 章节/任务基线。

## CI 验证结果
- GitHub Actions Run #49097528747：success；Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 全部通过。
- 只读预检单测、结果 schema JSON 检查、恢复副本预检 smoke 全部通过。
