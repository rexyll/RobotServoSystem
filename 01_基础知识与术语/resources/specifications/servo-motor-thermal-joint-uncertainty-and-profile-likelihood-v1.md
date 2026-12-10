# 伺服电机热模型联合参数不确定度与 Profile Likelihood 规范 V1.0

## 1. 目的
本规范承接56.210～56.214，将热模型输入不确定度由独立边缘抽样扩展到可声明的联合依赖结构，并补充基于似然剖面的参数区间分析。支持56.210单节点绕组等效模型与56.211多节点LPTN模型。联合Monte Carlo传播的是调用方指定的输入联合分布；Profile Likelihood分析的是给定校准数据、模型和观测误差假设下的参数可辨识性。二者不可混为一谈。

## 2. 联合参数不确定度传播
工具 `servo_motor_thermal_joint_inference.py` 的 `operation=joint_uncertainty` 支持两种依赖方式：
- `independent_marginals`：保持56.213既有独立边缘分布模式；
- `gaussian_copula`：用户提供每个不确定输入的边缘分布和与输入顺序一致的潜在标准正态相关矩阵。

Gaussian Copula实现：检查矩阵为有限值方阵、对称、对角为1、元素位于[-1,1]且半正定（允许奇异半正定矩阵）；通过半正定Cholesky分解生成相关潜在标准正态样本；经标准正态CDF转换成概率，再映射到normal、lognormal、rectangular或triangular边缘分布；将采样值应用于56.210/56.211模型字段并重新求解。

重要：输入矩阵表示潜在标准正态变量的相关系数。对于非正态边缘，它通常不等于变换后物理参数的Pearson相关系数。工具同时输出潜在矩阵和Monte Carlo样本得到的输入Pearson相关矩阵，二者语义分开记录。不得将非正态参数期望的Pearson相关值直接填入Copula矩阵并认为数值不变。

边缘分布、相关矩阵、边界和随机种子必须由调用方基于实测、辨识、制造商资料或明确估算给出；程序不从空缺数据推断相关性。Rth/Cth/热容/热阻等正值参数必须保持正支持域，损耗等非负输入不得产生负值。程序报告输出均值、标准差、最小值、2.5%/中位数/97.5%经验分位数和最大值。经验输出分位数不是参数置信区间、独立验证误差区间、保证覆盖区间或产品温度额定值；模型形式误差、遗漏热路径和未列参数不会自动传播。

## 3. Profile Likelihood
### 3.1 似然假设
`operation=profile_likelihood`只接受`calibration_runs`。每条观测包括模型输出键、实测温度及大于零的测量标准不确定度。V1采用相互独立、标准不确定度已知的高斯观测误差，目标函数为加权卡方：
`chi_square = sum(((T_model - T_measured) / measurement_standard_uncertainty)^2)`。
当前不估计共同残差方差，不支持观测协方差矩阵、自相关残差或共享系统误差。若温度时间序列有明显相关性，应先建立更合适的统计误差模型，不得机械套用当前独立观测假设。

### 3.2 目标参数固定、干扰参数重估
候选参数数量限制为1～4个。先对全部候选参数进行有界拟合。随后对每个目标参数逐一固定在用户给定网格值，并对其余候选参数（nuisance parameters）重新执行有界坐标搜索/黄金分割线搜索。记录profile目标值、相对最小值的Delta chi-square和干扰参数轨迹。固定目标参数而不重新优化其余参数只是目标函数切片，不是Profile Likelihood。

### 3.3 区间与边界
当前只支持单参数渐近95%似然比阈值Delta chi-square <= 3.8414588207（自由度1）。区间阈值交点使用相邻网格点线性插值。若阈值未在用户给定搜索边界内越过，报告为边界截断/未闭合；不将用户输入参数边界伪装成数据识别出的置信区间端点。若网格上存在分离的阈值内区域，附加标记disconnected grid confidence set。

名义95%阈值的渐近近似可能在小样本、参数贴边、误差分布错设、相关残差、局部最优和模型非线性强时失准。有限profile网格及线性插值可能遗漏狭窄或分离区域。当前优化器是简化有界坐标搜索，不保证多峰/强耦合目标的全局最优；不等同于Fischer & Lewis (2021)提出的鲁棒区间算法。

## 4. 校准/验证隔离
工具接口仅接收calibration_runs，没有validation字段。不得把56.213独立验证run/profile交给此工具拟合参数。参数Profile区间只解释为当前校准数据、当前模型及指定似然假设下的区间；独立验证仍由56.213流程处理，56.214残差诊断用于检查验证误差结构。不得观察validation残差后回调参数范围、目标函数或阈值。

## 5. 文件与命令
- 工具：`resources/tools/servo_motor_thermal_joint_inference.py`
- 测试：`resources/tools/test_servo_motor_thermal_joint_inference.py`
- Schema：`resources/schemas/servo-motor-thermal-joint-inference-v1.schema.json`
- 合成联合UQ：`resources/examples/servo-motor-thermal-joint-uq-synthetic-input-v1.json`
- 合成Profile：`resources/examples/servo-motor-thermal-profile-synthetic-input-v1.json`
- CSV：`servo-motor-thermal-joint-parameter-correlation-v1.csv`、`servo-motor-thermal-profile-calibration-observations-v1.csv`
- 规范引用：JCGM 101:2008、Raue et al. (2009)、Lam et al. (2022)、Simpson & Maclaren (2023)、Fischer & Lewis (2021)。

运行：
```bash
python servo_motor_thermal_joint_inference.py ../examples/servo-motor-thermal-joint-uq-synthetic-input-v1.json --output /tmp/servo-thermal-joint-uq.json
python servo_motor_thermal_joint_inference.py ../examples/servo-motor-thermal-profile-synthetic-input-v1.json --output /tmp/servo-thermal-profile.json
python -m unittest -v test_servo_motor_thermal_joint_inference.py
```

## 6. 工程报告最低要求
报告应记录精确电机/序列号、安装与冷却、损耗边界、热网络版本、参数目标映射与来源等级、边缘分布依据、相关矩阵估计样本和方法、随机种子及抽样数、温度测点/校准/时间同步不确定度、calibration run隔离、似然误差模型、参数搜索边界/网格/优化器和端点截断状态。相关矩阵若来自实测/辨识，保留样本量、变量变换、异常处理和估计不确定度；不得对统计相关作物理因果解释。

## 7. 证据边界
本轮案例全部为synthetic_calculation，仅验证代码行为与合成参数回收。没有真实电机参数联合测量、相关性估计、Profile Likelihood真实置信区间、热台架/HIL/实机验证；不支持产品额定工作制、温度等级或安全认证结论。
