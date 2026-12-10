# 伺服电机热模型 Prediction Profile Likelihood 与 Validation Profile Likelihood 规范 V1.0

## 1. 目的

56.216的Profile-Wise方法把一维参数profile接受向量和二维参数联合置信网格映射到确定性热模型响应。该方法可作为整体似然预测集合的近似，但它不直接对某一个目标温度响应构造完整的预测profile曲线。

56.217补充Kreutz、Raue与Timmer提出的Prediction Profile Likelihood（PPL）和Validation Profile Likelihood（VPL）。工具选择一个目标工况的一个温度输出，扫描可能的温度值，并对每个候选值重新优化全部热参数。

## 2. 数学定义

### 2.1 校准数据似然

沿用56.215的独立高斯误差、已知测量标准不确定度假设。将两倍负对数似然去除常数项后写成加权卡方：

\[
\chi^2_{\mathrm{cal}}(\theta)
=\sum_{r,k}\left[
\frac{T_{\mathrm{model},r,k}(\theta)-T_{\mathrm{measured},r,k}}
{u_{r,k}}\right]^2
\]

\[
\hat{\theta}=\arg\min_\theta\chi^2_{\mathrm{cal}}(\theta)
\]

所有参数仅由calibration_runs拟合。

### 2.2 Prediction Profile Likelihood（PPL）

对目标工况的模型温度响应 \(q=F(D_{\mathrm{pred}},\theta)\)，PPL定义为：

\[
\mathrm{PPL}(q)=
\min_{\theta:F(D_{\mathrm{pred}},\theta)=q}
\chi^2_{\mathrm{cal}}(\theta)
\]

渐近单自由度95%预测置信集合满足：

\[
\mathrm{PPL}(q)-\chi^2_{\mathrm{cal}}(\hat{\theta})
\leq \chi^2_{1,0.95}=3.8414588207
\]

这里的PPL是对模型确定性响应/模型均值的置信集合，不含新观测噪声，也不包含模型形式误差。

### 2.3 Validation Profile Likelihood（VPL）

若未来验证测量值 \(z\) 具有已知标准测量不确定度 \(SD>0\)，则构造：

\[
\mathrm{VPL}^{SD}(z)=
\min_\theta\left[
\chi^2_{\mathrm{cal}}(\theta)
+\left(\frac{z-F(D_{\mathrm{vali}},\theta)}{SD}\right)^2
\right]
\]

VPL把一个未来带噪温度观测和既有校准数据同时放入似然，但不会把该未来观测加入校准run集合。验证置信集合满足：

\[
\mathrm{VPL}^{SD}(z)-\chi^2_{\mathrm{cal}}(\hat{\theta})
\leq \chi^2_{1,0.95}
\]

VPL/VCI的解释条件是：未来测量噪声近似零均值、独立高斯，且其标准不确定度已知。此处SD是未来测量链的标准不确定度输入，不是热模型形式误差。

### 2.4 从VPL恢复PPL

Kreutz、Raue与Timmer（2012）指出，给定候选验证值 \(z\) 和VPL最优参数 \(\theta^*(z)\)，其模型预测值

\[
q=F(D_{\mathrm{vali}},\theta^*(z))
\]

满足：

\[
\mathrm{PPL}(q)=
\mathrm{VPL}^{SD}(z)
-\left(\frac{z-q}{SD}\right)^2
\]

该关系可避免额外的非线性等式约束优化。56.217通过扫描一维验证温度网格、求解VPL，再去除已知测量残差惩罚恢复采样PPL曲线。

实现检查每个采样点的PPL恒等式误差；相同预测温度由多个验证候选点映射得到时，保留较低PPL值。该方法避免显式参数空间高维网格，但PPL仍受一维验证温度网格的采样密度与覆盖范围影响。

## 3. 输入与输出

