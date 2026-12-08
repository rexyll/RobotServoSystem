# 术语与证据边界审查：56.176 Kubernetes CSI 离线只读盘点适配器

审查日期：2026-12-09

- PersistentVolumeClaim (PVC)：命名空间级请求对象；通过spec.volumeName或PV claimRef与PersistentVolume关联。
- PersistentVolume (PV)：集群级卷对象；CSI source中的driver和volumeHandle可用于识别底层卷映射。volumeHandle属于后端标识，报告只保存哈希。
- StorageClass：集群级存储制备类，provisioner/reclaimPolicy/volumeBindingMode/mountOptions/parameters位于对象顶层，不是spec子对象。
- CSIDriver：集群级对象，spec描述Kubernetes如何与驱动配合；不是完整CSI Controller/Node RPC capability登记表。
- CSINode：节点级对象，spec.drivers标记节点注册的driver名称；不能单独证明特定PV在该节点已成功挂载。
- VolumeSnapshot：命名空间级快照对象，通常以PVC作为动态快照source；status.readyToUse只代表API控制面状态。
- VolumeSnapshotContent：集群级对象，与VolumeSnapshotRef关联，包含底层driver/source/snapshot引用；报告只保留handle的SHA-256。
- VolumeSnapshotClass：集群级对象，driver/deletionPolicy/parameters位于对象顶层；Delete/Retain对象删除策略不能作为不可变备份证明。
- VolumeGroupSnapshot：多卷快照API对象；CRD/对象/sidecar版本仅是声明性线索，必须再核对CSI driver实现和group controller RPC。
- resourceVersion：Kubernetes对象/list API的版本元数据；本工具逐导出保留原始list resourceVersion，但不声称不同kind的分次get是原子快照。
- accessModes：卷匹配与挂载能力声明，不等同文件系统chmod/ACL/只读挂载标志或应用单写者保证。

严格禁止的推断：
1. CSIDriver对象存在，不等于驱动实现Snapshot或VolumeGroupSnapshot全部RPC。
2. CRD存在，不等于snapshot-controller、external-snapshotter和CSI driver版本/配置都支持该功能。
3. VolumeSnapshot readyToUse=true，不等于application-consistent，也不等于Collector bbolt恢复和事件对账通过。
4. VolumeSnapshotClass deletionPolicy=Retain，不等于异站点、异账号、不可变或独立删除管理域备份。
5. PVC/PV accessModes不能代替真实mount、UID/GID、POSIX permissions、quota、fsync和主机侧文件系统盘点。
6. 多个kubectl get JSON文件不是同一时点原子快照；逐文件resourceVersion/hash/mtime仅改善可追溯性。
7. 离线fixture单测通过不代表真实cluster RBAC、CRD、CSI driver、snapshot RPC或存储恢复经过验证。

审查结论：此工具的决策只限INVENTORY_ONLY_NO_READINESS_VERDICT；production_release_authorized始终false。
