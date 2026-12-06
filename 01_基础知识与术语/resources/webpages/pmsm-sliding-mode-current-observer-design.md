# PMSM滑模电流观察器设计与诊断资料摘要（56.125）

访问日期：2026-12-06。以下为公开论文/出版商摘要的技术摘要，不复制论文全文。

## SRC-01-0723 — Sliding Mode Observer-Based Current Sensor Fault Reconstruction and Unknown Load Disturbance Estimation for PMSM Driven System
- 期刊：Sensors，2017；DOI https://doi.org/10.3390/s17122833；开放全文 https://pmc.ncbi.nlm.nih.gov/articles/PMC5751588/
- 摘要要点：将PMSM模型拆分为负载扰动子系统和传感器故障子系统，设计两个滑模观察器分别估计未知负载扰动和重构电流传感器故障；给出基于LMI的稳定性充分条件，并报告仿真与实验。
- 本库借鉴：故障/扰动解耦、增广状态和LMI设计思路。
- 限制：论文的模型假设、参数、传感器拓扑和实验平台不能直接代表本项目目标驱动器。

## SRC-01-0724 — Current Sensor Incipient Fault Diagnosis in PMSM Drive Systems Using Novel Interval Sliding Mode Observer
- 期刊：IEEE Transactions on Instrumentation and Measurement，Vol.73，2024；DOI https://doi.org/10.1109/TIM.2024.3351232；IEEE页面 https://ieeexplore.ieee.org/document/10385145/
- 摘要要点：采用混合逻辑动态模型描述渐进传感器故障、参数扰动和未知扰动；通过状态增广与坐标变换重构故障状态，设计自适应区间SMO，利用重构状态残差及自适应上下阈值检测渐进和显著故障；出版商摘要称实验验证其准确性和鲁棒性。
- 本库借鉴：区间估计、双侧自适应阈值、早期故障识别。
- 限制：完整参数和实验边界须以论文全文核对；不得仅凭摘要复现其增益或性能指标。

## SRC-01-0725 — Fault Reconstruction Based on Sliding Mode Observer for Current Sensors of PMSM
- 期刊：2016；DOI https://doi.org/10.1155/2016/9307560；Wiley出版页面。
- 摘要要点：通过增广状态将传感器故障转化为等效执行器故障，采用αβ静止坐标系滑模观察器重构故障信号，并以逻辑算法隔离相电流传感器。
- 本库借鉴：故障状态增广和故障重构—隔离分层。
- 限制：故障重构依赖系统可观测性、输入匹配和模型假设。

## SRC-01-0726 — Current Sensor Fault Reconstruction for PMSM Drives
- 期刊：Sensors，2016；DOI https://doi.org/10.3390/s16020178；开放全文 https://www.mdpi.com/1424-8220/16/2/178
- 摘要要点：使用主动磁链模型和αβ电流SMO，通过等效控制方法降低未知扰动影响，并自适应重构间歇偏置、缓变偏置和突变增益故障；报告RT-LAB仿真与实验。
- 本库借鉴：等效注入与故障重构关系、扰动影响分析。
- 限制：文献中“等效控制”是特定结构推导结果，不应等同于任意低通后的切换信号。

## SRC-01-0727 — Current Sensor Fault Diagnosis Based on a Sliding Mode Observer for PMSM Driven Systems
- 期刊：Sensors，2015；DOI https://doi.org/10.3390/s150511027；开放全文 https://pmc.ncbi.nlm.nih.gov/articles/PMC4481899/
- 摘要要点：针对IPMSM使用扩展磁链观察器简化凸极影响，再以αβ电流SMO生成相电流传感器故障残差；论文报告突变增益和慢变偏置故障识别，并提供RT-LAB仿真与实验。
- 本库借鉴：IPMSM扩展磁链与电流诊断观察器分工、残差生成。
- 限制：需复核原文中的误差定义、增益条件和采样实现；不直接移植实验性能。

## 方法论注意事项
1. 文献中的连续时间Lyapunov推导、仿真和实验必须分别记录，不能用连续时间证明替代数字采样实现验证。
2. 无位置传感器SMO的反电势/位置估计与电流传感器诊断SMO目标不同。
3. 若测量电流用于滑模校正，必须分析其故障对观察器状态和后续残差的污染。
4. 文献试验平台不属于本仓库的SIL/PIL/HIL或实机验证证据。
