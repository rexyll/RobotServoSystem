# Python 版本与 CPU 架构数值复现审计模板

## 环境
- Workflow run / commit：
- Runner label / OS：
- Python implementation / full version：
- platform.machine()：
- byteorder / float_info：
- libc / math runtime：

## 输入
- 热模型输入及 SHA-256：
- Bootstrap 输入及 SHA-256：
- 随机种子：
- 生产计算函数：

## 数值比较
- 参考环境：
- 字段集合是否一致：
- 热模型字段数 / 位级相等数：
- Bootstrap 字段数 / 位级相等数：
- relative / absolute tolerance：
- 最大绝对差 / 最大缩放相对差：
- 首个差异字段及 float.hex()：

## Checkpoint
- 是否 POSIX 锁能力可用：
- 本地创建/保存/恢复是否通过：
- resume_count：
- RNG state SHA-256：
- 是否真正执行跨版本文件交接（是/否）：
- 若否，禁止宣称跨版本 checkpoint 迁移兼容：

## 结论
- 已覆盖的 Python 与 CPU 范围：
- 位级/容差结果：
- 不支持平台：
- 未覆盖的架构、运行时与硬件：
- 是否需要调整生产指纹/schema/协议及证据：
