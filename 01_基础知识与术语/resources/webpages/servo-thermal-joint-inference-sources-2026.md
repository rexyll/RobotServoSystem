# 伺服电机热模型联合不确定度与 Profile Likelihood 来源摘要（2026-12-10）

## SRC-01-1056 — JCGM 101:2008
Evaluation of measurement data — Supplement 1 to the GUM: Propagation of distributions using a Monte Carlo method.
- BIPM官方页面：https://www.bipm.org/en/doi/10.59161/jcgm101-2008；DOI：https://doi.org/10.59161/JCGM101-2008。
- 访问日期：2026-12-10。
- 官方摘要说明Monte Carlo将输入量概率分布传播到模型输出；流程图以输入量的joint PDF作为抽样输入。本项目Gaussian Copula为用户给定相关结构的一种实现，不宣称完整符合JCGM 101。
- 核验等级E1（BIPM官方页面/标准摘要）；未复制标准全文。

## SRC-01-1057 — Raue et al. (2009)
Structural and practical identifiability analysis of partially observed dynamical models by exploiting the profile likelihood. Bioinformatics, 25(15), 1923–1929.
- DOI：https://doi.org/10.1093/bioinformatics/btp358；出版页面：https://academic.oup.com/bioinformatics/article/25/15/1923/213246。
- 访问日期：2026-12-10。
- 提出固定感兴趣参数并重新优化其他参数的profile likelihood，用于结构/实际不可辨识诊断及似然置信区间；用于本项目Profile定义，不复制论文代码。
- 核验等级E1（Oxford Academic出版页面和DOI元数据）。

## SRC-01-1058 — Lam, Docherty & Murray (2022)
Practical identifiability of parametrised models: A review of benefits and limitations of various approaches. Mathematics and Computers in Simulation, 199, 202–216.
- DOI：https://doi.org/10.1016/j.matcom.2022.03.020；出版页面：https://www.sciencedirect.com/science/article/pii/S0378475422001227。
- 访问日期：2026-12-10。
- 摘要讨论实际可辨识与实验方案/模型结构关系，支持区分局部FIM与数据条件下的参数实际可辨识性；全文访问受限，仅保留出版页面/摘要。
- 核验等级E1（Elsevier出版页面/DOI元数据）。

## SRC-01-1059 — Simpson & Maclaren (2023)
Profile-Wise Analysis: A profile likelihood-based workflow for identifiability analysis, estimation, and prediction with mechanistic mathematical models. PLoS Computational Biology, 19(9), e1011515, 2023-09-29.
- DOI：https://doi.org/10.1371/journal.pcbi.1011515；开放全文：https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1011515。
- 访问日期：2026-12-10。
- 论文展示profile likelihood在机理模型参数识别、估计和预测中的应用。本项目只实现参数profile，不包括该文Profile-Wise预测区间算法。
- 核验等级E1（开放同行评审期刊页面/全文）。

## 补充算法背景（未单独分配来源ID）
Fischer & Lewis (2021), A robust and efficient algorithm to find profile likelihood confidence intervals, Statistics and Computing 31, 38. DOI：https://doi.org/10.1007/s11222-021-10012-y。论文指出profile区间依赖受约束优化且存在数值困难。本项目简化有界坐标/黄金分割实现并非该文算法。
