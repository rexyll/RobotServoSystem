# Linux 周期时基、hrtimer、PTP 与 EtherCAT DC：来源摘要

- 归档日期：2026-12-06
- 对应专题：56.131
- 本文件为公开文档摘要与核验线索；保留原始URL，不替代原文。

## 1. Linux Kernel — Clock sources, Clock events, sched_clock() and delay timers
URL：https://docs.kernel.org/timers/timekeeping.html

clocksource 提供系统时间线；clockevent 将期望时间点转换为硬件定时事件；sched_clock 用于调度与时间戳。clocksource 与 clockevent 是正交抽象。SMP通常需要每CPU clockevent 能力。用于解释“时间基准”和“定时触发”不是同一概念。

## 2. Linux Kernel — hrtimers
URL：https://www.kernel.org/doc/html/latest/timers/hrtimers.html

hrtimer 是精确计时用途的独立子系统，时间值以纳秒分辨率表示；用户态 nanosleep、POSIX timer 等是其重要用户。文档强调 timer resolution 与实现开销、timer wheel 的用途不同。高分辨率定时器并不保证被唤醒线程及时获得CPU。

## 3. Linux man-pages — clock_nanosleep(2)
URL：https://man7.org/linux/man-pages/man2/clock_nanosleep.2.html

clock_nanosleep 可选择 clock ID 和相对/绝对时间。TIMER_ABSTIME 让目标时刻成为绝对时钟值；相对睡眠容易因工作执行时间、信号中断和重启睡眠而产生漂移。绝对睡眠被 EINTR 打断后可用同一目标时刻重试；SA_RESTART 不会自动重启该调用。睡眠返回后线程仍可能晚于目标时刻才运行。

## 4. Linux man-pages — clock_gettime(3)
URL：https://www.man7.org/linux/man-pages/man3/clock_gettime.3.html

CLOCK_MONOTONIC 不受系统时间不连续跳变影响，但受 NTP/adjtime 频率调整；CLOCK_MONOTONIC_RAW 提供不受这些频率调整影响的原始硬件时间，且不包含系统 suspend；CLOCK_BOOTTIME 与 MONOTONIC 类似但包含 suspend 时间。各 clock ID 的可读与可睡眠能力需分别核验，不能推断所有可读取时钟都可用于 clock_nanosleep。

## 5. IgH EtherCAT Master 1.7 — Application Interface
URL：https://docs.etherlab.org/ethercat/1.7/doxygen/group__ApplicationInterface.html

ecrt_master_application_time() 要求应用在运行周期内反复提供 application time；该值参与计算从站 SYNC0/1 相位、系统时间偏移和周期启动时间。文档建议在实时周期中固定位置调用，避免执行时间变化造成相位偏差。application time 的 epoch/单位为2000-01-01起的纳秒，不能未经转换直接传入 CLOCK_MONOTONIC 读数。

## 6. linuxptp — phc2sys(8)
URL：https://www.linuxptp.org/documentation/phc2sys/

phc2sys 用于同步PHC与系统时钟等多个时钟；常见部署中PHC由ptp4l同步，phc2sys再按配置方向同步系统时钟。同步方向、是否同步CLOCK_REALTIME、servo参数、offset和锁定状态均需确认。该机制不会自动同步EtherCAT DC。

## 7. linuxptp — ptp4l(8)
URL：https://www.linuxptp.org/documentation/ptp4l/

PTP time scale/UTC time scale 与硬件/软件时间戳模式有关。硬件时间戳模式下PHC通常使用PTP time scale，phc2sys负责维护PHC与系统UTC时间的正确偏移。PTP时钟域和EtherCAT DC时钟域需要分别管理。

## 8. ROS 2 Control — Different Clocks used by Controller Manager
URL：https://control.ros.org/lyrical/doc/ros2_control/controller_manager/doc/clocks.html

非仿真环境下，controller manager主要使用RCL_STEADY_TIME触发实时read/update/write循环；ROS time用于与其他节点/话题交互的时间语义。period基于steady trigger clock计算。仿真环境使用ROS time触发控制循环。该分离用于避免系统时间变化干扰硬件实时循环。

## 9. ROS 2 Control — Controller Manager
URL：https://control.ros.org/master/doc/ros2_control/controller_manager/doc/userdoc.html

controller manager实时主循环使用SCHED_FIFO（文档当前说明默认优先级50），并提供update_rate与overrun诊断。实际行为仍依赖内核、权限、CPU布局和硬件接口。不能把框架默认优先级或update_rate视为通用伺服配置。

## 10. 证据限制

Linux内核与man-pages文档用于解释Linux时钟/定时器语义；IgH官方API用于EtherCAT application time；linuxptp官方文档用于PHC/PTP时钟同步；ROS 2 Control文档用于控制框架的时钟选择。不同版本的API、内核能力和实现细节可能变化，落地时需锁定版本。当前无目标硬件实测数据。
