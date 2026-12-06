# Beckhoff CiA 402 Controlword / Statusword 产品位定义差异摘要

- 来源：Beckhoff Information System；AX8xxx对象说明，并与EL72x1产品输入/输出数据页比较
- 获取日期：2026-12-06
- 来源登记：SRC-01-0557
- 证据属性：厂商官方产品对象资料；仅说明所列产品系列实现，不作为所有CiA 402设备的统一位表。

## AX8xxx 对象页

- 0x6040 Controlword：UINT16，Receive PDO。AX8xxx页面列出bit0 Switch on、bit1 Enable voltage、bit2 Quick stop、bit3 Enable operation、bit5～6 Output cycle counter、bit7 Fault reset、bit8 Halt；bit4及bit9～15为reserved。
- 0x6041 Statusword：UINT16，Transmit PDO。除FSA核心状态位外，页面列出bit7 Warning、bit9 Remote、bit10 Status toggle、bit11 Internal limit active、bit12 Drive follows the command value、bit13 Input cycle counter；bit8及bit14～15为reserved。

## EL72x1 对照

EL72x1输入/输出数据页对Controlword/Statusword若干bit使用不同定义或保留安排，例如Controlword的bit2、bit4～6与AX8xxx的定义不同；Statusword也有不同的保留位及PDO toggle相关语义。该差异说明不能直接复制AX8xxx位表到其他产品，即使它们都标注CiA 402。

## 工程结论

1. 先识别驱动器型号、固件和支持的CiA 402版次。
2. 从对应型号手册、在线对象字典及EDS/ESI确认0x6040/0x6041各bit的名称、方向和可用状态。
3. 核对PDO Assignment；AX8xxx文档中的Receive/Transmit方向只适用于相应产品及配置。
4. 将FSA状态位与附加告警、计数器、运行模式相关位分开解码。
5. 不用全寄存器单值比较替代状态掩码/值判定，更不可将Quick stop或Controlword普通命令认作安全额定STO/急停。

原始链接：
- 0x6040：https://infosys.beckhoff.com/content/1033/ax8xxx_object/18797956107.html
- 0x6041：https://infosys.beckhoff.com/content/1033/ax8xxx_object/18797958155.html
- EL72x1比较：https://infosys.beckhoff.com/content/1033/el72x1/1976658571.html
