# Taskplan Record — 2026-12-13 — 56.307

## 任务
checkpoint 锁文件身份替换、父目录路径变化与符号链接竞态专项验证。

## 完成内容
- 预检复用生产 checkpoint 路径、父目录和 sidecar 身份校验函数。
- 固定父目录 FD，使用 dir_fd 相对打开锁 sidecar，拒绝最终符号链接。
- 获取共享 flock 后复核锁 fd/path inode 与父目录 pathname identity。
- 增加锁 sidecar 符号链接、硬链接、打开后替换和父目录替换四项确定性测试。
- 扩展 preflight v1 输出 schema，记录 lock 与 parent device/inode。
- 增加研究报告、策略 CSV、审计模板和 Mermaid 流程图。

## 不变项
- 仅 main 分支；Taskplan.md 与 V1.0 23/269 冻结基线不修改。
- checkpoint v2 schema/protocol、lock metadata v1、durability policy、默认 interval=5 不修改。
- 不宣称跨主机/NFS/SMB、恶意同 UID/root 防护、HIL 或物理电机验证。

## 验证
CI Run #49099066142 success：Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 三个 jobs 全部通过；新增锁身份竞态测试与 schema 检查通过。
