# 伺服电机热模型 Profile-Wise 预测置信集合、参数联合置信域与独立验证规范 V1.0

## 1. 目的及术语

56.216承接56.213独立验证、56.214局部Fisher信息/实验可辨识性和56.215参数Profile Likelihood/联合输入不确定度，建立从参数置信集合到热模型温度预测置信集合的追溯链。

本规范区分四类对象：

1. **参数置信集合**：给定校准数据、热模型和似然假设下，参数向量中未被似然比检验排除的集合。
2. **模型响应预测置信集合**：把被接受的参数向量代入未来/目标工况的确定性热模型，对温度输出形成点态范围。
3. **观测预测区间**：还应描述未来观测误差/过程噪声及模型偏差。当前工具没有将这些额外随机项与参数集合卷积，因此不将模型响应置信集合冒充完整观测预测区间。
4. **独立验证覆盖率**：冻结模型和参数拟合后，在未用于拟合的独立run上，比较实测温度是否位于预测置信集合。小样本覆盖率只作描述统计，不证明名义95%覆盖保证。

## 2. Profile-Wise工作流

输入包括：
- calibration_runs：模型输入、节点/时段温度观测和标准测量不确定度；
- fitted_parameters：候选热参数目标、初始值、上下界和characteristic_scale；
- joint_parameter_ids：从候选参数中选取两个参数，定义二维profile的参数子空间；
- prediction_scenarios：目标工况热模型输入及输出键；
- held_out_validation_runs：可选，必须与校准run ID不重叠，只用于覆盖审查。

### 2.1 校准目标

复用56.215的独立已知方差高斯误差假设，最小化加权卡方：
[
\chi^2(\theta)=\sum_{r,k}
\left(\frac{T_{model,r,k}(\theta)-T_{measured,r,k}}{u_{r,k}}\right)^2
]
其中测量标准不确定度为调用方给定的正数，观测误差暂按相互独立处理。若温度序列存在自相关、共享传感器校准偏差、热状态漂移或共同时间同步误差，应先建立相应协方差/随机效应模型；当前工具不估计这些结构。

### 2.2 一维参数profile

每个候选参数依次固定在用户给定上下界的有限网格位置，其余候选参数重新优化。参数值所在profile点满足
[
\Delta\chi^2=\chi^2_{profile}-\chi^2_{min}\le 3.8414588207
]
时纳入单参数渐近95%置信集合（似然比自由度1）。将每条profile上符合阈值的完整参数向量分别代入预测工况热模型，得到单参数Profile-Wise预测范围。

### 2.3 二维参数联合置信域

用户指定两个候选参数作为interest parameters。将其固定在二维网格点，其他候选参数作为nuisance parameters重新优化。二维网格点满足
[
\Delta\chi^2\le 5.9914645471
]
时纳入渐近95%二维似然比置信域（自由度2）。该区域描述两个参数在当前模型和校准数据条件下的联合可接受关系；不是把两个一维边际区间简单做笛卡尔积。

二维网格是数值近似，窄小/弯曲/分离区域可能落在网格点之间而遗漏。提高grid_points并从不同起点复核；不要只凭粗网格宣称全局唯一或完整置信域。

### 2.4 预测置信集合组合

对每个prediction_scenario，工具输出：
- 每一个参数单独profile路径映射的预测范围；
- 合并所有单参数profile可接受向量的combined Profile-Wise prediction confidence envelope；
- 指定两参数二维profile置信域映射出的预测范围；
- 全局最佳拟合参数下的nominal_prediction。

这些区间/范围是**点态**模型响应预测置信集合。Profile-Wise文献展示了组合多个一维profile-wise预测集合以近似完整似然预测置信集合的方法，同时支持二维interest parameter扩展。本实现是工程化简化版，未证明包络在所有模型上具有精确名义覆盖率，也不等同于完整高维约束预测profile likelihood求解。

## 3. 独立验证和覆盖检查

