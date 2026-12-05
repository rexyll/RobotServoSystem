# ROS 2 Control：命令数据流与总体架构资料摘要

- 官方资料：ROS 2 Control, Getting Started / Architecture
- 版本：Lyrical documentation；访问日期：2026-12-05
- 原始链接：https://control.ros.org/lyrical/doc/getting_started/getting_started.html
- 对应来源：SRC-01-0499

## 核对要点
- Controller Manager连接控制器和硬件抽象层，负责控制器加载、激活、停用和所需接口管理。
- Resource Manager管理硬件组件生命周期及状态/命令接口。
- 文档给出的控制循环顺序是读取硬件组件状态、更新所有活动控制器、再将结果写入硬件组件。
- Controller update访问最新硬件状态并写入硬件命令接口。
- System、Sensor和Actuator硬件组件的抽象范围不同；System适用于复杂多自由度硬件，Actuator常用于单自由度执行器。

## 使用边界
这是ros2_control软件框架的控制循环模型，不是EtherCAT主站或伺服驱动器内部控制周期的完整时序说明。具体read/write与总线周期的相位关系需检查硬件插件和主站实现。
