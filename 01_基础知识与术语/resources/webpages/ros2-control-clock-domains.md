# ROS 2 Control：控制循环时钟域资料摘要

- 官方资料：ROS 2 Control, Different Clocks used by Controller Manager
- 版本：Lyrical documentation；访问日期：2026-12-05
- 原始链接：https://control.ros.org/lyrical/doc/ros2_control/controller_manager/doc/clocks.html
- 对应来源：SRC-01-0503

## 核对要点
- 非仿真设置下，RCL_ROS_TIME主要用于非实时循环；RCL_STEADY_TIME主要用于实时read/update/write循环。
- 硬件组件read/write的time参数采用steady-time语义，避免系统时间调整影响周期差分。
- 控制器update的time参数与ROS时间交互有关；period由触发时钟计算，保持单调语义。
- 仿真环境可能使用ROS时间驱动read/update/write循环。

## 使用边界
跨节点时间戳、控制器时间参数和硬件时间参数不能未经转换直接相减。周期执行时间测量应明确使用的时钟类型、仿真状态和时钟转换假设。
