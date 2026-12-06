# 术语与证据审查：实时周期时基与周期唤醒

- 日期：2026-12-06
- 对应研究：56.131
- 审查对象：RBS-TERM-1359～1367

## 1. 关键概念边界

| 项目 | 正确理解 | 常见误判 |
|---|---|---|
| CLOCK_MONOTONIC | 本机周期任务常用单调等待时钟，不受墙上时间跳变影响 | 不受任何频率校正 |
| CLOCK_MONOTONIC_RAW | 原始硬件时钟观测，未受NTP/adjtime频率校正 | 可直接用于所有绝对睡眠API |
| TIMER_ABSTIME | 按绝对目标时刻睡眠，避免周期相位累积漂移 | 保证线程准时唤醒 |
| hrtimer | 高分辨率内核定时事件 | 任务WCET/WCRT得到保证 |
| Periodic epoch/phase | 多任务释放时间关系 | 线程同时创建即实现多轴同步 |
| Overrun | 周期或deadline约束被破坏 | 只需立刻补跑所有积压周期 |
| Clock-domain mapping | 对时钟域的偏移/频率/误差建模 | 纳秒单位相同即可直接相减 |

## 2. 设计风险

1. 相对睡眠累积漂移：用执行结束时刻重新 sleep(period) 会让执行时间和调度延迟逐轮累积。
2. EINTR遗漏：clock_nanosleep不会因SA_RESTART自动重启；绝对目标可原样重试。
3. 迟到忙循环：目标绝对时刻已经过去时调用会立即返回；必须检测missed release。
4. 错误的catch-up：控制器状态可能依赖实际dt；盲目补跑会导致连续高负载或状态错误。
5. 时钟域混用：MONOTONIC、RAW、TAI、PHC、EtherCAT DC有不同epoch和频率行为。
6. API误用：clock_gettime支持读取的clock ID不代表clock_nanosleep支持同一ID。
7. 框架默认值误用：ROS 2 Control的默认SCHED_FIFO优先级/update_rate不构成目标伺服配置建议。

## 3. 最低验收要求

- 记录clocksource、clockevent、clock_getres、内核版本、定时器配置和实际clock ID；
- 验证clock_nanosleep目标clock ID和TIMER_ABSTIME行为；
- 采集planned release、actual wake、release jitter、execution time、absolute deadline、completion lateness；
- 统计missed release、连续miss、过周期恢复策略和控制算法dt；
- 验证多个轴/任务共享epoch与phase offset的误差；
- 若涉及PHC/PTP/DC，记录同步方向、PHC状态、DC reference clock、offset/deviation和时钟映射；
- 在CPU/IRQ/NUMA压力下联合测量timerlat、控制任务周期、EtherCAT WKC与驱动器锁存边界。

## 4. 结论

术语可收录为工程定义，来源等级不代表目标平台实测。所有周期、相位、deadline、miss阈值和clock-domain mapping仍待目标主机、NIC、EtherCAT主站及驱动器实测确定。
