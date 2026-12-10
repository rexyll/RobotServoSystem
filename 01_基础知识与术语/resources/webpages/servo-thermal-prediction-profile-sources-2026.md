# 伺服电机热模型 Prediction Profile Likelihood / Validation Profile Likelihood 来源摘要

## SRC-01-1061 的方法补充

**Kreutz, Clemens; Raue, Andreas; Timmer, Jens (2012).** Likelihood based observability analysis and confidence intervals for predictions of dynamic models. *BMC Systems Biology* 6, 120. DOI: https://doi.org/10.1186/1752-0509-6-120。开放全文：https://bmcsystbiol.biomedcentral.com/articles/10.1186/1752-0509-6-120；PMC：https://pmc.ncbi.nlm.nih.gov/articles/PMC3490710/。发布日期：2012-09-05；访问日期：2026-12-10。

核心内容：
- Eq. (9) 将指定预测值作为非线性约束，对校准数据似然进行约束优化，定义Prediction Profile Likelihood（PPL）。
- Eq. (10) 以单自由度渐近卡方似然比阈值构造模型响应的预测置信区间。
- Eq. (12) 将一条未来验证观测z及其已知标准差SD加入校准残差目标，形成Validation Profile Likelihood（VPL）。
- Eq. (15)～(16)给出从VPL最优参数恢复PPL的关系：若VPL最优模型响应为z'，则从VPL目标中减去(z'-z)^2/SD^2对应的加权残差项，即得到z'处的PPL目标值。
- 论文强调PPL与VPL回答不同问题：PPL针对真实模型响应，VPL针对带测量噪声的验证数据点；VPL使用SD描述验证测量误差。

本项目工程实现：
- 复用56.215加权卡方校准目标；
- 在一维温度候选网格上重新优化所有候选热参数；
- 通过Eq. (16)从VPL扫描结果恢复PPL曲线；
- 对每一个profile点保留目标值、映射预测、参数解、优化收敛状态和恒等式误差；
- 所有模型输入和参数均需按目标产品/工况提供证据。

限制：论文的统计覆盖结论依赖似然及渐近近似假设；本项目的有限网格、确定性多起点和热模型结构不等于论文软件的完整实现。不得把合成CI写成真实电机预测覆盖验证。

## SRC-01-1063

**Fischer, A.; Lewis, M. (2021).** A robust and efficient algorithm to find profile likelihood confidence intervals. *Statistics and Computing* 31, 38. DOI：https://doi.org/10.1007/s11222-021-10012-y。访问日期：2026-12-10。

用于提醒Profile Likelihood计算中的边界搜索、数值效率和置信区间定位存在优化难点。56.217继续使用有限确定性多起点和有界坐标/黄金分割搜索，未声称实现论文的高效置信区间算法，也不保证多峰目标的全局最优。核验等级：E1（Springer出版页面/DOI元数据；全文访问情况以出版方页面为准）。

## 其他对照来源

- Simpson & Maclaren (2023), *Profile-Wise Analysis*, PLoS Computational Biology 19(9):e1011515，来源登记SRC-01-1060。
- Vanlier et al. (2012), *An integrated strategy for prediction uncertainty analysis*, Bioinformatics 28(8):1130–1135，来源登记SRC-01-1062。
