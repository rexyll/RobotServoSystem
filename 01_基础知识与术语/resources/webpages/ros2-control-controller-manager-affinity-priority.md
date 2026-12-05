# ROS 2 Control：Controller Manager线程优先级与CPU亲和性

- 对应来源：SRC-01-0507
- 原始链接：https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/userdoc.html；https://control.ros.org/lyrical/doc/ros2_control/controller_manager/doc/userdoc.html
- 访问日期：2026-12-05

## 核对要点
- Controller Manager主线程尝试使用SCHED_FIFO，文档所述默认优先级为50。
- cpu_affinity可设置节点CPU核或CPU核集合；thread_priority可设置实时优先级。
- overruns.manage用于控制循环超期检测和告警。
- 配置值不等于运行时成功设置；还需检查权限、内核、线程TID和实际调度策略。

## 使用边界
ROS发行版与文档分支可能变化，参数可用性应以部署版本为准。CPU affinity不等于独占CPU，也不消除IRQ、缓存、内存带宽和DMA竞争。