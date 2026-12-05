# ROS 2 Control：异步硬件组件调度配置

- 对应来源：SRC-01-0510
- 原始链接：https://control.ros.org/jazzy/doc/ros2_control/hardware_interface/doc/asynchronous_components.html
- 访问日期：2026-12-05

## 核对要点
- 异步硬件组件可配置线程CPU affinity。
- 文档区分synchronized与detached调度策略：前者由Controller Manager触发read/write，后者由硬件组件独立管理时序。
- 可配置线程优先级和未满足时序要求时的告警行为。
- detached模式将更多周期管理与数据新鲜度责任交给硬件组件实现。

## 使用边界
配置项和实现随ROS 2发行版变化。异步化不自动保证周期同步、命令新鲜度或实时性；必须验证read/write调用节奏、缓存交接和超期处理。