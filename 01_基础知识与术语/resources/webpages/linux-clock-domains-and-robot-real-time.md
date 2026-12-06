# Linux时钟语义与机器人实时性资料摘要

## SRC-01-0581 — Linux man-pages: clock_gettime(2)
URL：https://www.man7.org/linux/man-pages/man2/clock_gettime.2.html

Linux clock_gettime文档区分CLOCK_REALTIME、CLOCK_MONOTONIC、CLOCK_MONOTONIC_RAW、CLOCK_BOOTTIME等时钟。CLOCK_MONOTONIC不受墙上时间不连续跳变影响，但可能受频率调整且不计入系统挂起时间；CLOCK_MONOTONIC_RAW基于原始硬件时钟源，不受NTP频率调整；CLOCK_REALTIME可能因系统时间设置或同步而发生不连续跳变。内部周期时长测量通常应使用单调时钟域，跨域计算必须显式映射。C++ std::chrono::steady_clock的实际平台映射应由实现文档/目标环境确认，不能仅凭名称假设与DC或MONOTONIC_RAW相同。

## SRC-01-0582 — ROS 2 Design: Introduction to Real-time Systems
URL：https://design.ros2.org/articles/realtime_background.html

ROS 2设计文档区分hard/soft/firm real-time，并强调实时系统正确性包含“在正确时间完成”，不仅是低延迟。Firm实时系统中，超过截止时间的数据/计算结果可视为无效；系统应定义最大允许时延、deadline和可测量的时序边界。文档同时指出实时操作系统与用户代码必须共同满足确定性要求。

## SRC-01-0583 — ROS 2 Documentation: Real-time programming
URL：https://docs.ros.org/en/rolling/Tutorials/Demos/Real-Time-Programming.html

ROS 2实时编程文档强调周期实时循环需满足deadline和抖动约束，并避免page fault、动态内存分配/释放、无限期阻塞同步等非确定性操作。用于支撑周期线程过载与deadline验收原则，不作为EtherCAT多轴时间同步精度的来源。

## 工程应用边界

- 内部时长计算应使用已声明的单调时钟；墙上时间用于人类可读时间和跨重启日志关联。
- 不同clock_id之间不可直接相减，必须有offset/rate映射和误差估计。
- “deadline miss”“data age”“end-to-end latency”都必须先定义事件起点、终点、时间域和样本关联规则。
- ROS 2实时编程建议是软件实时性通用资料，不取代目标内核、主站、驱动器和硬件的时序测量。
