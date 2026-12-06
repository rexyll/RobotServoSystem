# 电流反馈故障诊断算法参考资料摘要（56.123）

获取日期：2026-12-06。记录公开元数据/摘要及工程边界，不复制受版权保护全文。

## SRC-01-0712 — Current and Position Sensor Fault Diagnosis Algorithm for PMSM Drives Based on Robust State Observer
- Choi et al., IEEE Transactions on Industrial Electronics, 68(6), 5227–5236 (2021)
- DOI：https://doi.org/10.1109/TIE.2020.2992977
- IEEE：https://ieeexplore.ieee.org/document/9091899/
- 摘要：比例型全状态观察器结合扰动观察器处理模型不确定性；使用归一化残差进行诊断，并在7.5kW PMSM平台验证。
- 启示：残差归一化和扰动估计可降低部分负载/参数变化误报；实际效果依赖观察器结构和独立性。

## SRC-01-0713 — Current Sensor Incipient Fault Diagnosis in PMSM Drive Systems Using Novel Interval Sliding Mode Observer
- IEEE Transactions on Instrumentation and Measurement, Vol.73 (2024)
- DOI：https://doi.org/10.1109/TIM.2024.3351232
- IEEE：https://ieeexplore.ieee.org/abstract/document/10385145
- 摘要：通过状态增广和坐标变换重构渐进传感器故障，设计自适应区间滑模观察器，并利用重构状态残差和自适应上下阈值诊断渐进/显著故障。
- 启示：渐进故障需要阈值带/趋势特征，单一瞬时固定门限可能无法早期识别。

## SRC-01-0714 — Current Sensor Fault Diagnosis Based on a Sliding Mode Observer for PMSM Driven Systems
- Sensors 2015, 15(5), 11027–11049
- DOI：https://doi.org/10.3390/s150511027
- 开放全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC4481899/
- 摘要：使用扩展磁链滑模观察器和αβ电流滑模观察器生成相电流故障残差；论文报告对突变增益和缓变偏置的识别，并讨论RT-LAB/HIL仿真及实验。
- 启示：观察器可构建解析冗余，但依赖电机模型、扰动解耦和观察器参数。

## SRC-01-0715 — Experimental Validation of Current Sensors Fault Detection and Tolerant Control Strategy for Three-Phase PMSM Drives
- Machines 2023, 11(9), 873
- DOI：https://doi.org/10.3390/machines11090873
- 开放全文：https://www.mdpi.com/2075-1702/11/9/873
- 摘要：采用改进Luenberger观察器估算定子电流，完成故障检测、隔离和控制重构；实验平台为7.2kW PMSM与dSPACE 1104。
- 启示：实验结果只适用于论文平台和工况。

## SRC-01-0716 — A Fault-Tolerant Control Strategy for PMSM Drives With Current Sensor Fault
- IEEE Transactions on Industry Applications, Early Access (2026)
- DOI：https://doi.org/10.1109/TIA.2026.3683652
- 摘要：结合坐标变换残差、电流差分算子和异常持续时间降低误诊断；定位期间动态修正反馈，随后实施容错控制。
- 启示：故障定位阶段也要控制反馈过渡，避免直接切换造成电流冲击。

## 算法比较边界
- 归一化残差：降低量纲和运行点差异，但尺度必须由健康数据及工况分区建立。
- 滑模观察器：对特定匹配扰动具有鲁棒性，需控制抖振和噪声放大。
- Luenberger/扰动观察器：实现较直接，需分析参数失配和负载扰动敏感性。
- dq特征：可利用FOC内部信息，但速度、转矩、弱磁和饱和工况会改变基线。
- 三相和残差：提示一致性异常，不能单独唯一隔离三相中的故障通道。
