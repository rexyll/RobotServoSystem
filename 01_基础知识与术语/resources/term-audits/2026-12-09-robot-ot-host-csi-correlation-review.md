# 术语审查 — 56.177 Linux主机与Kubernetes CSI跨层证据关联

日期：2026-12-09

| 术语 | 本专题定义/使用 | 审查重点 |
|---|---|---|
| volumeMount.mountPath | Pod中单个容器内的挂载路径 | 不是宿主机路径；按Kubernetes文档定义 |
| Node mount namespace | 节点上指定进程可见的挂载视图 | 不是所有进程共享的全局清单 |
| /proc/PID/mountinfo | 指定PID所在namespace的挂载表 | 需记录PID/namespace身份和采集时点 |
| CSI Node Stage/Publish | CSI节点侧卷准备/发布流程 | API对象不能替代driver实现与现场RPC证据 |
| Explicit mapping evidence | 从Pod/container挂载到宿主机目标卷的独立映射证据 | 工具只核验引用字段，不验证内容 |
| MATCHED_RECORDED_EVIDENCE | 输入字段全部关联成功且方法/引用/时间窗完整 | 不是挂载真实性、可靠性或准入PASS |

## 发现与控制
- 不允许以字符串比较或路径前缀推导container path = host path。
- 不允许把56.175当前进程mount namespace报告自动标注为host初始namespace。
- 不允许把CSINode driver注册等同于实际CSI NodeStage/NodePublish成功。
- 输出必须保持CORRELATION_ONLY_NO_READINESS_VERDICT及production_release_authorized=false。
- CI只能验证合成报告/CSV关联代码，不能提供真实节点身份、CRI或CSI现场证据。
