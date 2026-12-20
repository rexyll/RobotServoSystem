# 56.471 来源摘要：非匀速运动下编码器速度估计动态误差

## SRC-01-1416 — Transmission error monitoring method of hydraulic excavating machinery based on M/T algorithm
- Frontiers in Mechanical Engineering, 2025. https://doi.org/10.3389/fmech.2025.1425211
- 用途：M/T 估计输出作为采样区间平均速度，以及加速度与采样周期造成动态误差的问题背景。仅引用问题定义，不移植特定设备公式或参数。
- 限制：液压挖掘机械场景与机器人伺服不同，其假设不可直接泛化。

## SRC-01-1417 — Hace et al., Accurate FPGA-Based Velocity Measurement with an Incremental Encoder by a Fast Generalized Divisionless MT-Type Algorithm
- Sensors, 2018, 18(10), 3250. https://doi.org/10.3390/s18103250
- 用途：MT 速度值对应编码器脉冲限定的测量区间平均速度；脉冲区间与控制采样时刻并非天然一致。
- 限制：不复现论文 FPGA 估计算法。

## SRC-01-1418 — Velasco et al., Velocity and acceleration estimation for optical incremental encoders
- Mechatronics, 2010, 20(1), 20–26. https://doi.org/10.1016/j.mechatronics.2009.06.010
- 用途：编码器位置量化、数值微分对量化误差的放大、边沿时间戳速度/加速度估计背景。
- 限制：不复现论文拟合/skip 方法。
