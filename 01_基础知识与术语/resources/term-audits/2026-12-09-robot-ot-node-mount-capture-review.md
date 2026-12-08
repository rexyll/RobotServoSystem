# 术语审查 — 56.178 Linux 节点容器进程与挂载命名空间只读采集

日期：2026-12-09

| 术语 | 本专题使用 | 边界 |
|---|---|---|
| PID 1 baseline | 读取可见 /proc/1 的 host view | 必须独立证明 PID 1 确为目标节点 init |
| Process starttime | /proc/PID/stat 字段 22 | 检测采集期间 PID 重用，不是身份认证 |
| Mount namespace | 指定 PID 可见的挂载列表 | 不等同宿主机初始 namespace |
| /proc/PID/root | 目标进程 root 文件系统视图 | 不证明 CSI 后端卷或 host 路径映射 |
| Container ID hash | runtime ID 的 SHA-256 | 原始 ID 不输出；hash 仍是稳定伪名 |
| cgroup ID observation | 从 cgroup 文本查找 runtime ID 候选 | NOT_OBSERVED 不表示失败 |
| st_dev separation | 报告路径设备与采集目标设备不同 | 仅为本地防误写，不是独立故障域 |

## 审查结论
- 不执行 setns/nsenter、mount/umount、kubectl、crictl、CRI gRPC 或 CSI RPC。
- Pod/Node/container/PID 关系必须来自操作人员提供的独立证据。
- container mountPath 与 host target path 分别采集，不做相等/前缀推断。
- 不读取 cmdline/environment/Secret，不导出原始 cgroup、container ID、mount source/root。
- 输出固定 NODE_VIEW_CAPTURE_ONLY_NO_READINESS_VERDICT，production_release_authorized=false。
- CI 合成 procfs fixture 不代表真实节点或 CSI 现场验证。
