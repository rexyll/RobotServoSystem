# PMSM自适应SMO增益与故障残差阈值：公开资料摘要

获取/核对日期：2026-12-06。以下记录仅摘录出版商/学术索引公开信息和摘要，不替代论文全文。

## 1. 自适应滑模增益（控制用途）

### SRC-01-0734
- 论文：Wenfei Liu et al., “An Adaptive-Gain Sliding Mode Observer with Precise Compensation for Sensorless Control of PMSM”
- 出版：Energies, 2023, 16(24), 7968；2023-12-08。
- DOI：https://doi.org/10.3390/en16247968
- 官方页面：https://www.mdpi.com/1996-1073/16/24/7968
- 公开摘要/正文要点：采用连续边界层Sat切换函数与自适应滑模增益，给出基于Lyapunov方法的稳定条件，并分析连续切换函数的估计延迟和补偿。论文对象是PMSM无位置传感器控制，目标为反电势/位置估计和抖振抑制，不是电流传感器故障残差阈值设计。
- 可借鉴：增益自适应应有明确稳定条件；边界层、增益和滤波延迟需联合分析。
- 不可直接移植：论文电机、采样、增益和实验结果不能作为本项目诊断观察器的目标参数或性能证据。
- 核验等级：E1，开放获取期刊页面。

## 2. 自适应阈值故障诊断（诊断用途）

### SRC-01-0735
- 论文：Aibeche Abderrezak and Kidouche Madjid, “Sensor Fault Detection, Localization, and System Reconfiguration with a Sliding Mode Observer and Adaptive Threshold of PMSM”
- 出版：Journal of Power Electronics, 2016, 16(3), 1012–1024。
- DOI：https://doi.org/10.6113/JPE.2016.16.3.1012
- 学术索引页面：https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereSearchBean.artiId=ART002107821
- 摘要要点：对三相AC/DC/AC变换器与PMSM驱动系统，使用abc电流、DC-link电压和转子速度/位置监测信号，通过滑模观察器生成残差与阈值，执行故障检测、定位和系统重构；摘要报告使用dSPACE DS1104进行实时实验。
- 可借鉴：多信号残差、阈值与故障定位/重构的整体框架；阈值需结合工况和残差特征。
- 限制：公开摘要不足以确认其所有阈值更新细节；不得仅凭摘要复制算法或参数。dSPACE实验平台不等于目标产品验证。
- 核验等级：E1，KCI学术索引页面/出版信息和摘要。

## 3. 复用的核心来源（不重复分配来源编号）

### SRC-01-0717 — IEEE TIE 2021 robust state observer
- DOI：https://doi.org/10.1109/TIE.2020.2992977
- IEEE页面：https://ieeexplore.ieee.org/document/9091899/
- 公开摘要描述比例型全状态观察器结合扰动观察器、归一化残差和闭环性能恢复分析，报告7.5kW PMSM实验。可作为模型不确定性下残差归一化与观察器结构设计参考。

### SRC-01-0724 / SRC-01-0732 — IEEE TIM 2024 interval SMO
- DOI：https://doi.org/10.1109/TIM.2024.3351232
- IEEE页面：https://ieeexplore.ieee.org/abstract/document/10385145
- 公开摘要描述电流传感器渐进故障状态增广、自适应区间SMO和自适应上下阈值，报告实验验证。该文对本专题渐进故障灵敏度和双侧阈值直接相关。

### SRC-01-0714 / SRC-01-0733 — Sensors 2015 current sensor fault diagnosis
- DOI：https://doi.org/10.3390/s150511027
- 开放全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC4481899/
- 研究IPMSM扩展磁链与αβ电流SMO，用于突变增益和缓变偏置故障残差；包括RT-LAB/HIL仿真和实验。适合参考故障模式与残差生成，不等于目标硬件阈值验证。

## 4. 研究结论与证据边界

- 自适应SMO增益属于观察器动态设计；自适应阈值属于故障判决设计。两者应有独立的边界、更新速率、状态门控和验证证据。
- 任何基于健康数据在线更新阈值的策略，都应在疑似故障或模型可信度下降时冻结/限幅，防止渐进故障被门限吸收。
- 对残差分布不能未经检验假设高斯；应比较均值/方差、MAD、经验分位数和工况条件包络。
- 本资源是公开页面摘要，不保存或转载付费论文全文；仅记录公开URL、书目信息、摘要要点和研究边界。


## 5. 稳健尺度统计参考（SRC-01-0736）
- NIST/SEMATECH e-Handbook：https://www.itl.nist.gov/div898/handbook/eda/section3/eda356.htm
- NIST说明尺度统计应关注分布中心附近和尾部的离散程度；MAD与IQR相较标准差对非正态长尾数据具有更稳健的有效性，但不同估计量的效率和适用条件不同。
- 因此，MAD不是所有残差分布的默认最优估计器。需要结合直方图、概率图、偏态/尾部、样本量和工况分层，必要时比较IQR、分位数及其他稳健尺度估计。