held_out_validation_runs只在预测集合生成后读取。运行ID必须唯一，且不得与calibration_runs重叠。对每个验证run，工具用校准阶段确定的参数profile向量重新计算该验证工况的温度输出，再比较实测观测是否落入：
- combined profile-wise confidence envelope；
- 指定二维参数联合置信域映射出的confidence envelope。

同时输出实测值在区间外的距离、测量标准不确定度，以及将区间两侧各扩展1.96倍标准测量不确定度后的辅助检查。该guard-band仅用于显示仪器不确定度量级的影响，**不是概率校准后的观测预测区间**，不得把它纳入原始覆盖率主结果。

汇总coverage为计数和比例；验证run少时报告small-sample warning，不据此证明真实95%覆盖性能。不得根据验证覆盖差结果回调校准参数、参数边界、profile threshold或优化器直到“通过”；修模后必须重新建立独立验证数据集。

## 4. 数据接口与命令

- 工具：`resources/tools/servo_motor_thermal_profile_prediction.py`
- 测试：`resources/tools/test_servo_motor_thermal_profile_prediction.py`
- Schema：`resources/schemas/servo-motor-thermal-profile-prediction-v1.schema.json`
- 合成示例：`resources/examples/servo-motor-thermal-profile-wise-prediction-synthetic-input-v1.json`
- 模板：
  - `servo-motor-thermal-profile-wise-prediction-scenarios-v1.csv`
  - `servo-motor-thermal-profile-wise-validation-observations-v1.csv`
  - `servo-motor-thermal-joint-profile-region-v1.csv`

在tools目录执行：
```bash
python servo_motor_thermal_profile_prediction.py ../examples/servo-motor-thermal-profile-wise-prediction-synthetic-input-v1.json --output /tmp/servo-thermal-profile-wise-prediction.json
python -m unittest -v test_servo_motor_thermal_profile_prediction.py
```

## 5. 当前实现限制

- 参数估计与置信域建立沿用56.215的有界坐标/黄金分割优化器，不保证多峰/强耦合目标的全局最优；不执行Monte Carlo multiple-start全局多模态搜索。
- 一维profile和二维profile均按有限网格求值；二维区域可能受网格分辨率限制；当前最多4个拟合参数并选择其中2个作为interest pair。
- 使用单参数/二维渐近卡方似然比阈值；小样本、边界参数、非高斯/相关残差和模型错设可能破坏名义覆盖率。
- 预测区间是温度**模型均值/确定性响应**的点态置信集合；不包括模型形式误差、未建模热路径、损耗输入误差之外的系统偏差或未来观测误差分布。
- 不计算完整高维似然预测profile、同时全轨迹置信带、bootstrap覆盖校准、posterior predictive interval或完整预测分布。
- held-out覆盖检查只做观察值落入率；不证明模型验证标准符合、产品等级、热设计合格或连续工作制。
- 输出键限于56.210/56.211现有模型实际产生的节点/时段温度量；不插值任意时间点，也不自动导出温度云图。

## 6. 方法来源

- Simpson & Maclaren (2023) Profile-Wise Analysis：逐参数profile-wise预测、二维interest parameters以及组合预测置信集合。
- Kreutz, Raue & Timmer (2012) prediction profile likelihood：对预测量本身构造似然剖面置信区间，并提出validation profile likelihood概念。当前工具没有实现其约束预测profile方法，作为进一步升级路线。
- Vanlier et al. (2012) integrated prediction uncertainty strategy：提醒局部多模态、参数不确定度和预测不确定度需分开检查；当前优化器未实现其多起点模式搜索及Bayesian后验工作流。

完整受版权保护论文不复制；公开来源URL、作者、日期及方法适用边界记录在sources.md和网页摘要中。

## 7. 证据边界

本轮输入、校准观测、未来工况和验证数据均为synthetic_calculation。没有目标电机真实参数拟合、profile置信域、独立运行预测覆盖率、热台架、HIL或实机测试。程序CI仅验证代码/合成样例行为，不代表热模型物理精度或产品认证。
