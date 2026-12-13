# 跨平台数值一致性审计记录模板

## 运行标识
- 任务编号：
- Git commit：
- Workflow run URL：
- Runner OS / image：
- Python implementation / version：
- CPU architecture：
- byteorder / float_info：
- libc / math runtime：

## 输入与计算
- 热模型输入文件及 SHA-256：
- Bootstrap 输入文件及 SHA-256：
- 随机种子：
- 生产计算入口：
- checkpoint 是否支持：
- checkpoint format / run fingerprint：

## 比较结果
| Section | Numeric fields | Bitwise equal | Tolerance equal | Max abs diff | Max scaled rel diff |
|---|---:|---:|---:|---:|---:|
| thermal | | | | | |
| bootstrap | | | | | |

- 相对容差：
- 绝对容差：
- 字段集合是否一致：
- 首个不一致字段及其 float.hex()：

## Checkpoint 恢复
- 锁机制可用性：
- 保存/恢复是否通过：
- status / resume_count：
- RNG state 摘要：
- 平台间摘要是否一致：

## 结论边界
- 已验证的平台/版本/输入：
- 位级一致的字段范围：
- 仅容差一致的字段范围：
- 不支持的平台或路径：
- 未覆盖的 CPU/libm/Python 版本：
- 是否涉及真实硬件/HIL（不得由软件 CI 推断）：
- 是否建议调整生产环境指纹/schema/协议及依据：