- 校准输入：calibration_runs，每个run包含热模型工况、output_key、实测温度和测量标准不确定度。
- 参数输入：1～4个候选热参数、合法目标路径、初始值、上下界和特征尺度。
- 预测输入：prediction_scenarios，包含场景ID、单个热模型工况、输出键以及未来测量标准不确定度。
- 网格：默认41点，可在21～201点之间配置；温度搜索范围根据参数上下界的有效角点响应自动构造，再按未来测量SD两侧扩展。
- 优化：有界坐标搜索/黄金分割线搜索；校准与各个VPL点采用确定性多起点，profile温度扫描相邻点使用暖启动。
- 输出：最佳校准参数、PPL模型响应置信集合、VPL未来测量验证置信集合、各网格profile点、连通分量、搜索边界截断、优化器收敛标记及PPL/VPL恒等式误差。

## 4. 与56.216的区别

| 内容 | 56.216 Profile-Wise | 56.217 PPL/VPL |
|---|---|---|
| 参数区域 | 一维各参数profile向量及指定二维联合参数网格 | 对每个候选目标温度重新优化所有参数 |
| 预测响应 | 把接受参数向量代入热模型 | 对目标温度构建PPL曲线 |
| 未来测量噪声 | 仅另给±1.96u guard-band描述 | 将指定SD作为VPL似然项 |
| 高维参数扫描 | 一维/二维参数区域离散网格 | 一维目标温度网格 |
| 结果类型 | 模型响应点态置信集合近似 | PPL模型响应置信集合 + VPL带噪观测验证置信集合 |

两种方法的结果不应混称。PPL对应模型响应；VPL对应未来含测量误差的单次观测，两者区间大小和适用问题不同。

## 5. 运行与测试

工具：resources/tools/servo_motor_thermal_prediction_profile.py

测试：resources/tools/test_servo_motor_thermal_prediction_profile.py

输入Schema：resources/schemas/servo-motor-thermal-prediction-validation-profile-v1.schema.json

合成案例：resources/examples/servo-motor-thermal-prediction-profile-synthetic-input-v1.json

~~~bash
python servo_motor_thermal_prediction_profile.py ../examples/servo-motor-thermal-prediction-profile-synthetic-input-v1.json --output /tmp/servo-thermal-ppl-vpl.json
python -m unittest -v test_servo_motor_thermal_prediction_profile.py
~~~

## 6. 数值与统计限制

1. 多起点只包含有限个确定性起点，降低但不消除局部极小值/多峰问题；不能宣称全局最优。
2. PPL由离散VPL点映射恢复，不能保证扫描覆盖所有可能预测值、极窄置信段或分离模式；输出网格连通分量、单调性和边界标记。
3. VPL区间的未来误差仅按独立、高斯、已知SD的单次测量噪声建模；共享传感器偏差、时间相关、重复观测随机效应和过程噪声尚未建模。
4. 校准误差亦假设相互独立高斯且标准不确定度已知；实际存在温度测量漂移、共同时间同步误差和同传感器偏差时应扩展协方差/随机效应模型。
5. 单自由度95%阈值使用渐近卡方近似；小样本、边界参数、非高斯/相关残差和模型错设可能破坏名义覆盖率，必要时要做参数bootstrap或Monte Carlo阈值校准。
6. PPL/VPL均不自动覆盖模型形式误差、遗漏热路径、未建模冷却动态、损耗输入误差或产品间差异。
7. 结果不等于额定工作制、连续运行能力、热设计合格、产品认证、STO/制动安全或HIL/实机验证。

## 7. 来源

- Kreutz, Raue & Timmer (2012), *Likelihood based observability analysis and confidence intervals for predictions of dynamic models*, BMC Systems Biology 6:120, DOI 10.1186/1752-0509-6-120。PPL定义、VPL和VPL到PPL的恢复关系，复用来源登记SRC-01-1061。
- Simpson & Maclaren (2023), *Profile-Wise Analysis*, PLoS Computational Biology 19(9):e1011515，复用SRC-01-1060，作为对照方法。
- Fischer & Lewis (2021), *A robust and efficient algorithm to find profile likelihood confidence intervals*, Statistics and Computing 31:38，SRC-01-1063，用于profile数值优化问题的边界提示。

## 8. 证据边界

所有合成案例只验证软件计算和输入边界。没有目标电机真实独立热试验、实测热参数、未来验证温度覆盖率、热台架、HIL或实机证据。PPL/VPL置信区间只有在声明的模型、误差分布和测量不确定度假设成立时才具有相应统计解释。
