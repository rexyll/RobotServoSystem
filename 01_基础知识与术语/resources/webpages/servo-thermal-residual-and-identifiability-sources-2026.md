# 伺服电机热模型残差诊断与参数可辨识性资料摘要（2026-12-10）

## SRC-01-1051 — NIST/SEMATECH e-Handbook of Statistical Methods, 4.4.4 How can I tell if a model fits my data?
- 官方页面：https://www.itl.nist.gov/div898/handbook/pmd/section4/pmd44.htm
- 访问日期：2026-12-10。NIST指出高R²不保证模型拟合充分，残差图形分析是多数过程建模场景的重要工具；残差非随机结构可提示模型形式/遗漏因素不足。
- 用于56.214残差—时间与残差—因子审查原则。该页面为统计分析方法，不是伺服电机专用验收标准。核验等级E1（NIST官方页面）。

## SRC-01-1052 — NIST/SEMATECH e-Handbook of Statistical Methods, 5.2.4 Are the model residuals well-behaved?
- 官方页面：https://www.itl.nist.gov/div898/handbook/pri/section2/pri24.htm
- 访问日期：2026-12-10。页面讨论残差均值、近似独立性、方差一致性、直方图/正态概率图、运行顺序图、残差与预测值/因子设置关系，以及少量样本下图形诊断的局限。
- 本项目只采用残差结构检查思路；工具计算的DW、自相关和runs统计均为辅助摘要，不宣称完成NIST全部统计诊断。核验等级E1（NIST官方页面）。

## SRC-01-1053 — López C., Diana C.; Barz, Tilman; Körkel, Stefan; Wozny, Günter. Nonlinear ill-posed problem analysis in model-based parameter estimation and experimental design. Computers & Chemical Engineering, 2015, pp.24–42.
- DOI：https://doi.org/10.1016/j.compchemeng.2015.03.002
- 访问日期：2026-12-10。出版页面摘要指出通过灵敏度矩阵奇异值谱分析参数可辨识性/病态性，并讨论正则化和试验设计改善谱条件。
- 用于解释热参数估计中敏感度列相关、弱奇异方向和实验设计的数值边界；不直接移植论文算例。核验等级E1（Elsevier出版页面及DOI元数据；全文访问受限）。

## SRC-01-1054 — Lam, Nicholas N.; Docherty, Paul D.; Murray, Rua. Practical identifiability of parametrised models: A review of benefits and limitations of various approaches. Mathematics and Computers in Simulation, Volume 199, September 2022, pp.202–216.
- DOI：https://doi.org/10.1016/j.matcom.2022.03.020
- 访问日期：2026-12-10。摘要区分结构可辨识和实际可辨识：实际可辨识受模型结构、采样策略、测量噪声和系统输入影响；灵敏度/Fisher信息矩阵与模型化试验设计有联系；结构可辨识是实际可辨识的必要但不充分条件。
- 用于防止将本项目局部灵敏度满秩说成结构可辨识证明。核验等级E1（出版页面与DOI元数据；全文访问受限）。

## SRC-01-1055 — Romanovski, Mikhail. Heat experiment design: factors of identification error reduction. Inverse Problems in Science and Engineering, Volume 14, Issue 2, 2006, pp.129–152.
- DOI：https://doi.org/10.1080/17415970500171118
- 访问日期：2026-12-10。出版页面摘要讨论初始/边界温度和内部温度测量方案对热参数识别误差的影响。
- 用于说明初始条件、边界条件、测点安排是热参数辨识试验设计变量；不移植论文具体结论或误差数值。核验等级E1（Taylor & Francis出版页面及DOI元数据）。
