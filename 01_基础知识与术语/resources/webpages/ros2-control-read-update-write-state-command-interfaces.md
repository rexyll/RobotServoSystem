# ROS 2 Control 状态接口、命令接口与读写循环摘要

- 来源：ROS 2 Control Rolling官方文档（页面注明Rolling为开发分支；发布系统需锁定发行版/版本）
- 原始链接：
  - https://control.ros.org/rolling/doc/ros2_control_demos/example_7/doc/userdoc.html
  - https://control.ros.org/rolling/doc/api/classhardware__interface_1_1HardwareComponentInterface.html
  - https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/running_controllers_asynchronously.html
- 获取日期：2026-12-06
- 来源登记：SRC-01-0559

## 接口和循环

- state_interfaces为只读数据句柄，常见来源是编码器/传感器读数。
- command_interfaces是控制器写入、硬件驱动读取并下发至设备的命令句柄。
- 典型实时循环按read→controller update→write执行：read用硬件最新读数更新state interfaces；controller基于状态计算命令；write将command interface的值传给硬件。
- command interface被controller claim时具有独占访问语义，避免多控制器未经仲裁并发写入。
- Rolling支持异步controller update和异步硬件组件；异步周期与主循环周期可不同，需明确实际read样本时间、update结果时间和write应用时间。

## 工程边界

ROS 2 Control状态/命令接口仅定义软件抽象及框架调用行为，不保证底层字段的物理测量点、采样时间戳、驱动器内部使用节点或电机已完成响应。若硬件插件只返回上一次缓存的读数，数值可读不等于数据是当前周期新样本；应在驱动层补充时间戳/序号/有效性证据及超时策略。
