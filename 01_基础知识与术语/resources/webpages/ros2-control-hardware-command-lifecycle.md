# ROS 2 Control：硬件组件生命周期与命令接口可用性资料摘要

- 官方资料：ROS 2 Control, Lifecycle of a Hardware Component
- 版本：Lyrical documentation；访问日期：2026-12-05
- 原始链接：https://control.ros.org/lyrical/doc/ros2_control/hardware_interface/doc/lifecycle_of_a_hardware_component.html
- 对应来源：SRC-01-0500

## 核对要点
- UNCONFIGURED阶段仅初始化硬件接口，通信未启动，接口尚未导入ResourceManager。
- INACTIVE阶段通信已建立且硬件组件已配置，状态可读取；System和Actuator的命令接口不可用。
- ACTIVE阶段状态可读取；对System和Actuator，功率回路处于活动状态（例如制动器已释放），命令接口可向硬件发送命令。
- FINALIZED阶段用于卸载/销毁前的资源清理。
- 文档特别提示当前命令接口生命周期状态不能被误解为已经实现安全关键接口。

## 使用边界
ros2_control生命周期只描述软件硬件组件的状态和接口可用性，不构成驱动器安全状态、机械制动器反馈或功能安全认证的替代证据。不同发行版实现应以部署版本文档为准。
