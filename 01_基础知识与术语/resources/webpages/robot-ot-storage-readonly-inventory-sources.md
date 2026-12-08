# Robot OT Linux目标卷只读盘点来源摘要

核验日期：2026-12-08。

## SRC-01-0956 — Python 3.12 os.statvfs
URL: https://docs.python.org/3.12/library/os.html#os.statvfs

- statvfs返回文件系统块大小、总块/空闲块、非特权用户可用块、文件项/inode总量与可用量以及mount flags。
- 工具分别记录free bytes与available bytes for unprivileged users，避免把二者混为一谈。
- statvfs返回的是文件系统视角数据，不自动包含project/user/container/storage-provider quota。

## SRC-01-0957 — Linux /proc/self/mountinfo
URL: https://www.kernel.org/doc/html/latest/filesystems/proc.html#proc-pid-mountinfo

- mountinfo按mount ID、parent、major:minor、root、mount point、mount options、optional fields和分隔符之后的filesystem/source/super options描述当前进程mount namespace。
- 工具按最长前缀匹配目标路径，并解码内核定义的八进制空格/制表符/换行符/反斜杠转义；保留未知optional fields。
- mountinfo反映当前进程的挂载命名空间，不保证与宿主机全局命名空间完全一致。

## 复用来源

- SRC-01-0953 — NIST SP 1339 OT Backup Quick Start Guide：现场备份盘点、演练和责任人复核背景。
- SRC-01-0954 — Kubernetes CSI external-snapshotter / Volume Group Snapshot：本机只读探针无法发现CSI/provider API支持、卷组快照语义。
- SRC-01-0949 — OpenTelemetry Collector Contrib File Storage Extension：file_storage本地bbolt目录、版本、权限与fsync语义需结合实际Collector版本审查。

所有实际盘点应在目标Linux主机运行；为反映目录访问权限，应由运维在实际Collector service identity上下文执行。该工具不执行写入测试，不证明写入耐久性、fsync、配额、CSI、快照、bbolt恢复或生产OT安全。
