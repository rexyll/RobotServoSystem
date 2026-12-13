# Taskplan Record — 2026-12-13 — 56.303 Run Archive and Restore Rehearsal

## 完成内容
- 新增完成态运行目录归档工具，要求已存在 lock sidecar 并在快照期间持有非阻塞独占 flock。
- 校验 manifest 输入 SHA-256、checkpoint/output 完成状态及 checkpoint_path 与源目录的一致性。
- 拒绝符号链接、非普通文件、多硬链接文件及归档目标冲突。
- 生成 TAR 归档、逐文件 SHA-256/字节数 JSON 清单及归档文件 SHA-256。
- 对归档成员进行路径/类型/清单/摘要校验，并提取到隔离目录完成逐文件字节复核。
- 保持源运行目录不变，不执行删除、重命名或写回。

## 测试与 CI
- 新增单元测试覆盖成功路径、源目录不变、活动锁、缺失锁、未完成 checkpoint、路径不匹配、符号链接及归档冲突。
- 在 FRACAS 验证 workflow 中增加归档工具单测和完成态目录 smoke。
- 恢复副本明确标记 BYTE_IDENTICAL_PATH_RELOCATION_REQUIRED，因为 output 中的 checkpoint_path 是源目录绝对路径，尚无路径重映射协议。

## 边界
- 不验证 checkpoint 内部 integrity_sha256 的规范化语义；逐文件 SHA-256 只保护归档字节。
- 不证明 NFS/SMB 跨主机锁、Windows ACL、断电持久性或物理伺服/HIL。
- 不自动清理源目录，不改动 Taskplan.md、V1.0 冻结基线或生产 checkpoint schema。
- 本任务的自动化验收以 GitHub Actions 最终成功记录为准。
