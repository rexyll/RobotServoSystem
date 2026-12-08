# 56.178 Linux 节点容器进程与挂载命名空间只读采集：来源摘要

访问日期：2026-12-09。来源用于解释 Linux procfs 与 Kubernetes CRI 的边界；实际 Node/Pod/container/PID 映射必须由目标环境独立证据建立。

## SRC-01-0965 — Linux proc_pid_root(5)
- URL：https://man7.org/linux/man-pages/man5/proc_pid_root.5.html
- 核验：/proc/PID/root 指向目标进程 root directory，提供目标进程所见 filesystem view（包括 namespace 与 per-process mounts）；访问受到 ptrace 权限检查约束。
- 用途：由调用进程读取目标进程 root 下路径的 stat，而不执行 setns/nsenter。
- 限制：不会自动解释宿主机路径如何映射到容器路径，也不证明 CSI 后端卷身份。
- 等级：E1，Linux man-pages。

## SRC-01-0966 — Linux proc_pid_stat(5)
- URL：https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html
- 核验：字段 22 starttime 表示进程启动后经过的 clock ticks。
- 用途：采集前后比对 PID 1 与目标 PID 的 starttime，检测 PID 复用或进程生命周期变化。
- 限制：不是进程身份认证，仍需 CRI/Pod UID 独立映射证据。
- 等级：E1，Linux man-pages。

## SRC-01-0967 — Kubernetes Container Runtime Interface (CRI)
- URL：https://kubernetes.io/docs/concepts/containers/cri/
- 核验：CRI 是 kubelet 与容器运行时之间的插件协议接口。
- 用途：说明 container PID 需通过目标 runtime 批准的只读 inspection 获取；采集器不调用 CRI。
- 限制：不同 runtime 的扩展 inspection 信息不能假设为标准字段。
- 等级：E1，Kubernetes 官方文档。

## 复用
- SRC-01-0963：Kubernetes volumeMount/mountPropagation。
- SRC-01-0964：Linux mount namespace/proc_pid_mountinfo。
