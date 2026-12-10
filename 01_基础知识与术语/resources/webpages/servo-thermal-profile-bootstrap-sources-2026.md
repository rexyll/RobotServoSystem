# 伺服电机热模型 Profile Likelihood Bootstrap 阈值校准来源摘要

## SRC-01-1064

**Tönsing, Christian; Steiert, Bernhard; Timmer, Jens; Kreutz, Clemens (2023).** Likelihood-ratio test statistic for the finite-sample case in nonlinear ordinary differential equation models. PLOS Computational Biology, 19(9):e1011417. Published 2023-09-22. DOI: https://doi.org/10.1371/journal.pcbi.1011417。开放全文：https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1011417。访问日期：2026-12-10。

论文要点：
- 似然比统计量映射到置信区间/显著性判定需要知道统计量分布；Wilks卡方近似需满足渐近条件、足够样本及参数位于参数空间内部等正则条件。
- 论文对19个已发表非线性ODE benchmark及对应数据设计进行参数化Bootstrap，比较经验LR分布和渐近阈值，发现有限样本情况下直接套用渐近阈值可能偏反保守，需要按经验分布校正。
- 数据/代码以Zenodo DOI 10.5281/zenodo.7738793公开；本文不复制其数据。
- 本项目56.218只借鉴逐null仿真、重拟合并形成经验LR分布的思路；热模型测试全部为synthetic_calculation。论文在生化/感染动力学ODE中的结论不自动等同伺服电机热模型结论。

核验等级E1（PLOS同行评审开放论文和DOI元数据）。

## 其他方法来源

- **Fischer, Samuel M.; Lewis, Mark A. (2021).** A robust and efficient algorithm to find profile likelihood confidence intervals. Statistics and Computing 31, 38. DOI：https://doi.org/10.1007/s11222-021-10012-y。研究RVM trust-region profile置信限算法，指出profile约束优化在非凸、强非线性、非可辨识和局部极值情况下的数值风险。56.218仍沿用有界坐标/黄金分割优化，不声称实现RVM。
- **Raue et al. (2009).** Structural and practical identifiability analysis of partially observed dynamical models by exploiting the profile likelihood. DOI：https://doi.org/10.1093/bioinformatics/btp358。复用来源登记SRC-01-1057。
