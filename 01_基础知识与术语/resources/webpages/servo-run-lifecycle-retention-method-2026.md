# Servo Run 生命周期盘点与保留策略（56.302）

## 安全原则

本工具只读盘点，不删除、不移动、不压缩、不改写任何 run directory 文件。本版本明确不提供自动 prune。

## 状态识别

- ACTIVE_LOCKED：观察到 checkpoint sidecar 的内核 flock 被持有。运行中不得归档或清理。
- LOCK_STATE_UNCERTAIN：平台不支持 flock、锁文件不安全或探测失败。按未知处理，不得清理。
- ALLOCATED_OR_NOT_STARTED：manifest 有效、checkpoint 尚不存在且无锁。可能是未启动，也可能是启动前崩溃，只能人工审查。
- INTERRUPTED_OR_IDLE：checkpoint 为 IN_PROGRESS 且当前未观察到锁。可能是中断任务或刚退出的可恢复任务，不能自动删除。
- COMPLETED：checkpoint 为 COMPLETED，output JSON 可解析且报告 COMPLETED，且 output checkpoint_path 与本运行目录 checkpoint 路径一致。
- COMPLETION_INCONSISTENT：checkpoint 已完成但输出缺失、不可解析、状态不一致或引用路径不一致。先复核提交边界，不归档。
- UNKNOWN：manifest 或证据无效。保留并人工调查。

锁文件 sidecar 是持久互斥对象；其存在不代表锁仍被持有，其未被持有也不代表目录可以删除。盘点器只读打开现有 sidecar 并尝试非阻塞 flock，绝不创建或删除 lock 文件。该观察是瞬时状态；本工具不授权后续删除。

## 默认保留审查阈值

| 状态 | 默认审查阈值 | 处理 |
|---|---:|---|
| COMPLETED | 30 天 | 先归档，再独立验证归档 |
| INTERRUPTED_OR_IDLE | 90 天 | 保留 checkpoint，人工判断是否恢复或归档 |
| ALLOCATED_OR_NOT_STARTED | 90 天 | 确认无人使用后再归档 |
| ACTIVE_LOCKED | 永不进入清理候选 | 不触碰 |
| LOCK_STATE_UNCERTAIN / UNKNOWN / COMPLETION_INCONSISTENT | 无自动阈值 | 人工调查并保留 |

天数从 manifest 创建时间起算，只是审查时间，不是自动删除时间。实际项目可按数据价值、法规、存储成本调整，但不得把时间阈值作为运行状态证明。

## 归档建议

归档前应停止并确认没有进程持有 checkpoint 锁；复制整个 run directory，包括 input、checkpoint、lock sidecar、output、logs、manifest。归档包之外生成 SHA-256 清单，对归档副本执行完整性验证并记录归档位置、验证时间和操作者。不要在活动目录内写入 archive 标记，也不要在归档未验证前删除源目录。

checkpoint integrity_sha256 用于检测结构化内容篡改，不等于外部归档副本的文件级摘要。归档应对每个文件计算 SHA-256，并保存相对路径、字节数和摘要。复制过程中应确保运行已停止；普通文件复制不能形成活动运行的一致快照。

## 使用

~~~bash
python 01_基础知识与术语/resources/tools/inspect_servo_run_lifecycle.py --runs-root ./servo-runs --completed-retention-days 30 --incomplete-retention-days 90 > lifecycle-inventory.json
~~~

输出含 read_only=true、状态、锁观察、创建时间、审查阈值和建议。工具不执行建议动作。请将盘点 JSON 放到受控的独立审计位置，不要放回待盘点目录。

## 边界

flock 仅在支持的平台和同一协作锁协议内有效；这是瞬时探测，不是永久租约。NFS/SMB、跨主机进程、Windows 原生 ACL、恶意同 UID 进程、掉电一致性与物理伺服/HIL 不在本轮验证范围。
