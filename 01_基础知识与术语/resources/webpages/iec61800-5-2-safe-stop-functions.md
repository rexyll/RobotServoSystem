# IEC 61800-5-2驱动器安全停止功能资料摘要

## 来源
- SRC-01-0590：IEC 61800-5-2:2007，*Adjustable speed electrical power drive systems – Part 5-2: Safety requirements – Functional*，https://standards.theiteh.com/catalog/standards/iec/ff3ec49d-a0be-47b4-961a-02ba17b30fac/iec-61800-5-2-2007
- SRC-01-0591：Siemens, *SINAMICS S210 Commissioning Manual*, Safety Integrated，2024-07，https://support.industry.siemens.com/cs/attachments/109974046/S210_MC_SI_commis_man_0724_en-US.pdf

## 核心内容
IEC 61800-5-2将STO定义为不向电机提供可产生转矩/力的能量，通常对应IEC 60204-1停止类别0；STO本身不是主动制动功能。SS1通过受控减速并在规定条件/时间后触发STO，通常对应停止类别1。标准还要求停止功能的控制、保持静止和具体性能要求按应用定义。

Siemens手册给出SS1-t、SS1-r等实现差异：SS1-t可按设定时间后触发STO，且手册明确其减速斜坡不一定受到安全监控；不能将普通驱动减速斜坡自动视为安全监控。应根据目标设备选件、功能变体及安全手册核对。

## 工程边界
- STO不提供制动转矩，惯性、重力或外力可能继续驱动机械轴。
- 垂直轴/悬挂负载需评估机械制动、SBC、配重及制动器反馈。
- SS1具体变体的监测机制、延时和触发条件不能互相混用。
- SS2/SOS/SBC是否可用及其安全等级、响应时间和诊断覆盖必须按具体设备安全手册确认。
- 安全功能设计和验收需基于机器风险评估、适用标准和合格安全工程流程；普通EtherCAT PDO/SIL仿真不能代替安全验证。

## 适用范围
用于56.108普通运动控制与功能安全边界、停止策略、垂直轴风险和恢复互锁设计。
