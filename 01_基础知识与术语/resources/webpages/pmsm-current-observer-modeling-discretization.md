# PMSM电流观察器建模与离散化资料摘要（56.124）

访问日期：2026-12-06。记录论文公开摘要和可公开资料，不复制论文全文。

## SRC-01-0717 — Current and Position Sensor Fault Diagnosis Algorithm for PMSM Drives Based on Robust State Observer
- IEEE Transactions on Industrial Electronics, 68(6), 5227–5236 (2021)
- DOI：https://doi.org/10.1109/TIE.2020.2992977
- 出版商页面：https://ieeexplore.ieee.org/document/9091899/
- 摘要要点：比例型全状态观察器与扰动观察器组合，处理非线性、参数和负载不确定性；部分最优方法确定观察器增益；用归一化残差诊断；论文报告7.5kW PMSM实验。
- 对本专题的意义：观察器增益、扰动补偿、残差归一化必须一起设计；仅有名义电机模型不足以保证诊断性能。

## SRC-01-0718 — Current Sensor Fault Diagnosis Based on a Sliding Mode Observer for PMSM Driven Systems
- Sensors 2015, 15(5), 11027–11049
- DOI：https://doi.org/10.3390/s150511027
- 开放全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC4481899/
- 摘要要点：IPMSM扩展磁链滑模观察器简化磁链模型，αβ电流滑模观察器生成相电流传感器故障残差；讨论突变增益和缓变偏置故障，并报告RT-LAB仿真及实验。
- 意义：αβ双观察器结构可形成解析冗余，但其独立性、参数假设和扰动解耦要按实际结构复核。

## SRC-01-0719 — Chattering Attenuation Disturbance Observer for Sliding Mode Control: Application to Permanent Magnet Synchronous Motors
- IEEE Transactions on Industrial Electronics
- DOI：https://doi.org/10.1109/TIE.2022.3189074
- 出版商页面：https://ieeexplore.ieee.org/document/9810961/
- 摘要要点：讨论滑模控制中的扰动观察器和抖振衰减，包含PMSM应用实验。
- 意义：扰动观察器可帮助抑制部分不确定性和抖振，但需区分控制扰动补偿与传感器故障诊断观察器。

## SRC-01-0720 — Research on an Improved Sliding Mode Observer for Speed Estimation in Permanent Magnet Synchronous Motor
- Processes 2022, 10(6), 1182
- DOI：https://doi.org/10.3390/pr10061182
- 开放页面：https://www.mdpi.com/2227-9717/10/6/1182
- 摘要要点：组合趋近律和反正弦饱和函数改善传统SMO的抖振与观察误差；论文报告Lyapunov分析、仿真和实验。
- 意义：连续边界层/组合趋近律是抖振折中方案；论文报告的速度估计结果不能直接外推到电流传感器故障诊断。

## SRC-01-0721 — An Improved Delay-Suppressed Sliding-Mode Observer for Sensorless Vector-Controlled PMSM
- IEEE Transactions on Industrial Electronics
- 公开作者稿：https://eprints.whiterose.ac.uk/id/eprint/162707/1/An_improved_delay_suppressed_sliding_mode_observer.pdf
- 摘要要点：针对传统sign函数SMO后置低通滤波引入的延迟，采用双曲函数切换项及Lyapunov增益设计抑制抖振与滤波延迟。
- 意义：观察器中的滤波延迟会改变相位/残差时序；诊断用途仍需独立验证其电流估计偏差。

## SRC-01-0722 — Current Signature Modeling of Surface-Mounted PMSM Drives With Current Sensors Faults
- IEEE Transactions on Energy Conversion, 38(4), December 2023
- 作者公开稿：https://www.iris.unina.it/retrieve/eff90b22-79d1-4169-9c6a-d8496ac99471/Current_Signature_Modeling_of_Surface-Mounted_PMSM_Drives_With_Current_Sensors_Faults.pdf
- 摘要/正文片段要点：分析电流传感器故障对FOC驱动电流特征的影响，并讨论观察器诊断结构对测量需求和扰动的影响。
- 意义：诊断残差与闭环控制行为耦合，观察器输入/反馈通道的选择会影响诊断可辨识性。

## 使用边界
- 文献中的无位置传感器SMO与本项目电流传感器故障诊断观察器不是同一个问题；只引用其抖振、滤波延迟、增益和离散实现方面的方法启示。
- 论文实验平台、参数、控制器和运行范围与目标伺服产品不同。
- 本专题公式按常见转子磁链定向dq约定整理；工程落地前必须核对Park符号、电流方向、极对数、单位和电机参数。
