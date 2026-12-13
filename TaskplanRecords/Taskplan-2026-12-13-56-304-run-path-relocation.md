# Taskplan Record — 2026-12-13 — 56.304 Run Path Relocation and Evidence Validation

## 完成内容
- 新增独立恢复路径重映射工具：从 56.303 的恢复副本创建新的 relocated run directory。
- 要求存在安全 lock sidecar 并持有非阻塞独占 flock；拒绝符号链接、特殊文件、多硬链接和目标冲突。
- 校验 run manifest、输入 JSON SHA-256、checkpoint v2 COMPLETED 状态与 checkpoint 内部 integrity_sha256。
- integrity_sha256 使用 checkpoint 生产实现相同的 canonical JSON SHA-256 规则验证。
- 仅重写 relocated copy 的 output/result.json checkpoint_path；不修改 checkpoint payload、manifest 输入摘要、原恢复副本或原始归档源。
- 生成 relocation record，记录旧/新绝对路径、输入和 checkpoint 摘要、清单摘要及验证状态。

## 测试与 CI
- 新增 6 项单元测试，覆盖成功路径、源目录不变、checkpoint 完整性失败、输入摘要失败、活动锁、目标冲突和符号链接。
- CI 增加路径重映射单测，并在归档恢复 smoke 后运行实际路径重映射 smoke。
- 成功状态只表示路径和证据验证通过；production_resume_validated 固定为 false。

## 边界
- 不启动生产恢复加载器，不声称跨版本/跨环境续跑能力。
- 不改动 checkpoint payload/schema、root Taskplan.md、V1.0 冻结基线。
- 不删除源目录，不覆盖现有目标，不执行物理伺服/HIL 验证。

## CI 修正记录
- 初次 smoke 暴露归档恢复副本的 output 仍指向原始运行目录，不能错误地要求其先指向恢复目录。
- 修正为从归档 output 读取原始绝对 checkpoint_path，校验路径结构与 run ID，再显式映射到新目录。
- 修正后的 CI run #49094104968 全部 jobs 成功；归档、恢复、路径重映射 smoke 均通过。
