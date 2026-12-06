# 56.134 官方资料摘要：EtherCAT DC漂移补偿、诊断与振荡器规格

研究日期：2026-12-07。此文件保存官方资料链接和要点；厂商特定数据不泛化为通用指标。

## SRC-01-0778 — Beckhoff Information System, Distributed Clocks Diagnosis
URL: https://infosys.beckhoff.com/content/1033/tc3_io_intro/1446577547.html
- 说明reference clock与DC从站本地时钟是不同时间基准。
- 从站漂移通过定期测量与reference clock的时间差并修正；master clock与reference clock之间也可能需要独立同步。
- 提供TwinCAT诊断中的Deviation分布、正负偏差计数、比例和asymmetry概念。
- 注意：该诊断视图与字段是TwinCAT实现语境，不能直接当作IgH接口或指标。

## SRC-01-0779 — Beckhoff ESC Datasheet, Section I Technology, Distributed Clocks
URL: https://download.beckhoff.com/download/Document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf
- DC同步流程包括传播延迟测量、相对reference system time的offset补偿、重置时间控制环滤波状态、运行期drift补偿。
- 说明各从站时钟可能由不同晶振驱动，因此会产生相对漂移。
- 不同ESC DC能力等级不同，具体功能取决于ESC实现。

## SRC-01-0780 — EtherCAT Technology Group, ETG.2200 EtherCAT Implementation Guide
URL: https://www.ethercat.org/download/documents/ETG2200_V3i2i3_G_R_EtherCATImplementationGuide.pdf
- 描述FreeRun、SM event同步和DC SYNC0/SYNC1同步机制。
- DC通过ESC的纳秒计时器和硬件同步事件触发从站应用；网络节点时钟对齐到reference DC clock。
- 用于解释DC事件与从站应用触发关系；具体驱动器执行时序仍需设备资料。

## SRC-01-0781 — Beckhoff EL6685 Commissioning Notes
URL: https://infosys.beckhoff.com/content/1033/el6685/19440582027.html
- 给出EL6685和EL6685-0010特定产品的振荡器基本精度、1-day/1-year稳定性和温度偏差规格。
- 厂商明确指出相关基本精度不构成整个产品生命周期性能保证。
- 只能作为具体产品规格案例，不得外推到其他ESC、伺服驱动器或所有EtherCAT从站。

## SRC-01-0782 — Beckhoff Information System, EtherCAT Distributed Clocks
URL: https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html
- 说明DC参考时钟、传播延迟测量、从站offset补偿和漂移修正。
- 文档提及部分设备可能只有32位时间范围，需按设备寄存器宽度和接口语义处理。
- 文档中的精度数值属于厂商系统说明，不能视作所有设备、所有拓扑的无条件保证。

## SRC-01-0783 — linuxptp, phc2sys(8)
URL: https://www.linuxptp.org/documentation/phc2sys/
- 提供offset RMS、最大绝对offset、频率偏差均值/标准差和clock reading delay统计。
- 频率限制可作为时钟servo异常值合理性检查；这些参数属于PHC/系统时钟同步语境。
- 该工具不诊断EtherCAT从站DC，也不提供驱动器SYNC锁存测量。
