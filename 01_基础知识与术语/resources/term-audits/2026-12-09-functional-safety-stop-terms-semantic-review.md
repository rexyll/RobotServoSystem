# 56.187 机器人伺服功能安全停止子功能与机器停止类别语义审查

- 日期：2026-12-09
- 归属：01.01「基本概念与定义」
- 范围：RBS-TERM-1398～1407
- 基线：V1.0任务基线冻结；所有term_id保留。

## 1. 审查发现

本轮发现：
1. RBS-TERM-1398可能把故障注入记录能力误读为安全功能本身；
2. IEC 61800-5-2新合并版使用“safety sub-function”术语，需要更新定义边界；
3. SS1-t/SS1-r和SS2-t/SS2-r是实现变体，不是同义别名，且时间控制不等于实际减速斜坡监控；
4. RBS-TERM-1404混淆Black-Channel Principle与FSoE协议；
5. RBS-TERM-1405的manual reset别名过宽；
6. RBS-TERM-1406混合安全功能响应时间与整机机械停止时间；
7. RBS-TERM-1407将stop category列表误放入abbreviation字段。

## 2. 标准版本核对

- IEC 61800-5-2:2016+AMD1:2026 CSV：IEC官方目录列Edition 2.1，2026-10-30发布；公开修订摘要说明将“safety function”统一为“safety sub-function”，并调整监控子功能/输出功能分类。该摘要不代替受控标准全文。
- IEC 60204-1:2016+AMD1:2021 CSV：官方目录列Edition 6.1，发布日期2021-09-15。
- ISO 13850:2015：官方目录仍标记Published、Edition 3；最近review/confirmation为2020；生命周期阶段90.92 “To be revised”。尚不能把未发布替代草案当作现行标准。

## 3. 术语治理决策

| ID | 审查结论 |
|---|---|
| 1398 | 定义为故障注入测试证据/时间关联能力；不作为安全功能或PL/SIL证明 |
| 1399 | STO阻止供应可产生转矩的能量；不主动制动、不保证静止、不等于电气隔离 |
| 1400 | SS1后转STO；明确SS1-t按时间转换、SS1-r监控减速斜坡 |
| 1401 | SS2后转SOS；明确SS2-t按时间转换、SS2-r监控减速斜坡 |
| 1402 | SOS在驱动能量保持时监测静止位置；与普通位置保持、机械抱闸、断电区分 |
| 1403 | SLS监控安全速度上限；超限后执行配置的安全反应；不等于普通软件限速 |
| 1404 | 更名Black-Channel Principle；FSoE为协议实例而非黑通道缩写 |
| 1405 | 清除manual reset过宽别名；急停复位不触发启动 |
| 1406 | 更名Safety Function Response Time；明确安全功能边界并与机械停止时间分离 |
| 1407 | 清空stop category 0/1/2非缩写式abbreviation；与PL/SIL和ISO 13849架构类别分开 |

## 4. 数学与时序边界

安全功能响应时间可按项目定义写成：
T_SFRT = t_safe_output_or_state − t_demand_recognized_at_defined_input_boundary。

具体组成需明确传感/滤波、逻辑、通信、驱动器响应，以及SS1/SS2的受控减速是否计入该子功能完成时间。整机机械停止时间/停止距离是另一测量对象；如果SS1/SS2的减速段已包含在功能完成时间中，系统级总时间预算不得再次重复叠加同一段。需按适用标准定义的时间边界开展最坏工况验证和测量不确定度分析，普通网络周期/平均延迟/日志时间戳不构成充分证据。

## 5. 关键来源与边界

- SRC-01-0790：IEC 61800-5-2:2016+AMD1:2026 CSV Edition 2.1；官方目录与修订摘要。具体条文仍须查受控标准。
- SRC-01-0791：IEC 61784-3:2021+AMD1:2024 CSV，功能安全通信profile和black-channel边界。
- SRC-01-0792：IEC 62061机器安全相关控制系统设计/集成/验证。
- SRC-01-0793：IEC 60204-1机器电气设备及停止类别边界。
- SRC-01-0794：ISO 13850:2015版本/状态元数据；当前生命周期“To be revised”。
- SRC-01-0795：ABB Technical Guide No.10，厂商解释示例，不替代IEC标准或目标产品安全手册。
- SRC-01-0998：SEW MOVITRAC advanced Edition 08/2025，SS1/SS2变体、SOS和SLS产品实现示例。
- SRC-01-0798及0814：ISO 13849-1:2023与ISO 13855:2024用于机器安全控制系统和防护位置/距离语境。
- FSoE/black channel由ETG和IEC 61784-3提供边界；FSoE不是黑通道原则本身。

## 6. 静态数据检查

- 全局术语CSV：1,407条、14列；term_id从RBS-TERM-0001至RBS-TERM-1407连续且唯一。
- 本轮source_id全部在sources.md有登记；所有related_terms目标存在。
- 1400/1401不再将变体当作同义别名；1404/1407 abbreviation清空；1405不再保留manual reset泛化别名。
- 没有删除、增加或重编号term_id。

## 7. 验证限制

本轮是术语、标准状态和来源的静态审查。未运行CI；未连接安全驱动器、FSoE端点、制动器或机器人；未执行实机/HIL安全功能响应时间测试、STO/SS1/SS2/SOS/SLS功能验证、PL/SIL计算或认证。产品文档不证明目标型号、固件或整机已具备对应安全功能。
