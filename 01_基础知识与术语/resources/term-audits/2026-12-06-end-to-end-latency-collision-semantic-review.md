# 端到端延迟（End-to-end latency）术语碰撞语义复核与治理（2026-12-06）

## 1. 审查对象和结论

审查RBS-TERM-0296与RBS-TERM-1029。两条记录中文首选词相同，英文首选词仅存在大小写/格式差异。原定义分别为“控制链中明确指定源事件到目标事件之间的时间差”和“定义的输入事件到对应输出事件之间的总时间”，语义与测量范围一致，判定为类别A同义重复。

保留RBS-TERM-0296为唯一活动主条目；RBS-TERM-1029保留原始ID、定义、scope、source IDs、source clause和source version，标记历史映射并映射到0296。不删除、不重新编号。

## 2. 主条目定义及边界

统一定义：

> 对同一条可追踪事件实例，从预先定义的源事件发生到与其对应的目标事件发生所经历的时间差。对第i个命令、反馈样本或请求，端到端延迟定义为 L_e2e(i)=t_target(i)−t_source(i)。必须明确系统边界、方向、起止事件、时间戳位置、事件关联标识和时钟域；命令路径、反馈路径及闭环往返路径应分别定义和测量，不得将不同路径的数值混称为一个总延迟。

此定义是知识库的工程测量约定，不宣称为某一个协议或标准中的全局唯一术语定义。端到端延迟的数字只有在测量边界和事件关联方式一致时才可比较。

## 3. 与相邻实时指标的边界

| 指标 | 测量对象 | 核心边界 |
|---|---|---|
| 端到端延迟（0296） | 同一消息/命令/反馈实例的源事件至目标事件 | 跨线程、跨进程、跨设备或跨网络路径 |
| 命令年龄（0297） | 指定观察点的命令消费/使用时刻减命令生成时刻 | 当前命令数据的新鲜程度 |
| 响应时间（0294） | 任务释放基准到该任务完成时刻 | 任务级完成时延 |
| 计划释放至首次执行延迟（0292） | 预期释放至线程首次运行 | 任务启动前调度路径 |
| 周期长度偏差（0149） | 相邻同类周期事件间隔减标称周期 | 周期长度变化 |
| 周期事件时刻偏差（0260） | 实际事件时刻相对独立理想参考网格 | 时间相位/事件时刻偏差 |
| 任务释放抖动（1112） | 实际job release/READY相对预期释放 | 作业释放时间偏差 |
| DC同步误差 | 从站本地DC时钟相对参考DC时钟 | 时钟同步状态 |

若0296采用“命令生成→驱动应用消费”作为端点，其数值可与指定消费时刻的命令年龄相同，但语义不同；0296描述事件路径时间，0297描述某一时刻所持命令的陈旧程度。若0296端点刚好为一个任务释放到完成，其数值可能与任务响应时间一致，但应按对象/边界分别标注。

## 4. 来源核验与测量点依据

### 4.1 Linux内核时间戳

新增SRC-01-0564：Linux Kernel Documentation, Timestamping，https://docs.kernel.org/networking/timestamping.html（访问日期2026-12-06）。

- TX_SCHED时间戳位于packet scheduler之前；TX_SOFTWARE在驱动向网卡交付数据之前；TX_HARDWARE由网卡生成。
- RX_HARDWARE由网卡生成；RX_SOFTWARE在驱动将数据交给内核接收栈附近生成。
- TX_SCHED与TX_SOFTWARE之差可以帮助分离发送排队/调度区间；用户态send前的时间戳与TX_SCHED则可用于分析更早的软件协议处理时间。
- SOF_TIMESTAMPING_OPT_ID支持为发送包关联唯一标识，便于异步、乱序返回的时间戳与原始发送事件对应。
- 硬件时间戳需要网卡和驱动支持；TX completion可能反映设备向内核报告完成的时刻，并不总是实际在线发送时间。

因此，用户态send调用、TX_SCHED、TX_SOFTWARE、TX_HARDWARE、RX_HARDWARE、RX_SOFTWARE与从站应用消费是不同的事件边界。不能混用。

### 4.2 ROS 2 tracing

新增SRC-01-0565：ROS 2 ros2_tracing design document，https://github.com/ros2/ros2_tracing/blob/rolling/doc/design_ros_2.md（访问日期2026-12-06，rolling分支）。

文档说明通过消息标识或指针可将发布与订阅接收关联，并提供callback start/end、timer、executor和消息年龄等分析测点；线程READY至实际被调度的延迟也可纳入trace分析。此方法可建立ROS 2应用图中同一消息的因果追踪。

