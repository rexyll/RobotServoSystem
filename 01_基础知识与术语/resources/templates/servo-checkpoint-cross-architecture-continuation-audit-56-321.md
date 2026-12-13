# checkpoint 跨架构续算审计模板（56.321）

## 环境
- 生产者 OS / CPU / Python：
- 消费者 OS / CPU / Python：
- Python implementation / random_state_version：
- checkpoint SHA-256（交接前）：

## 恢复
- loader 接受/拒绝：
- 恢复前状态 / 恢复后状态：
- resume_count：
- 已提交 replicate 前缀：
- 最终 replicate 数：

## 一致性
- RNG state 与本平台不中断基线：精确 / 容差 / 不一致
- attempt_records：精确 / 容差 / 不一致
- observed fit：精确 / 容差 / 不一致
- Bootstrap 统计量数量：
- 跨平台聚合结果：
- 比较容差及理由：

## 证据与限制
- CI run / artifact：
- checkpoint 更新行为：
- Python/OS/CPU/libm覆盖边界：
- 未覆盖的故障模式：
- 是否涉及HIL/实物：必须如实填写
