# ROS 2 Control：异步控制器更新与周期一致性资料摘要

- 官方资料：ROS 2 Control, Running Controllers Asynchronously
- 版本：Lyrical documentation；访问日期：2026-12-05
- 原始链接：https://control.ros.org/lyrical/doc/ros2_control/controller_manager/doc/running_controllers_asynchronously.html
- 对应来源：SRC-01-0501

## 核对要点
- 控制器可通过is_async配置为异步执行，并配置update_rate、thread_priority和cpu_affinity。
- Controller Manager作为调度者触发异步控制器更新。
- 如果上一次update尚未完成而下一次触发到来，框架会复用上一次结果并输出漏周期警告。
- 若异步update抛出未处理异常，Controller Manager会按同步控制器错误处理方式停用控制器。
- 文档给出控制器更新频率低于Controller Manager主循环频率的示例。

## 使用边界
异步更新不是无条件提高实时性能的开关。必须测量任务执行时间、更新周期、漏周期、结果数据年龄和线程调度行为；如果控制器持续超期，应重新设计算法或降低其更新频率。不能用异步线程代替确定性的伺服总线周期设计。
