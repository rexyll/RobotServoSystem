# ROS robot_localization — State Estimation Nodes

- 来源：ROS robot_localization package documentation
- 官方文档：https://github.com/cra-ros-pkg/robot_localization/blob/rolling-devel/doc/state_estimation_nodes.rst
- 软件包索引：https://index.ros.org/p/robot_localization/
- 获取日期：2026-12-04
- 对应来源编号：SRC-01-0081

## 工程摘要

文档要求按每个传感器实际提供的状态变量配置融合字段，并说明 frame_id、队列长度、差分/相对模式、IMU 重力补偿和时间戳等设置。它展示了传感器数据进入状态估计器时，字段语义和时间配置的重要性。

## 使用边界

这是 ROS 生态中的机器人状态估计软件包，不是伺服驱动器内部电流/速度环的规范。实际部署应绑定 ROS 发行版、软件包版本、消息定义和传感器时钟配置。
