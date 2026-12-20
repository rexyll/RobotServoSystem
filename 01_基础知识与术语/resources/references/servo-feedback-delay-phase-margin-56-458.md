# 56.458 来源摘要：反馈延迟、跟踪误差与相位裕度

## SRC-01-1368 — Texas Instruments, Real-Time Control Reference Guide
- PDF：https://www.ti.com/lit/eb/slyy211/slyy211.pdf
- 文档标注日期：October 2021；访问日期：2026-12-20。
- 相关位置：系统设计章节“System stability”和“Delay”，印刷页 12–15。
- 用途：相位裕度定义；纯延迟的拉普拉斯形式 e^(-sT)；延迟的幅值为 1、相位为 -omega*T；说明延迟会消耗相位裕度并损害性能/稳定性。该资料是一般控制理论参考，不为任何具体机器人伺服提供允许时延阈值。

## SRC-01-1369 — Texas Instruments, Dual-Axis Motor Control Using FCL and SFRA On a Single C2000 MCU, SPRACO3
- PDF：https://www.ti.com/lit/an/spraco3/spraco3.pdf
- 文档标注日期：October 2019；访问日期：2026-12-20。
- 相关位置：第 4 节“PWM Update Latency for Dual Motor”，印刷页 5–7。
- 用途：电机电流环从反馈采样到 PWM 更新的延迟案例；讨论采样周期引入控制动作滞后，以及 sample-and-hold / transport delay 对高频性能与环路带宽的影响。文中微秒级指标只属于所描述的 C2000 参考平台和设计条件，不能作为通用伺服验收标准。

## SRC-01-1370 — imperix, Discrete control delay identification, PN142
- 页面：https://imperix.com/doc/help/discrete-control-delay
- 原始发布日期：2021-03-29；页面更新：2026-05-01；访问日期：2026-12-20。
- 用途：区分 sensing delay、control delay、modulator delay、switching delay；说明采样时刻到 PWM 更新的时间取决于 ADC、数据搬运、算法执行和调制时序。文中控制器硬件数据只适用于其列出的产品。

## SRC-01-1371 — University of Michigan, Control Tutorials for MATLAB and Simulink, Frequency Domain Methods for Controller Design
- 页面：https://ctms.engin.umich.edu/CTMS/index.php?example=Introduction&section=ControlFrequency
- 访问日期：2026-12-20。
- 用途：说明纯时间延迟在增益交越频率处增加相位滞后，及 phase margin 与 delay margin 的关系。作为经典频域分析教学资料；实际多交越/条件稳定系统仍须完整 Nyquist 或等价分析。
