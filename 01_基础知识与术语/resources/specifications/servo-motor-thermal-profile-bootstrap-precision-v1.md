# 伺服电机热模型 Bootstrap 复制数敏感性与端点精度规范（56.221）

## 1. 目的

本规范在56.219自适应Profile Bootstrap区间和56.220网格/随机种子稳定性审计之上，评估Bootstrap复制数B对置信集合端点的影响，并按预先声明的数值精度目标进行分阶段停止。

输出回答三个不同问题：
- B增加时，端点和连通分量是否趋于稳定；
- 当前B下，Bootstrap临界值分位数Monte Carlo不确定度是否已经足够小；
- 参数端点二分括区本身是否已经足够窄。

它不声称证明B趋于无穷时的精确端点，也不证明名义统计覆盖率。

## 2. 设计矩阵与共同随机数

输入包括56.219 adaptive interval配置、严格递增的Bootstrap复制数阶梯、至少两个随机种子和精度门限。默认每一B阶段使用所有种子，形成B×seed配置矩阵。

每次运行固定：
- 热模型类型、每组工况、观测值及已知协方差；
- Profile置信水平；
- 初始网格点数、端点二分轮数、总Profile点评估预算和参数括区容差；
- 优化器起点数及坐标搜索轮数。

仅改变：
- 每个候选零假设点的Bootstrap复制数B；
- 复制数敏感性设计中的随机seed。

对相邻B阶段采用相同seed。56.219按基础seed和候选参数值派生每个Profile点seed；56.218在该点内部按固定随机序列生成Bootstrap观测。随机抽样顺序不变时，更大的B使用同一伪随机序列前缀再追加后续复制，因此同一个seed可形成嵌套的模拟样本。不同seed用于检查seed敏感性，不把它们解释为跨实现的数学独立流保证。

当前工具在每个B检查点重新执行Profile过程；虽然随机序列前缀相同，但较小B的拟合会被重新计算，并未缓存/续跑先前复制的优化器结果。这一点会计入耗时并在后续性能优化中考虑。

## 3. 端点精度指标

对每次Adaptive Profile结果的每个置信集合分量，提取下限和上限端点。

### 3.1 相邻B端点偏移

对固定seed比较相邻B阶段端点：
\[
\Delta_{\psi,e}(B_j,B_{j-1})
=\left|\hat\psi_{e,B_j}-\hat\psi_{e,B_{j-1}}\right|
\]

其中e表示下限或上限。单位沿用目标热参数单位，例如热阻K/W、热容J/K。最大有限端点偏移必须不超过调用方声明的endpoint_stability_tolerance。

该偏移是有限B阶梯间的数值变化量，不是到理想B→∞端点距离的置信上界；随机波动可能使两个相邻B的端点偶然接近。

### 3.2 参数二分括区宽度

每个端点还必须满足56.219二分括区宽度不超过同一个参数单位容差，并且二分已显式达到parameter_tolerance。若端点被参数搜索边界截断、括区缺失或Profile点预算耗尽，则不能宣称端点精度达标。

### 3.3 临界值分位数Monte Carlo宽度

端点括区两侧各有一条Profile点，其Bootstrap临界值均附带由二项分布/顺序统计量得到的95% Monte Carlo区间。两侧都必须有有限上界，并且每个区间的宽度（LR统计量单位）不超过maximum_critical_value_mc_interval_width。

这一门限与端点偏移的参数单位不同，不能混用。它评估的是经验Bootstrap临界值分位数本身的Monte Carlo精度。

### 3.4 拟合和歧义质量

还必须同时满足：
- 端点两侧的Bootstrap接纳判定均无Monte Carlo歧义；
- 端点两侧没有失败Bootstrap复制；
- 端点两侧约束/无约束优化器没有非收敛拟合；
- 没有搜索边界截断；
- 搜索点数预算未耗尽；
- 比较两侧的置信集合连通分量数量一致。

任何一个条件失败都会阻止阶段被视为稳定。

## 4. 分阶段自适应停止规则

用户预先给出B阶梯（20～500）、minimum_bootstrap_replicates、端点容差、临界值Monte Carlo区间最大宽度和要求连续通过的阶梯转换次数K。

从最小B开始，逐阶段：
1. 对每个seed运行一次Adaptive Profile；
2. 从前一个B阶段开始，对每个相同seed比较端点/分量；
3. 在当前B阶段对所有seed两两比较端点；
4. 检查各次运行的端点二分括区、临界值Monte Carlo宽度、歧义、拟合收敛和搜索预算；
5. 只有当当前B不小于最小复制数，且所有相邻B比较/同B seed比较/端点质量检查均通过，才记为一个“稳定阶梯转换”；否则连续稳定计数清零。

当连续稳定阶梯转换数达到K时，提前停止；否则继续到计划中的最大B。若最大B仍未满足，输出“达到最大计划复制数但精度目标未达成”，不将其包装成精度合格。

建议报告级研究预先规定目标端点绝对变化容差、目标临界值分位数Monte Carlo区间宽度、最小B、至少两个连续稳定阶梯转换、多个随机种子，以及足够细的参数Profile网格和端点二分预算。

不能用一个固定经验数字（例如100、500或1000）替代这些精度判据。不同置信水平、LR分布尾部形状和模型设计对所需B的影响不同。

## 5. 状态解释

- ADAPTIVE_STOP_CRITERIA_MET：预设的数值停止准则全部满足。
- BOOTSTRAP_COUNT_SENSITIVE_AT_MAX_EVALUATED_B：复制数阶梯间仍观察到超容差端点偏移。
- MAX_BOOTSTRAP_REPLICATES_REACHED_WITHOUT_PRECISION_TARGET：已到最大计划B，但Monte Carlo区间宽度、端点括区、搜索预算、拓扑或拟合质量等条件未全部达标。

即使第一类状态通过，也只能说在本次模型/设计/参数空间/优化设置/seed集合和预设容差下，端点数值达到所定义的稳定条件；不能说得到了理想的无限B端点、名义覆盖率或真实电机热参数保证。

## 6. 输入与输出

输入Schema：servo-motor-thermal-profile-bootstrap-precision-v1.schema.json。嵌套adaptive_interval_case复用56.219输入。

输入要求：
- bootstrap_replicate_schedule：严格递增的整数B列表，20～500；
- random_seeds：至少两个整数seed；
- minimum_bootstrap_replicates：允许停止的最小B；
- required_consecutive_stable_increments：连续稳定阶梯转换数；
- endpoint_stability_tolerance：目标热参数单位；
- maximum_critical_value_mc_interval_width：LR统计量单位；
- maximum_configuration_runs：限制B×seed组合数。

输出保留每次B/seed配置、端点/括区、临界值Monte Carlo宽度、失败/非收敛和运行耗时，逐阶梯比较、停止原因及局限。

## 7. 限制

- 每次B检查点重新运行完整Adaptive Profile，因此相同seed的旧复制前缀会重新计算；这不是带缓存的在线追加执行。
- 相邻B端点变化较小不能作为到B→∞端点距离的严格置信上界。
- 种子数有限，无法给所有可能随机流的Monte Carlo变化建立严格上界。
- 对应临界值Monte Carlo区间与端点参数偏移使用不同单位，并分别约束。
- 复制数增加不能纠正模型形式错误、漏掉热路径、错误损耗输入、未知噪声协方差或局部优化器问题。
- 所有CI示例均为synthetic_calculation；未执行真实目标电机温升数据、热台架、HIL或实机验证。
