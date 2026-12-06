# 56.133 官方资料摘要：Linux、PHC与EtherCAT DC长期时钟映射

研究日期：2026-12-07。此文件保存官方链接、必要摘要与使用边界，不复制第三方文档全文。

## SRC-01-0773 Linux Kernel — Timekeeping
URL: https://docs.kernel.org/timers/timekeeping.html
- clocksource提供系统时间推进的基础计数器；内核timekeeping层将其转换为CLOCK_MONOTONIC、CLOCK_REALTIME等时间域。
- 墙上时间校准与底层clocksource计数器是不同层次；不要将CLOCK_REALTIME的step/slew行为直接等同MONOTONIC的行为。
- 实际clocksource、频率和suspend特性需在目标系统检查。

## SRC-01-0774 Linux Kernel UAPI — PTP clock interface
URL: https://github.com/torvalds/linux/blob/master/include/uapi/linux/ptp_clock.h
- PTP_SYS_OFFSET、PTP_SYS_OFFSET_EXTENDED和PTP_SYS_OFFSET_PRECISE用于系统时间与PHC时间偏移/交叉时间戳测量。
- EXTENDED样本提供system-before、PHC、system-after时间三元组。
- Linux 6.12起EXTENDED结构保留字段中的首个字段用于clockid，允许选择交叉时间戳所用系统时钟；旧内核必须按其UAPI定义处理。
- PTP_MAX_SAMPLES等结构限制应以部署内核头文件为准。

## SRC-01-0775 Linux Kernel — Timestamping
URL: https://docs.kernel.org/networking/timestamping.html
- 网络硬件时间戳需由NIC驱动及硬件支持，并通过对应接口配置；硬件TX/RX timestamp与软件时间戳的测量位置不同。
- 硬件时间戳能力和实际配置需从目标驱动/NIC查询，不能由存在/dev/ptpN单独推断所有时间戳路径均已启用。

## SRC-01-0776 linuxptp — phc2sys(8)
URL: https://www.linuxptp.org/documentation/phc2sys/
- phc2sys用于同步两个或多个时钟，常见用途是系统时钟与PHC之间同步。
- 支持PI和linreg等clock servo；具有频率合理性检查、offset统计和采样数量选项。
- PTP时间尺度与UTC系统时间尺度可能不同；PHC、CLOCK_REALTIME之间的offset需按PTP状态维护。
- phc2sys不自动管理EtherCAT DC，且必须避免多个进程竞争调节同一时钟。

## SRC-01-0777 linuxptp — ptp4l(8)
URL: https://www.linuxptp.org/documentation/ptp4l/
- 提供PTP网络时钟同步、时钟频率估计和offset统计相关配置。
- ptp4l的servo/统计适用于PTP时钟域；不可直接视作EtherCAT DC reference clock控制环。
- 目标部署需核对时间戳模式、PHC关联、PTP profile、servo状态和频率估计窗口。

## 与IgH资料衔接
IgH 1.6 API：
https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- reference_clock_time只返回低32位System Time，并扣除参考时钟传输延迟；
- 必须在slave-clock synchronization datagram收到后读取；
- 该接口不是本地MONOTONIC/PHC/DC三方硬件cross timestamp。
