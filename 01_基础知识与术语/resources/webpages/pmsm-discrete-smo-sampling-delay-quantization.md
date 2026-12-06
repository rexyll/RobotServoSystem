# PMSM离散滑模观察器：采样、延迟与量化资料摘要（56.126）

访问日期：2026-12-06。

## SRC-01-0728 — Discrete-time sliding mode control based on disturbance observer applied to current control of permanent magnet synchronous motor
- 出版：IET Power Electronics，2021，14(4)，875–887；DOI https://doi.org/10.1049/pel2.12071
- 官方页面：https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/pel2.12071
- 要点：PMSM dq电流控制中的离散滑模控制与扰动观察器；建模时显式包含数字算法执行造成的延迟；讨论离散滑模每采样周期穿越滑模面的条件和Lyapunov稳定性分析。
- 本库用途：作为PMSM离散模型纳入计算延迟的依据。注意该论文研究的是电流控制器/扰动观察器，不是直接的电流传感器故障SMO。

## SRC-01-0729 — Discrete-time sliding mode controller based on backstepping disturbance compensation for robust current control of PMSM drives
- 出版：ISA Transactions，128 (2022)，581–592；DOI https://doi.org/10.1016/j.isatra.2021.10.032
- 官方页面：https://www.sciencedirect.com/science/article/pii/S001905782100553X
- 要点：PMSM离散滑模电流控制器显式考虑数字实现延迟，结合离散反步扰动观察器处理dq轴耦合、参数不确定性和负载扰动，并分析整体稳定性边界。
- 本库用途：强调控制器、观察器和执行延迟应联合建模。非电流传感器故障诊断实验。

## SRC-01-0730 — A discrete-time sliding mode controller and observer with computation time delay
- 出版：Control Engineering Practice，7(8)，1999，943–955；DOI https://doi.org/10.1016/S0967-0661(99)00044-1
- 官方页面：https://www.sciencedirect.com/science/article/abs/pii/S0967066199000441
- 要点：提出显式考虑计算时间延迟的离散滑模控制器与观察器，采用离散等效控制方法；页面报告直接驱动电机实验，给出1 ms采样与200 μs计算延迟的实验设置。
- 本库用途：支持计算延迟对离散滑模观察器设计和实验评价的重要性。其对象不是PMSM电流传感器诊断，实验数字仅属于该论文平台。

## SRC-01-0731 — Improving control effort in output feedback sliding mode control of sampled-data systems
- 出版：IET Control Theory & Applications；DOI https://doi.org/10.1049/iet-cta.2018.5080
- 官方页面：https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/iet-cta.2018.5080
- 要点：讨论采样保持系统下理想连续滑模不可实现，实际形成滑模面附近的准滑模运动/边界层。
- 本库用途：作为连续时间滑模与采样系统准滑模区别的理论背景；并非PMSM专用研究。

## SRC-01-0732 — Current Sensor Incipient Fault Diagnosis in PMSM Drive Systems Using Novel Interval Sliding Mode Observer
- 出版：IEEE Transactions on Instrumentation and Measurement，73 (2024)；DOI https://doi.org/10.1109/TIM.2024.3351232
- 官方页面：https://ieeexplore.ieee.org/document/10385145/
- 要点：将渐进传感器故障、参数扰动和未知扰动纳入混合逻辑动态模型，使用状态增广、自适应区间SMO和双侧自适应阈值诊断渐进及显著故障；出版商摘要称有实验验证。
- 本库用途：参考区间残差与自适应上下阈值思想。公开摘要未提供足够细节以复现离散增益和阈值参数。

## SRC-01-0733 — Current Sensor Fault Diagnosis Based on a Sliding Mode Observer for PMSM Driven Systems
- 出版：Sensors，15(5)，11027–11049 (2015)；DOI https://doi.org/10.3390/s150511027
- 开放全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC4481899/
- 要点：IPMSM扩展磁链观察器与αβ电流滑模观察器结合，生成相电流传感器故障残差；研究突变增益和慢变偏置故障。
- 本库用途：用于电流诊断架构背景；论文报告的RT-LAB和实验结果不属于本项目验证。

## 技术使用边界
1. SRC-01-0728/0729研究离散PMSM电流控制，不能直接当作电流传感器故障诊断观察器的实验验证。
2. SRC-01-0730是一般电机离散滑模控制/观察器实验，不应将其采样和延迟数值移植为目标驱动器参数。
3. SRC-01-0731支持准滑模概念，不提供本项目的具体边界层大小。
4. SRC-01-0732/0733与电流传感器诊断相关，但论文实验配置与本项目目标硬件不同。
