# 56.177 Linux主机与Kubernetes CSI跨层证据关联：来源摘要

访问日期：2026-12-09。本文记录跨层关联所依据的公开官方文档。项目输入报告、映射CSV和现场证据不属于这些公开来源。

## SRC-01-0963 — Kubernetes Volumes / Pod volumeMount / Mount propagation
- URL: https://kubernetes.io/docs/concepts/storage/volumes/
- 核验内容：Pod使用spec.volumes定义卷，在每个容器的volumeMounts中分别指定容器内挂载位置；Kubernetes文档将mountPath定义为容器文件系统中的路径；mountPropagation控制主机与容器之间后续挂载事件的可见性，默认None，不应假定所有容器挂载都传播回主机。
- 本专题用途：证明container mountPath不能直接当作node/host path；映射需独立节点侧证据。
- 边界：文档概念不能替代目标Kubernetes版本、容器运行时、CSI driver和实际节点mount namespace的现场证据。
- 核验等级：E1，Kubernetes官方文档。

## SRC-01-0964 — Linux mount namespaces and /proc/PID/mountinfo
- URL: https://man7.org/linux/man-pages/man7/mount_namespaces.7.html
- URL: https://man7.org/linux/man-pages/man5/proc_pid_mountinfo.5.html
- 核验内容：mount namespace隔离进程可见的挂载列表；/proc/PID/mountinfo视图对应指定进程所在的mount namespace，提供mount ID/parent、major:minor、root、mount point、mount options、filesystem和mount source等信息。
- 本专题用途：限定56.175运行进程的mountinfo观察范围；不同namespace不能默认视作同一挂载视图。
- 边界：必须在目标节点上选择正确进程/namespace采集；只读mountinfo不能单独建立容器mount与PV/CSI volume的映射，也不证明持久性或fsync。
- 核验等级：E1，Linux man-pages项目文档。

## 复用来源
- SRC-01-0957：Linux内核文档 /proc/PID/mountinfo；复用其当前进程mount namespace边界。
- SRC-01-0958：Kubernetes Persistent Volumes and Claims；复用PVC/PV绑定语义。
- SRC-01-0960：Kubernetes CSIDriver/CSINode API；复用driver/node注册信息边界。


## 56.179 复核补充
- Kubernetes Volumes文档对 mount propagation 提醒：该低层功能在不同volume类型上的工作一致性有限，文档建议仅对 hostPath 或 memory-backed emptyDir 使用。56.179只核对API export记录值，不证明CSI卷类型或当前runtime的传播实际行为。
- URL：https://kubernetes.io/docs/concepts/storage/volumes/
- 核验日期：2026-12-09；E1（Kubernetes官方文档）。
