# CiA PDO/SDO与映射机制资料摘要

- 官方来源：CiA, PDO protocol — https://www.can-cia.org/can-knowledge/pdo-protocol/
- 官方来源：CiA, USDO protocol — https://www.can-cia.org/can-knowledge/usdo-protocol

## 核对要点
- PDO用于高优先级过程数据交换；CANopen CC单个PDO由一个CAN CC帧承载，应用数据最多8字节。
- PDO通信参数与映射参数共同定义PDO的标识/触发方式和载荷内容。
- 静态映射由设备固定；可变映射通常在NMT Pre-operational阶段修改；动态映射能力需设备明确支持。
- 可变映射需按禁用PDO、清零映射数量、写入映射项、恢复数量、重新启用的顺序执行。
- SDO服务访问对象字典，包含expedited、segmented和block等传输机制；CANopen FD还定义USDO服务，不能与CANopen CC SDO直接混称。

## 使用边界
具体PDO数量、映射限制、触发类型和SDO支持情况均由设备能力决定。本摘要不是CiA规范副本。
