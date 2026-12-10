# 伺服电机热模型残差诊断、局部可辨识性与试验覆盖度规范 V1.0

## 1. 目的

本规范承接56.210～56.213，进一步回答三个不同问题：
1. 验证集残差是否存在随时间、温度或负载变化的结构；
2. 在给定热模型、候选参数、测点噪声和候选试验输入下，参数的局部输出效应是否足够独立；
3. 计划试验是否覆盖所声明速度/转矩/环境等有限离散工况空间。

不得把上述问题简化为一个R²、RMSE或“矩阵满秩”结论。

## 2. 残差诊断

### 2.1 残差定义与数据来源
本项目工具采用：
e(t,node,run) = T_predicted - T_measured。
因此正残差表示模型高估温度；部分统计教材采用观测减预测，符号相反。跨工具比较时必须保留定义和符号。诊断输入应来自56.213的独立验证运行，不应把参与参数拟合的训练残差当作独立预测证据。

每一条run/node时序独立分析；不跨运行拼接残差计算自相关。不同传感器测点不能被合并为同一热节点。数据必须使用共同时间基准，并保留56.212的测量链和时间对齐不确定度记录。

### 2.2 数值诊断输出
servo_motor_thermal_residual_diagnostics.py输出：
- Bias、MAE、RMSE、残差样本标准差和最大绝对残差；
- 对残差—时间的一阶线性趋势斜率；
- Durbin-Watson描述统计量和指定滞后阶数的自相关；
- 残差正负号runs统计量；仅当正负样本数均足够时给出带连续性修正的正态近似p值；
- 对speed、torque、ambient等调用方声明因子的等数量分箱统计：每箱样本数、因子范围、残差均值/标准差/RMSE及绝对残差均值。

这些值是筛查摘要，不是正式的白噪声、平稳性、正态性或异方差检验。对样本较少、强周期、强非平稳和运行状态切换的残差，不能机械解释近似p值。建议结合残差—时间、残差—预测值、残差—因子和正态概率图做人工图形审查；本工具本身不绘图，也不自动修正模型。

残差随时间呈趋势可能提示冷却状态变化、环境漂移、参数漂移、试验顺序或模型遗漏；残差随转矩/速度/温度改变可能提示损耗分配、温度相关参数、冷却或动态效应未被模型充分描述。它们只是诊断线索，不自动证明具体物理原因。

## 3. 参数局部可辨识性与候选试验设计

### 3.1 输入与数值敏感度
servo_motor_thermal_experiment_design.py调用56.210单节点模型或56.211多节点LPTN真实计算内核。每个候选实验包含模型输入、profile/run ID、运行工况因子以及每个输出节点的测量标准不确定度。

针对候选参数，以用户提供的characteristic_scale和relative_perturbation计算有限差分：
S_ij = (d T_i / d p_j) * scale(p_j) / u(T_i)。
观测行对应每个run、loss segment结束时的一个节点温度；参数列对应候选Rth、Cth、热边、分项损耗等参数。标准不确定度作为独立行缩放输入，不自动识别相关性。

### 3.2 Fisher信息矩阵与秩诊断
工具计算F = S^T S、特征值/奇异值、按最大Fisher特征值比例截断的数值秩（rank_relative_tolerance作用于F的特征值比）、满列秩状态、条件数、参数敏感度列相关和满秩时的log(det(F))。

解释边界：
- 满列秩只说明在当前名义参数、所选输出、采样段、测量不确定度和数值容差下，灵敏度列在线性化局部具有独立方向。
- 条件数受参数尺度、输出尺度、测量噪声和有限差分步长影响；不得使用未经论证的统一“通过阈值”。
- 满秩不是结构可辨识性的证明，不证明非线性全局唯一性，也不证明所选热网络拓扑正确。
- 如果列高度相关或奇异值很小，应检查参数组合、扩充可观测节点、改变初始温度/负载脉冲/冷却条件/测量时间，或减少同时估计的参数。不得直接通过任意正则化掩盖信息不足。
- 本工具不求逆Fisher信息矩阵、不生成参数置信区间、不执行profile likelihood、贝叶斯后验或自动最优试验搜索。

### 3.3 运行工况空间覆盖度
用户为speed、torque、ambient等因子声明设计最小/最大范围与bin_count。工具报告：
- 每一因子各离散箱是否被至少一个实验命中；
- 多因子联合网格的已占用单元数、覆盖比例和最多100个未占用坐标示例；
- 实验run数量与唯一profile数量，重复profile只计作一个独立profile。

该指标是离散网格占用，不是连续空间覆盖，也不代表工况足够激励热模型；设计边界及分箱应由产品需求、预期工作域、热极限、风险和资源约束定义。实验超出申明范围时拒绝计算，避免静默外推。

## 4. 工具/数据接口

- resources/tools/servo_motor_thermal_residual_diagnostics.py
- resources/tools/test_servo_motor_thermal_residual_diagnostics.py
- resources/tools/servo_motor_thermal_experiment_design.py
- resources/tools/test_servo_motor_thermal_experiment_design.py
- resources/schemas/servo-motor-thermal-residual-diagnostics-v1.schema.json
- resources/schemas/servo-motor-thermal-experiment-design-v1.schema.json
- 两个合成示例及四张CSV模板。

在resources/tools目录运行：
python servo_motor_thermal_residual_diagnostics.py ../examples/servo-motor-thermal-residual-diagnostics-synthetic-input-v1.json --output /tmp/servo-residual-diagnostics.json
python servo_motor_thermal_experiment_design.py ../examples/servo-motor-thermal-experiment-design-synthetic-input-v1.json --output /tmp/servo-experiment-design.json

## 5. 报告与验收原则

正式项目报告必须同时保留模型版本/参数版本、精确电机和驱动器身份、安装/冷却配置、节点与测点映射、完整run与profile、时间同步、传感器不确定度、损耗来源、候选参数、扰动步长、工况范围、分箱规则、残差序列和图形审查结果。

任何接受阈值必须在观察验证数据前制定，并按产品用途和风险确定。残差有结构时先调查数据质量、传感器/同步、损耗分配、冷却和模型遗漏；局部参数可辨识性不足时先改善实验激励和测量设计，而不是输出虚假精度。

## 6. 证据边界

本轮所有算例仍为synthetic_calculation。工具测试不等同于目标电机的独立热模型验证。真实模型验证与参数辨识仍需目标电机试验、合格仪器、同步原始数据、已知损耗、代表性的独立运行剖面、测量不确定度、预先约定的指标和领域审核。
