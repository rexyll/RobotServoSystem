# 机器人伺服端到端延迟：事件关联、追踪与时间戳测点（资料摘要）

- 核验日期：2026-12-06
- 对应主术语：RBS-TERM-0296 端到端延迟 / End-to-end latency
- 历史重复ID：RBS-TERM-1029 → RBS-TERM-0296

## 1. 端到端延迟的工程测量定义

端到端延迟不是一个不带边界的固定数字。对同一条事件实例 i，定义：
[
L_{e2e}(i)=t_{target}(i)-t_{source}(i)
]
每项测试必须声明系统边界、方向、源/目标事件、测点、事件关联键和时钟域。常见机器人伺服路径包括：

- 命令路径：轨迹/目标生成 → 控制器接口提交 → PDO发送 → 驱动器接收/锁存 → 驱动器控制应用消费
- 反馈路径：编码器/传感器采样或锁存 → TxPDO更新 → 主站接收与解码 → 反馈进入控制器/状态估计
- 任务路径：预定任务释放 → 首次执行/任务完成；这通常属于release-to-first-run latency或task response time，不能不加说明地代称跨组件端到端延迟
- 闭环路径：只有当源事件、目标事件和事务关联确实定义为同一轮测量/控制响应时，才报告往返/闭环延迟

命令路径、反馈路径和闭环往返路径应分开报告，不把两个方向的独立统计简单相加。

## 2. Linux网络时间戳（SRC-01-0564）

官方文档：https://docs.kernel.org/networking/timestamping.html

Linux SO_TIMESTAMPING允许不同发送/接收事件使用不同时间戳：
- TX_SCHED：发送数据进入packet scheduler之前
- TX_SOFTWARE：驱动即将向网卡交付数据之前
- TX_HARDWARE：由网卡生成的发送硬件时间戳
- RX_HARDWARE：由网卡生成的接收硬件时间戳
- RX_SOFTWARE：驱动将数据交给内核接收栈附近生成的软件时间戳

这些时间戳测量的区间不同。TX_SCHED到TX_SOFTWARE的差异可反映发送排队/调度时间；TX_SOFTWARE不是实际线上发送时间的无条件替代。TX completion timestamp可能反映硬件向内核报告完成的时间，批量完成报告可能晚于真实发送时刻。硬件时间戳需要网卡和驱动支持。

若发送时间戳异步返回或报文乱序，应利用每包ID/序列字段与原始命令关联；不能仅按时间戳返回顺序与send调用顺序配对。

## 3. ROS 2 tracing（SRC-01-0565）

官方设计文档：https://github.com/ros2/ros2_tracing/blob/rolling/doc/design_ros_2.md

ros2_tracing设计覆盖publisher/subscription/service/client/timer/executor等事件：
- 将消息发布与订阅接收关联，可利用消息标识或指针追踪跨ROS抽象层和DDS的同一消息
- 将callback实例关联到消息/请求，并记录callback start/end
- 采集timer周期、executor spin周期、callback间隔与callback执行时间
- 分析message age（处理时刻减消息时间戳），以及线程READY到实际被调度之间的延迟

该文档位于rolling开发分支，报告中应记录访问日期/分支。ROS追踪能够观测已插桩的软件路径，但不会自动包含EtherCAT ESC、从站固件、伺服驱动器内部采样或电机功率级事件。

相关同行评审论文：Bédard et al., “ros2_tracing: Multipurpose Low-Overhead Framework for Real-Time Tracing of ROS 2,” IEEE Robotics and Automation Letters, 7(3), 6511–6518, published 2022-05-11, DOI: https://doi.org/10.1109/LRA.2022.3174346。研究报告了启用ROS 2 instrumentation时的消息端到端延迟开销测试；该数值属于论文所用配置/实验条件，不可视为所有机器人系统的通用开销保证。

## 4. 建议测点与时间戳配置矩阵

| 路径阶段 | 推荐测点 | 不能冒充的事件 |
|---|---|---|
| 应用生成命令 | 命令对象生成完成/提交队列时，附命令ID | NIC发帧、驱动器消费 |
| 任务调度 | expected release、READY、first-run、finish | 完整命令路径延迟 |
| PDO准备 | process image写入完成 | 驱动器已接收或锁存 |
| 主站发送 | send调用、TX_SCHED、TX_SOFTWARE、TX_HARDWARE分别记录 | 彼此等价 |
| 网络接收 | NIC RX hardware/software timestamp | 从站应用已消费 |
| 从站锁存 | ESC SM/DC event或驱动器公开的锁存时间戳 | 驱动器控制环必然在同一时刻消费 |
| 驱动器消费 | 驱动器/固件提供的应用消费时间戳或专用诊断事件 | 电机机械响应已经完成 |
| 反馈链 | 采样/锁存、TxPDO、NIC RX、主站解码、控制器取得状态 | 单一“反馈延迟”笼统值 |

设备不提供某个内部测点时，将其标为不可观测；可用代理测点（如PDO latch）时，必须以代理边界报告，不可声称测到了更内部的事件。

## 5. 跨时钟域和样本关联

1. 每条事件记录至少携带命令/消息ID、sequence、轴ID、周期序号、时间戳、时间源、测点名称及配置版本。
2. 所有跨主机、NIC PHC、EtherCAT DC、从站本地时钟和应用时钟的减法，必须先建立偏移/频率映射并记录误差/不确定度。
3. 当两个时钟域未同步，或映射不确定度已接近所需测量精度时，不应报告高精度端到端延迟；应改用共同硬件触发/时间基准，或将结论限制在同一时钟域可观测的区段。
4. 发生重试、乱序、丢弃、合并、队列覆盖、异步回调时，以事件ID和因果关系配对，不按日志相邻位置猜测。
5. 对分段流水线，只有阶段边界连续且属于同一事件实例时才可求和。存在并行和重叠执行时，应用实际统一时间戳测得的墙钟延迟，不能简单累加CPU执行耗时。
6. 报告样本数、运行时间、min/median/mean/P95/P99/P99.9/max、超阈值比例、丢失/未配对记录数和统计算法；高分位数须结合足够样本量解释。

## 6. 与相邻指标边界

- 任务释放抖动：预期job release与实际release/READY时间的偏差
- release-to-first-run latency：预期释放到线程首次执行的延迟
- response time：任务释放基准到任务完成
- command age：指定观察点上当前命令距离其生成时刻的年龄
- cycle-period deviation / periodic-event timing deviation：周期长度或相对理想时间网格的偏差
- DC synchrony deviation：本地DC时钟相对参考DC时钟的同步误差
- end-to-end latency：同一事件实例在预定源事件与目标事件之间的墙钟时间差

同一端点选择下，command age与端到端延迟可以数值相同；这不使两项成为同义概念。

## 7. 适用边界

Linux内核时间戳和ROS 2 tracing只提供其各自软件/网络层中已实现的事件测点。目标伺服驱动器的PDO锁存、固件消费、编码器采样和PWM更新必须核对产品手册、ESI或驱动器诊断接口；没有硬件测点时，应明示测量盲区。本摘要不是任何具体驱动器或机器人平台已经通过端到端延迟验收的证据。
