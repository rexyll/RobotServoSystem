# Taskplan 2026-12-13 — 56.305 checkpoint 恢复只读预检

## 完成内容
- 审查生产 checkpoint v2 loader，确认 _load_or_create_checkpoint 会将状态改为 IN_PROGRESS 并递增 resume_count，不适合直接用于只读预检。
- 新增独立预检工具：只读读取输入与 checkpoint；要求已有 lock sidecar，使用非阻塞共享 flock；不创建/修改 sidecar。
- 复用生产实现的 canonical integrity、run/source/environment fingerprint、schedule、seed、replicate cache 与 RNG state 校验。
- 输出 RESUME_ELIGIBLE / RESUME_INCOMPATIBLE / RESUME_UNCERTAIN 三态，并固定声明 read_only=true、restore_executed=false。
- 新增 4 项单元测试、结果 schema、策略 CSV、审计模板、流程图和研究报告。
- CI 增加单测、schema JSON 检查及重映射恢复副本上的预检 smoke。

## 验证边界
- 当前仅建立预检资格判定；尚未调用生产 loader 执行实际恢复。
- CI synthetic fixture 不代表物理电机、HIL、真实掉电或跨主机锁验证。
- 未修改 checkpoint v2 schema、生产 loader、checkpoint protocol、默认 checkpoint interval 或 V1.0 23章/269任务冻结基线。
