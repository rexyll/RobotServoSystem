# 周期抖动、周期事件时间误差与同步术语资料核验

> 获取日期：2026-12-06。本文为来源摘要和术语边界说明，不替代标准原文，也不复制受版权保护的标准全文。

## 1. ITU-R TF.686-2 — Time Interval Error (TIE)

- 官方目录：[ITU-R Recommendation TF.686-2](https://www.itu.int/rec/R-REC-TF.686-2/en)。
- 推荐书题名为 *Glossary and definitions of time and frequency terms*；TF.686-2版本沿革包括1990、1997及2002年修订。
- TIE描述被测信号相对参考时钟的相位/时间间隔差异；惯例上在总测量区间起点归零，关注随后累计的时间误差变化。
- 适用边界：时间与频率测量语境。它不是任意机器人任务的周期长度抖动定义；测量时必须声明被测信号、参考时钟和观测区间。

## 2. ITU-T G.810 — Synchronization network terminology

- 官方目录：[ITU-T Recommendation G.810](https://www.itu.int/rec/T-REC-G.810/en)。
- 版本：G.810 (08/1996)，题名 *Definitions and terminology for synchronization networks*。
- 该建议书在同步网络语境中定义time error序列；以参考时间为基准，可写为 x(t)=T(t)-T_ref(t)。TIE在观测间隔 τ 上表示两端time error之差，即 x(t+τ)-x(t)；MTIE则进一步关注给定观察窗口内的最大时间间隔误差。
- 适用边界：同步网络和时钟性能分析。单个周期事件相对理想时序网格的时刻误差 E_k 与TIE概念相关，但并不自动等于TIE；只有参考、事件、观测间隔及时间映射定义一致时，才可比较或换算。

## 3. Microchip — Time Domain Jitter Measurements

- 技术说明：[1. Time Domain Jitter Measurements](https://onlinedocs.microchip.com/oxy/GUID-1D280C8C-F53B-4B86-9983-CFCDD675337A-en-US-1/GUID-F70F3A95-BF0D-4F38-91C0-2C1ADA40A451.html)。
- 说明中区分period jitter（周期值相对均值的变化）、cycle-to-cycle jitter（相邻周期值之间的变化）和TIE（时钟边沿相对理想边沿位置的偏差）。
- 适用边界：时钟/振荡器信号的时间域测量术语说明，属于厂商技术资料，不是机器人伺服任务的统一规范。它用于说明“period jitter”“cycle-to-cycle jitter”和TIE不应互为无条件别名。

## 4. 对机器人伺服时序词条的使用建议

- **周期长度偏差 J_k**：同一周期事件相邻时间戳差 Δt_k=t_k-t_{k-1} 相对标称周期 T 的偏差，J_k=Δt_k-T。事件可为任务释放、任务开始、PDO发送、SYNC或采样触发，但每次测量必须固定同一事件定义与时间戳边界。
- **周期事件时刻偏差 E_k**：实际事件时刻 t_k 相对独立参考网格 t_ref+kT 的偏差，E_k=t_k-(t_ref+kT)。必须定义参考纪元、参考时钟和跨时钟域映射。
- **释放/唤醒延迟**：计划释放/定时器到期时刻与线程实际可运行或开始执行时刻之间的差；不得直接用它代替周期长度偏差。
- **EtherCAT DC偏差**：ESC本地时钟相对参考时钟的误差；DC同步良好不代表Linux主站线程按期运行、PDO按期到达或驱动应用在锁存窗口内消费数据。
- **通信到达偏差/端到端延迟**：必须定义发送、接收和消费事件边界，不能与上述时钟或任务指标混用。

本文件中的J_k和E_k是项目工程操作定义。除非相应标准或设备资料明确采用相同事件、参考和测量口径，不应将它们称作通用标准指标。
