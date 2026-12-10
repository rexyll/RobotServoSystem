# 伺服电机热模型 Profile-Wise 预测不确定度来源摘要（2026-12-10）

## SRC-01-1060 — Simpson, Matthew J.; Maclaren, Oliver J. (2023)
**Profile-Wise Analysis: A profile likelihood-based workflow for identifiability analysis, estimation, and prediction with mechanistic mathematical models.** PLoS Computational Biology, 19(9), e1011515, 2023-09-29.
- DOI：https://doi.org/10.1371/journal.pcbi.1011515
- 开放全文：https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1011515
- PubMed：https://pubmed.ncbi.nlm.nih.gov/37773942/
- 访问日期：2026-12-10。
- 论文提出Profile-Wise Analysis，将profile-likelihood参数置信集合传递到预测；构建逐一interest parameter的一维profile-wise prediction intervals，扩展到二维interest parameters，并组合逐参数预测置信集合以近似整体likelihood-based prediction confidence set。其目标是统一参数可辨识、估计和模型预测工作流。
- 本项目借鉴其一维/二维profile-wise和组合集合思路，但实现为有限网格+既有热模型求解器的工程简化版，不宣称完整复现论文算法、全局预测置信集或覆盖保证。
- 核验等级E1（开放同行评审期刊/全文和PubMed元数据）。

## SRC-01-1061 — Kreutz, Clemens; Raue, Andreas; Timmer, Jens (2012)
**Likelihood based observability analysis and confidence intervals for predictions of dynamic models.** BMC Systems Biology 6, 120 (2012).
- DOI：https://doi.org/10.1186/1752-0509-6-120
- 期刊页面：https://bmcsystbiol.biomedcentral.com/articles/10.1186/1752-0509-6-120
- PubMed Central：https://pmc.ncbi.nlm.nih.gov/articles/PMC3490710/
- 访问日期：2026-12-10。
- 论文提出prediction profile likelihood：将某一模型预测量固定为候选值，并对参数进行受约束似然优化，由此得到动态模型预测置信区间；还介绍validation profile likelihood用于解释带噪声validation experiment。该路线与本项目当前“参数profile可接受向量传播”不同，作为进一步算法增强方向。
- 核验等级E1（开放同行评审期刊/全文）。

## SRC-01-1062 — Vanlier, J.; Tiemann, C.A.; Hilbers, P.A.J.; van Riel, N.A.W. (2012)
**An integrated strategy for prediction uncertainty analysis.** Bioinformatics, 28(8), 1130–1135, published 2012-02-21.
- DOI：https://doi.org/10.1093/bioinformatics/bts088
- 出版页面：https://academic.oup.com/bioinformatics/article/28/8/1130/195126
- 访问日期：2026-12-10。
- 论文组合Profile Likelihood参数边界/可辨识性分析与Bayesian预测分布；讨论多个局部最优解可能导致模型预测差异，以及需要探索不同可接受模式。用于强调当前简化优化器没有多起点多模态搜索，单一局部最优profile不一定覆盖所有可接受模型解。
- 核验等级E1（Oxford Academic开放页面及论文元数据）。
