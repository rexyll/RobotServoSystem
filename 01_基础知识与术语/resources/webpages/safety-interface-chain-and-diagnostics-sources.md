# 机器人伺服安全接口、FSoE诊断和OSSD故障诊断：官方资料摘要（56.146）

核验日期：2026-12-07。仅登记官方目录、ETG公开说明和厂商手册元数据/短摘要，不复制IEC标准或厂商手册全文。

## SRC-01-0831 — IEC 61784-3:2021+AMD1:2024 CSV, Edition 4.1

官方页面：https://webstore.iec.ch/en/publication/92494

- 2024-04-19发布合并版，Edition 4.1。
- 解释基于Black Channel的功能安全现场总线通用原则和profile定义。
- 具体安全能力取决于安全协议端点实现、目标安全功能和系统实现/评估；普通现场总线设备不会因为存在安全通信字段自动成为安全设备。

## SRC-01-0832 — IEC 61784-3-12:2010+AMD1:2019 CSV, Edition 1.1

官方页面：https://webstore.iec.ch/en/publication/66045

- IEC页面将其描述为CPF 12功能安全现场总线的附加规范，定义基于CPF 12/IEC 61158 Type 12的安全通信层服务和协议。
- ETG公开资料明确将FSoE定义在IEC 61784-3 CPF 12；故本专题将EtherCAT FSoE具体映射至IEC 61784-3-12，不使用其他CPF子分册代替。
- 该标准用于安全通信层规范，不替代设备端点认证、SRS、Watchdog预算或应用级验证。

## SRC-01-0833 — EtherCAT Technology Group, “Safety over EtherCAT (FSoE) Introduction”

官方PDF：https://www.ethercat.org/download/documents/Safety-over-EtherCAT_Introduction.pdf

- ETG公开介绍解释：FSoE安全帧作为容器嵌入EtherCAT过程数据，普通EtherCAT传输通道按Black Channel处理。
- 每个安全周期中，端点校验安全帧checksum、Connection ID以及每帧传输Watchdog。
- ETG说明设备实现必须达到目标安全要求，协议/一致性测试不等同于整个机器人应用已通过风险评估和验证。

## SRC-01-0834 — EtherCAT Technology Group, ETG.7100 FSoE Conformance Test Specification发布信息

官方页面：https://www.ethercat.org/en/downloads/downloads_200ACD9DF8AC4C61927F4684B825AAFD.htm

- ETG页面显示ETG.7100一致性测试规范相关发布版本于2026-08-25更新为Release，另列一般要求和MainInstance/SubInstance测试记录版本。
- 详细规范为ETG成员资料；本知识库仅保留发布元数据，不复制、镜像或转存成员专用文档。
- FSoE设备的一致性测试是协议实现层证据，不代替具体安全功能的集成、配置、SRS及机器人单元验证。

## SRC-01-0835 — Beckhoff, EL6910 TwinSAFE Logic Terminal Operating Instructions, Version 2.5.0, 2024-12-18

官方PDF：https://download.beckhoff.com/download/Document/automation/twinsafe/el6910_en.pdf

- 以EL6910为具体产品例子，记录TwinSAFE group的Run/Stop、ErrAck和Module Fault输入；输出可区分Com Err、FB Err、Other Err、Com Startup、FB Run和In Run。
- Group state可显示RUN、STOP、ERROR、RESET和START；RESET状态的前提是错误已排除并且ErrAck信号有效。
- 连接Watchdog在设备未于规定时间内返回有效telegram时产生ComError；Module Fault是否同时作为连接错误并导致相关安全组关闭，可由该产品配置决定。
- 该手册中的状态、错误码、配置项和时间只适用于EL6910/TwinSAFE相应版本；不可直接作为其他Safety PLC的标准接口。

## 沿用SRC-01-0830 — SICK S3000 Safety Laser Scanner Operating Instructions

已有摘要：https://github.com/rexyll/RobotServoSystem/blob/main/01_%E5%9F%BA%E7%A1%80%E7%9F%A5%E8%AF%AD/resources/webpages/spe-detection-capability-and-protective-field-validation.md

- S3000 OSSD为两个PNP半导体输出，短路保护并监视交叉短路；错误发生时至少一个OSSD进入OFF状态。
- 输出测试脉冲的宽度、频率与分辨率配置相关；手册中的最大300 μs测试脉冲仅是该型号/文档设置示例。
- 诊断可分别识别OSSD对24 V、对0 V和通道间短路；EDM用于监视外部接触器是否实际断开，触点焊接时不允许OSSD重新转为ON。
- 下游安全输入需确认能容忍产品声明的测试脉冲；不得使用非安全普通输入或任意软件滤波替代配套诊断。

## 沿用SRC-01-0804/0805 — Delta ASDA-A3 Series Servo Drive User Manual

已有来源登记包含Delta 2023-03-23版及2024-01-24版手册。

- 220 V型号CN10的SF1/SF2为STO双通道安全输入；EDM+/-标记为驱动器STO反馈监控输出。
- 2023/2024版本手册对220 V A3-M/A3-E型号提示STO认证申请中；不能因型号系列或手册中其他额定电压产品有认证就推定目标220 V型号已获证。
- 驱动器反馈EDM与SICK所述外部接触器EDM语义不同；接线必须核对两端电气定义和设备手册。
- STO仅切断向电机供应动力的安全子功能，不保证机械静止或垂直轴保持；外力推动风险及制动器需独立评估。

## 工程结论

1. FSoE以安全端点提供安全数据完整性；普通EtherCAT PDO仍是普通数据。
2. 安全链每段均须有明确失效状态、诊断方式、最坏响应预算和复位/重启规则。
3. OSSD测试脉冲需由产品手册定义，并经下游安全输入兼容性验证。
4. EDM是多义缩写；必须记录信号方向、功能、监控对象和产品型号，禁止只按缩写接线。
5. PLC group ERROR、FSoE Data state、drive STO status、普通servo enable和机械静止是不同状态，不能聚合成一个无来源的Safety OK。
6. 所有厂商数值/诊断码均只在对应产品、硬件、固件、参数和证书范围内有效。
