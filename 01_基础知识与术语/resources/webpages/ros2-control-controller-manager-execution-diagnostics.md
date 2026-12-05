# ROS 2 Control：控制循环执行时间与诊断资料摘要

- 官方资料：ROS 2 Control, Controller Manager
- 版本：Lyrical documentation；访问日期：2026-12-05
- 原始链接：https://control.ros.org/lyrical/doc/ros2_control/controller_manager/doc/userdoc.html
- 对应来源：SRC-01-0502

## 核对要点
- update_rate定义Controller Manager实时更新循环频率；循环执行硬件read、controller update和硬件write。
- 主线程尝试使用SCHED_FIFO，文档给出的默认优先级为50；权限、内核和系统配置仍影响实际行为。
- 文档提供controller_manager、controllers和hardware_components的periodicity/execution_time诊断。
- 统计可使用窗口配置；累计统计和近期窗口统计具有不同解释，启动阶段的单次慢周期可能影响累计状态。
- 控制器错误、命令模式切换等路径也可能引入实时循环抖动。

## 使用边界
框架诊断数据是软件组件层的执行时间观测，不是严格WCET证明，也不覆盖驱动器内部采样、网络帧消费和机械响应。报告需保留窗口、样本数、版本和负载信息。
