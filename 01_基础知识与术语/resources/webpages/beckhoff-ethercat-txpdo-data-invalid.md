# Beckhoff EL72x1 EtherCAT TxPDO 数据有效性摘要

- 来源：Beckhoff Information System, EL72x1 Input/output data 与 DS402 process data
- 原始链接：
  - https://infosys.beckhoff.com/content/1033/el72x1/1976658571.html
  - https://infosys.beckhoff.com/content/1033/el72x1/1958920459.html
- 获取日期：2026-12-06
- 来源登记：SRC-01-0560

## 对象和PDO实例

- 输出/发送侧过程数据示例：0x6041 Statusword、0x6064 Position actual value、0x606C Velocity actual value、0x6077 Torque actual value、0x60F4 Following error actual value。
- 0x603E:02为Position actual value invalid：0表示当前位置有效，1表示当前位置无效；该位可按设备PDO映射配置传输。
- 对象和映射属于EL72x1具体产品系列的实现资料，不能推断所有EtherCAT设备都提供0x603E:02。

## 新鲜度、有效性与通信证据边界

- 0x603E:02表达设备对测量有效/无效的判定，不直接给出采样时间或数据年龄。
- PDO中存在一个数值不证明该值刚在当前周期更新；须结合采样时间戳、周期计数/toggle、PDO/输入周期、设备有效标志和主站接收记录。
- WKC/通信状态与测量有效状态不同；两者都不能单独证明驱动控制环已经消费该反馈数据。
