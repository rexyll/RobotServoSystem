# OPC UA SourceTimestamp 与数据新鲜度摘要

- 来源：OPC Foundation, OPC UA Part 4: Services, v1.05.07, §7.11.3
- 原始链接：https://reference.opcfoundation.org/specs/OPC-10000-4/7.11.3
- 获取日期：2026-12-06
- 来源登记：SRC-01-0558

## 标准字段语义

- SourceTimestamp反映数据源给某个值实例赋予的时间戳；值未变化时，新旧样本实例仍应区分。
- 时间戳使用UTC，宜指示值或StatusCode最近一次变化的时间；应尽量在接近源的位置生成。
- 同一数据源需始终使用同一物理时钟；冗余来源的时钟应同步。
- 上游OPC UA Server传递SourceTimestamp时应保持原值；来源时间戳不存在时允许为空。
- DataValue还包含StatusCode，可用于表达服务器提供/访问该值的状态；值和状态不能简单以一个时间戳替代。

## 对机器人伺服知识库的使用边界

可将可信source timestamp作为数据年龄计算的时间基准：

A_data = t_evaluate - t_source

计算前需确认时间戳时钟域/同步状态和数据质量。OPC UA标准的SourceTimestamp字段不意味着EtherCAT PDO、CANopen PDO或所有编码器接口都必须提供相同字段；无时间戳时可以使用周期序号、计数器、toggle或设备有效标志作为有限代理，但不能把代理证据伪装成精确采样时间。
