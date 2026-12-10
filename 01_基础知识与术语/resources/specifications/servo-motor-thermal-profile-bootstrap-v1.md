# 伺服电机热模型 Profile Likelihood 有限样本 Bootstrap 阈值校准规范 V1.0

## 1. 目标与背景

56.215～56.217使用单参数profile likelihood及单自由度渐近95%似然比阈值：
\[
\Delta\chi^2 \le \chi^2_{1,0.95}=3.8414588207
\]
Wilks渐近近似依赖正则条件、可辨识性、真实参数非边界及足够样本量。对非线性热模型、小样本、弱可辨识参数或搜索边界附近参数，固定阈值可能不具备标称覆盖率。

56.218为每一个参数零假设值独立执行参数化Bootstrap，直接估计该零假设下Profile LR统计量的有限样本分布，以经验分位数替代/对照渐近卡方阈值。另增加用户提供、已知且正定的观测误差协方差矩阵支持，供已知相关测温误差情形使用。

## 2. 统计定义

选择一个待检参数psi，其他热参数记为干扰参数lambda。对于候选零假设值psi0：
H0: psi = psi0

完整模型加权卡方最小值：
chi2_full(y) = min_(psi,lambda) chi2(y;psi,lambda)

约束模型Profile目标：
chi2_null(y;psi0) = min_lambda chi2(y;psi0,lambda)

Profile likelihood-ratio统计量：
D(y;psi0) = chi2_null(y;psi0) - chi2_full(y)

数值上若出现完整模型目标明显大于嵌套约束模型，视作优化不一致并将该复制标为失败，而不是把负LR解释为负统计量。

## 3. 参数化Bootstrap算法

对每个psi0分别进行：
1. 使用原始校准数据，在固定psi=psi0条件下重新估计所有干扰热参数，得到约束零假设MLE (psi0, lambda_hat0)。
2. 使用该约束零假设模型和原始试验设计生成B组模拟数据；每个观测的模型均值由该约束拟合热模型计算。
3. 按每个run的声明测量误差分布抽样。默认各观测独立高斯；若提供measurement_covariance_c2，使用该run已知协方差矩阵的Cholesky分解采样相关多元高斯测量误差。
4. 对每个合成数据集重新拟合完整模型，得到chi2_full,b；再将目标参数固定在同一psi0重新拟合干扰参数，得到chi2_null,b。
5. 计算每个复制的LR：D_b = max(0, chi2_null,b - chi2_full,b)。
6. 对B个有效复制的LR排序，按保守有限样本次序统计量位置：
   k = min(B_valid, ceil((B_valid+1)*(1-alpha)))
   取第k个值作为该psi0的Bootstrap临界值。它是有限B下离散的上分位估计，不能把小B阈值视为高精度尾分位数。
7. 将原始数据的观测Profile LR与Bootstrap临界值比较；同时报告渐近卡方临界值和两种判定是否一致。

Bootstrap必须在每个候选零假设值下单独生成样本，而不是只在全局MLE处生成一批样本再复用于所有零假设。不同null位置的LR分布可能不同，特别是参数边界附近。

## 4. 已知残差协方差

measurement_covariance_c2是run内按observations顺序排列的温度测量误差协方差矩阵，单位为°C²。矩阵必须：
- 与该run observation数量一致；
- 有限、对称、正定；
- 对角元素与各观测声明的标准不确定度平方一致。

目标函数使用广义最小二乘：
chi2 = r^T Sigma^-1 r

实现通过Cholesky三角求解计算白化残差，避免显式求逆。Bootstrap使用同一Cholesky因子生成相关高斯误差。

协方差来源必须由外部测量模型、仪器校准或有依据的估计给出。软件只校验矩阵数值性质，不推断时间相关、共享偏置或AR(1)参数。未提供协方差矩阵时，使用观测标准不确定度构造对角矩阵。

## 5. 输入与输出

工具：
- resources/tools/servo_motor_thermal_profile_bootstrap.py
- resources/tools/test_servo_motor_thermal_profile_bootstrap.py
- resources/schemas/servo-motor-thermal-profile-bootstrap-v1.schema.json
- resources/examples/servo-motor-thermal-profile-bootstrap-synthetic-input-v1.json

输入包含校准run、1～4个候选热参数、指定interest parameter、一到七个null_values、Bootstrap复制次数、seed、优化器预算和可选run协方差矩阵。复制数范围20～500；报告级尾分位数应显著增加复制数，并评估Monte Carlo误差。

输出包括：
- 原始全模型最优拟合及参数边界状态；
- 每个null值的约束拟合、观测Profile LR；
- Bootstrap LR全样本列表、摘要统计、经验临界值、次序统计量rank和复制失败数；
- 同一置信水平的渐近chi-square临界值及接受/拒绝判定对照；
- 协方差结构与相关矩阵摘要；
- 非收敛、嵌套关系数值异常及边界状态。

## 6. 统计与数值边界

- Bootstrap阈值条件于指定热模型、试验设计、约束null拟合、已知观测误差分布及协方差；不覆盖模型形式错误、遗漏热路径、损耗输入偏差和产品差异。
- 复制数量少时经验95%尾阈值离散且不稳定；20次仅用于CI和算法冒烟，不能作为真实工程置信阈值。
- 通过重复拟合并不能自动消除局部优化器失败；若nonconverged或failed replicates较多，应增加优化预算、改善参数缩放、扩展起点并复核单个复制。
- 参数边界使用约束零假设直接模拟，允许观察边界对LR分布的影响；结果仍不保证错设模型下的名义覆盖。
- 已知协方差模型只支持多元Gaussian；不估计协方差矩阵、AR(1)、传感器bias漂移、随机效应或过程噪声。
- 本版本为单一参数兴趣的逐null-value阈值校准；不自动搜索连续CI端点，不构造多参数同时置信域或整条轨迹同时置信带。
- 不得把Bootstrap/CI通过等同热台架验证、产品额定工作制认可或安全认证。

## 7. 运行

在tools目录：
~~~bash
python servo_motor_thermal_profile_bootstrap.py ../examples/servo-motor-thermal-profile-bootstrap-synthetic-input-v1.json --output /tmp/servo-profile-bootstrap.json
python -m unittest -v test_servo_motor_thermal_profile_bootstrap.py
~~~

## 8. 方法来源

- Tönsing, Steiert, Timmer & Kreutz (2023), Likelihood-ratio test statistic for the finite-sample case in nonlinear ordinary differential equation models, PLoS Computational Biology 19(9):e1011417, DOI 10.1371/journal.pcbi.1011417。采用其通过参数化Bootstrap比较经验LR分布与渐近阈值的核心思路；本文工程工具不复现论文全套模型或结论。
- Fischer & Lewis (2021), A robust and efficient algorithm to find profile likelihood confidence intervals, Statistics and Computing 31:38, DOI 10.1007/s11222-021-10012-y。引用其profile优化数值鲁棒性问题背景；本项目未实现RVM trust-region算法。
- Raue et al. (2009), profile likelihood identifiability analysis; 复用SRC-01-1057。
