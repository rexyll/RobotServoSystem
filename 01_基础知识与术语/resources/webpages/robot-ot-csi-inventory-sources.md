# Robot OT Kubernetes CSI 与 VolumeSnapshot 离线盘点来源摘要

核对日期：2026-12-09。以下均为 Kubernetes 官方文档或 Kubernetes CSI 项目文档；目标集群版本与驱动支持仍需现场核对。

## SRC-01-0958 — Kubernetes Persistent Volumes and Claims
URL: https://kubernetes.io/docs/concepts/storage/persistent-volumes/

- 用于 PVC/PV 绑定、volumeMode、accessModes 和 CSI volume 约束。
- Kubernetes 文档明确说明 accessModes 用于 PV/PVC 匹配及挂载约束，但除 ReadWriteOncePod 等特定情形外，accessModes 不能简单视为挂载后的文件系统写保护机制；实际只读性仍需核对 Pod volumeMount、文件系统和权限。
- 适配器记录 claimRef、bound PV、phase、capacity、accessModes 和 volumeMode；不把 accessModes 作为 POSIX 权限验证。

## SRC-01-0959 — Kubernetes Storage Classes
URL: https://kubernetes.io/docs/concepts/storage/storage-classes/

- StorageClass 的 provisioner、parameters、reclaimPolicy、allowVolumeExpansion、mountOptions 和 volumeBindingMode 是理解动态制备、绑定和挂载的重要对象字段。
- reclaimPolicy 默认可为 Delete；volumeBindingMode 的 Immediate/WaitForFirstConsumer 会影响绑定与调度时序。
- 适配器保留 provisioner、reclaimPolicy、volumeBindingMode、mountOptions 和参数键；参数值在报告中省略。

## SRC-01-0960 — Kubernetes CSIDriver and CSINode API
URLs:
- https://kubernetes.io/docs/reference/kubernetes-api/storage/csi-driver-v1/
- https://kubernetes.io/docs/reference/kubernetes-api/storage/csi-node-v1/

- CSIDriver 描述集群级 CSI driver 的 Kubernetes 行为，例如 attachRequired、podInfoOnMount、fsGroupPolicy 等。
- CSINode 持有节点上注册的 CSI driver 信息；用于将 Pod 调度节点与 CSI driver 注册状态关联。
- 两类对象不完整列出 CSI Controller/Node 所有 RPC capability；不能据此宣称驱动具备快照、卷组快照或恢复能力。

## SRC-01-0961 — Kubernetes Volume Snapshots and Volume Snapshot Classes
URLs:
- https://kubernetes.io/docs/concepts/storage/volume-snapshots/
- https://kubernetes.io/docs/concepts/storage/volume-snapshot-classes/

- VolumeSnapshot 通过 source PVC 和 VolumeSnapshotClass 描述快照请求；controller 创建/关联 VolumeSnapshotContent。
- VolumeSnapshotContent 包含 driver、deletionPolicy、snapshot/source volume handle 和对应 VolumeSnapshotRef 等关联信息。
- VolumeSnapshotClass 包含 driver、deletionPolicy、parameters；Delete/Retain 影响绑定 Kubernetes 快照对象删除时的底层对象处理，不等同异地/不可变备份策略。
- readyToUse 是 Kubernetes snapshot 状态字段，不单独证明应用一致性或恢复完整性。

## SRC-01-0962 — Kubernetes CSI external-snapshotter and Volume Group Snapshot
URLs:
- https://kubernetes-csi.github.io/docs/external-snapshotter.html
- https://kubernetes-csi.github.io/docs/group-snapshot-restore-feature.html
- https://github.com/kubernetes-csi/external-snapshotter

- external-snapshotter sidecar 观察 Kubernetes snapshot API 对象并调用 CSI snapshot RPC；卷组快照需要对应 VolumeGroupSnapshot API、sidecar/controller 部署支持以及驱动的 group controller service/RPC capability。
- 对多卷同一时间点快照能力，必须按目标 Kubernetes、CRD、snapshot-controller、external-snapshotter 和 CSI driver 版本核对。仅观察 CRD 或 snapshotter 镜像不足以证明驱动已支持并成功执行 group snapshot。
- 适配器只提取对象/CRD/sidecar 声明性信息，把 volume group snapshot capability 固定标记为 NOT_PROVEN。

## 复用来源

- SRC-01-0953 — NIST SP 1339 OT Backup Quick Start Guide：目标环境备份/演练与责任人复核。
- SRC-01-0954 — Kubernetes CSI external-snapshotter / Volume Group Snapshot：多卷快照及 driver capability 边界；本专题扩展细分。
- SRC-01-0956/0957 — Python statvfs / Linux mountinfo：与 56.175 主机侧只读盘点关联。
- SRC-01-0949 — OpenTelemetry Collector Contrib File Storage Extension：Collector file_storage 组件和版本边界。
