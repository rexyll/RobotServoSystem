# CiA 402 Controlword / Statusword 对象语义摘要

- 来源：Texas Instruments, *EtherCAT SubDevice: CiA402 Example*, AM263PX Industrial Communications SDK 2026
- 原始链接：https://software-dl.ti.com/processor-industrial-sw/esd/ind_comms_sdk/am263px/2026_00_00_06/docs/am263px/ethercat_subdevice/example2.html
- 获取日期：2026-12-06
- 来源登记：SRC-01-0556
- 证据属性：厂商官方SDK实现示例；不是CiA规范全文，也不是所有驱动器必须支持的行为清单。

## 直接核对结果

1. CiA 402对象表把Controlword列为0x6040，把Statusword列为0x6041；在多轴例子中，后续轴对象按0x800步长偏移（例如第二轴0x6840/0x6841、第三轴0x7040/0x7041）。不要在多轴产品中假设所有轴共享单轴对象索引。
2. 该示例明确CiA 402 FSA独立于EtherCAT State Machine（ESM）。
3. Controlword示例将bit0～3用于Switch on、Enable voltage、Quick Stop、Enable Operation，bit4～6列为Operation-mode-specific，bit7为Fault reset。
4. Statusword示例列出bit0～6对应Ready to switch on、Switched on、Operation enabled、Fault、Voltage enabled、Quick stop、Switch on disabled等状态标志。
5. 示例给出常见FSA状态值：Not ready to switch on 0x0000、Switch on disabled 0x0040、Ready to switch on 0x0021、Switched on 0x0023、Operation enabled 0x0027、Quick stop active 0x0007、Fault reaction active 0x000F、Fault 0x0008。
6. 请求对象表包括0x6040、0x6060及目标位置/速度/转矩；反馈对象表包括0x6041、0x6061及位置/速度/转矩实际值。

## 使用限制

这些位和数值是TI示例呈现的典型语义。必须与适用CiA 402版次、设备类别、厂商手册、EDS/ESI、实际对象字典及PDO映射核对。不能把示例位表、状态常量或多轴索引规则脱离设备上下文推广。特别是控制字写入代表请求，不表示状态转换已完成；应读取状态字确认。
