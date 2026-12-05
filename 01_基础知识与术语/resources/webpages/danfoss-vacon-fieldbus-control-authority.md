# Danfoss VACON OPTEC：现场总线控制地点与控制源选择资料摘要

- 官方资料：Danfoss / VACON, EtherCAT Option Board OPTEC Installation Manual
- 文档编号：DPD01207C
- 发布日期：2018-08-05；访问日期：2026-12-05
- 原始链接：https://assets.danfoss.com/documents/273654/BC361183010813en-000201.pdf
- 对应来源：SRC-01-0496

## 核对要点
- 第11章（附录C）将现场总线控制字拆分为固定控制字和应用相关控制字。
- 固定控制字bit 8为Request Fieldbus Control：置位时将Control Place覆盖为Fieldbus Control；bit 9为Request Fieldbus Reference：置位时将参考值来源覆盖为Fieldbus。
- 第12章（附录D）指出，要使驱动器接受现场总线命令，Control Place必须配置为Fieldbus；参考值来源还需要单独选择Fieldbus。
- VACON 100、20、20X和NXP系列的参数名称、参数号、默认值和配置路径存在差异；应用手册可能进一步改变具体参数行为。
- “Controlling Fieldbus”参数可选择向驱动应用转发过程数据的现场总线实例。手册说明Automatic模式下多个来源的数据处理依应用而定；指定插槽/协议后可限制只有选定来源的数据转发到应用，避免监控用总线误写过程数据。
- 设备通信过程数据可同时输出给多个现场总线，但输出监视能力不等于这些总线都具有控制写入权。

## 使用边界
这是VACON产品系列的厂商实现案例，不是CiA 402通用控制权对象。参数号、控制字位和默认值不可直接套用到Delta、ABB、Festo或其他伺服驱动器；必须按型号、应用软件和固件版本核对。