该页面属于rolling开发分支，结论按访问日期和分支记录。ROS 2 tracing只覆盖已有tracepoint及用户追加插桩的路径，不自动覆盖EtherCAT ESC、从站固件、伺服驱动器内部消费和电机物理响应。

### 4.3 既有来源

SRC-01-0173/0184为IgH EtherCAT Master 1.6.13应用接口文档，支持application time、DC reference/slave clock synchronization等实现映射，作为时间域背景资料；不能单独证明NIC实际发送、从站锁存或驱动器应用消费时刻。原1029的SRC-01-0486～0492保留为历史来源，分别涉及EtherCAT DC/实施指南/IgH API/Beckhoff DC/Linux实时调度和PROFINET IRT背景，不迁移为0296活动定义的直接证据。

## 5. 测量规范建议

1. **固定边界**：记录系统/设备版本、路径方向、源事件、目标事件和不包含的内部区段。
2. **配对样本**：每个事件携带命令ID、消息序列号、轴ID、周期序号或trace ID；处理重试、乱序、覆盖、丢弃及异步执行。
3. **标注测点**：例如用户态生成/提交、PDO process image更新、send调用、TX排队、NIC TX、从站接收、SM/DC锁存、驱动应用消费、编码器采样和主站反馈可用。不得把代理测点写成内部真实事件。
4. **统一时间域**：跨主机、NIC PHC、EtherCAT DC、从站本地时钟和应用时钟计算前，建立偏移/频率映射，标明同步方法、采样周期、漂移和不确定度。若时钟不可比，不应报告高精度端到端结果。
5. **流水线与并行执行**：只有同一事件实例、阶段边界连续且未重叠时才可把各段延迟相加。存在并行/重叠阶段时，用共同时间轴上的实际源/目标时间戳计算整体墙钟时间。
6. **统计与证据**：报告样本数、测量时长、min/median/mean/P95/P99/P99.9/max、阈值超限次数、未配对样本和丢失记录。高分位数必须结合样本量解释。
7. **测量盲区**：如果驱动器没有公开内部消费、ADC采样或PWM更新时间戳，只能报告最靠近可观察的PDO/SYNC/IO事件，并把未观测内部区间列为未知。

## 6. ID与关系处置

- RBS-TERM-0296：唯一活动主条目；完善定义、scope、来源及测量边界。
- RBS-TERM-1029：保留旧ID、原始定义和来源元数据，映射到0296；全库没有其他词条通过related_terms引用1029，因此无入向关系迁移。
- 0296与0292（release-to-first-run latency）、0294（response time）、0297（command age）建立相关关系，表示测量边界相邻但概念不等同。
- 原1029来源SRC-01-0486～0492留在历史行和来源登记，不将PROFINET IRT、Linux PREEMPT_RT或DC同步背景错误归入通用端到端延迟定义。

## 7. 已更新文件

- resources/datasets/robot-servo-terminology.csv
- resources/datasets/terminology-id-mapping.csv
- resources/sources.md（新增SRC-01-0564、SRC-01-0565）
- resources/webpages/end-to-end-latency-trace-and-timestamping.md
- 01.01_基本概念与定义.md（56.28.2、56.28.4及56.94.36）
- 章节README、根Taskplan、当日日志和全局碰撞清单

## 8. 验证结果

- 术语CSV：1205条记录、14列；ID唯一连续（0001–1205）。
- 历史ID映射台账：43条；legacy ID唯一，所有canonical target存在。
- 活动术语：1162条；活动中文首选词重复组50组、英文首选词重复组48组（英文大小写敏感、首尾空格清理后精确比较）。
- source_id未解析引用：0；related_terms未解析目标：0。
- 活动术语残留引用旧ID1029：0；映射目标存在性：通过。
- 0296为活动主条目；1029状态：历史映射（非首选条目）。

## 9. 审查限制

本轮核对Linux内核公开时间戳文档、ROS 2 tracing官方设计文档和知识库既有IgH API资料。没有在用户目标网卡配置SO_TIMESTAMPING，没有采集EtherCAT NIC硬件发送/接收时间戳，没有连接真实从站/伺服驱动器，也没有测量驱动器应用消费、编码器采样、PWM更新或机械运动响应。因此，本次完成的是术语和测量方法治理，不是目标机器人系统的端到端延迟性能验收。

## 10. 官方参考资料

- Linux Kernel Timestamping：https://docs.kernel.org/networking/timestamping.html
- ROS 2 ros2_tracing design document：https://github.com/ros2/ros2_tracing/blob/rolling/doc/design_ros_2.md
- ros2_tracing同行评审论文：https://doi.org/10.1109/LRA.2022.3174346
- IgH EtherCAT Master 1.6.13 API：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
