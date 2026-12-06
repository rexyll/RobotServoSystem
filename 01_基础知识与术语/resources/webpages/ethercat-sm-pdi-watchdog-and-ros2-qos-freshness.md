# EtherCAT SM/PDI watchdog与ROS 2/DDS QoS新鲜度资料摘要

## 来源
- SRC-01-0586：Beckhoff, *EtherCAT System Manual*, SM watchdog / PDI watchdog，https://download.beckhoff.com/download/document/io/ethercat-terminals/ethercatsystem_en.pdf
- SRC-01-0587：ROS 2 Design, *Deadline, Liveliness, and Lifespan*, https://design.ros2.org/articles/qos_deadline_liveliness_lifespan.html

## 核心内容
Beckhoff资料区分SyncManager watchdog与Process Data Interface watchdog。前者监测EtherCAT侧过程数据通信/SyncManager访问，后者监测ESC与本地处理器接口的数据交互。触发条件、时间精度、复位方式及输出反应取决于具体终端/ESC/固件，不能假定所有设备实现一致，也不能假定watchdog触发后输出必然进入某个安全值。

ROS 2设计文档定义Deadline、Lifespan和Liveliness：Deadline用于检测预期周期更新契约是否被违反；Lifespan用于避免过期样本继续交付；Liveliness用于检测发布实体是否按租约要求声明存活。它们监测的是DDS数据流/实体行为，不等价于底层传感器采样、驱动器反馈更新或电机控制截止时间。

## 工程边界
- SM/PDI watchdog必须分别按设备手册核对和测试。
- DDS QoS事件是上层附加诊断机制，不能替代WKC、驱动器状态字、设备采样序号和实时反馈有效性。
- 数据内容不变不代表样本冻结；必须优先依据样本序号/源时间戳，结合状态和物理约束判断。
- 不能在没有源采样时间戳或时钟映射时声称已经测得物理采样到消费的数据年龄。
