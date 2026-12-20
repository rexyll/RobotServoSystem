# 56.480 来源摘要：RS-422 差分电气边界

## SRC-01-1437 — Texas Instruments, AM26C31 Quadruple Differential Line Driver, datasheet Rev. P
- 官方 PDF：https://www.ti.com/lit/ds/symlink/am26c31.pdf
- 修订：SLLS103P，2024-03 修订。
- 相关内容：§5.6 电气特性；在 (R_L=100\Omega) 条件下，差分输出幅值最小值 2 V。数据表还列出共模输出及其变化参数。
- 使用边界：只作为 AM26C31 对应测试负载下的型号实例；不得泛化为所有 RS-422 驱动器或任意电缆/终端负载。

## SRC-01-1438 — Texas Instruments, AM26C32 Quadruple Differential Line Receiver, datasheet Rev. M
- 官方 PDF：https://www.ti.com/lit/ds/symlink/am26c32.pdf
- 修订：SLLS104M，2023-10 修订。
- 相关内容：§5.1、§5.3、§5.6；推荐共模输入工作范围 V_IC 为 −7 V 至 +7 V；在该共模范围内，差分高阈值 V_IT+ 最大 +0.2 V、差分低阈值 V_IT− 最小 −0.2 V；差分输入绝对最大额定 ±14 V；A/B 输入引脚绝对范围 −11 V 至 +14 V。
- 使用边界：不同器件变体、温度等级和条件应核对相应数据表表格；绝对最大额定不是推荐工作条件。

## SRC-01-1439 — Texas Instruments, AN-457: High Speed, Low Skew RS-422 Drivers and Receivers Solve Critical System Timing Problems
- 官方 PDF：https://www.ti.com/lit/an/snla148a/snla148a.pdf
- 修订：SNLA148A，2013-04 修订。
- 相关内容：§5.1、§5.2 说明驱动器平衡差分输出、接收器 200 mV 灵敏度及 ±7 V 共模范围；图示区分发送端/接收端地电位差。
- 使用边界：应用说明用于解释接口概念；实际选型仍以具体器件当前数据手册和系统条件为准。
