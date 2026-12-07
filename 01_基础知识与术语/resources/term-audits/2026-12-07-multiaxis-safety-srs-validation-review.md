# 56.147 多轴机器人 SRS 与分层验证术语审查

日期：2026-12-07

| 术语 | 本专题统一口径 | 防止混淆 |
|---|---|---|
| SRS（Safety Requirements Specification） | 针对安全功能形成、审批、分配和维护的安全需求规范 | 不是普通产品需求列表，也不能只有功能名称 |
| Safety function | 为实现/维持安全状态、降低风险而定义的功能 | 不等同于单个安全设备或某条状态信号 |
| PLr | 依据所选 ISO 13849 风险评估流程为安全功能确定的 required Performance Level | 不能由驱动器证书、供应商宣传或模板默认给出 |
| SIL | IEC 61508/IEC 62061 体系下的安全完整性等级方法/目标 | 不与 PL 标签直接换算；按选定标准体系记录 |
| PDS(SR) | IEC 61800-5-2 中的 safety-related power drive system | 是驱动系统子系统证据，不是完整机器人应用认证 |
| SRP/CS | ISO 13849 体系中的 safety-related parts of control systems | 不等同于整台机器/机器人单元 |
| Verification | 检查设计输出是否满足相应设计输入/规定要求 | 不自动等同于集成后的功能验证 |
| Validation | 通过分析/测试等确认规定安全功能在预期应用中满足要求 | 不应仅以单元测试、代码审计或产品型式试验替代 |
| Configuration baseline | 与某次验证结果绑定的 HW/FW/程序/参数/机械/工艺/测试配置身份集合 | SHA-256 不证明内容正确，也不能代替审批 |
| Independent review | 与实现/测试活动职责适当分离的复核/验证角色 | 不能仅把同一人换一个签名字段视为独立性满足 |
| Multiaxis safe state | SRS 对一组指定轴、外部轴、工具/负载和机械保持所定义的可接受终态 | 所有驱动器 STO 不必然等于机器人静止、保持或人员安全 |
| Proof test / periodic test | 按适用标准、产品说明和项目计划定义的周期性检查/测试 | 不得随意设定通用周期或用软件状态检查代替要求的物理测试 |
| Change impact analysis | 对硬件、软件、安全参数、几何、工具、布局和模式变化影响范围的系统分析 | 不能只检索直接改动文件而漏掉共享依赖/下游验证 |

## 治理结论

- 复用已有 PL、SIL、SRS、PFH、SRP/CS、PDS(SR)、STO、SS1、FSoE、验证/确认等词项，不为重复概念新建 RBS-TERM ID。
- 在文档和数据表中区分 risk assessment、design verification、subsystem validation、robot/cell application validation、independent assessment 和 certification。
- “pass”必须与需求、批准的测试计划、目标配置、原始记录、审查者和批准引用关联；自动化结构审计只是一种质量门。
