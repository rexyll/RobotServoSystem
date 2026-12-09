# 56.186 校准参数估计与标定验证术语语义审查

- 日期：2026-12-09
- 归属：01.01「基本概念与定义」
- 审查范围：RBS-TERM-0929、0888及1191～1205
- 基线约束：V1.0任务基线冻结；不删除或重编号任何term_id。

## 1. 语义治理决策

| 术语ID | 处理 | 决策 |
|---|---|---|
| RBS-TERM-0929 | 活动首选 | Identifiability；扩展机器人运动学/零位参数估计适用范围，补结构/实际可辨识性及Jacobian条件 |
| RBS-TERM-1191 | 历史映射 | 与0929重复，映射至0929；保留原ID |
| RBS-TERM-0888 | 保持活动 | 运行期Operational Observability（日志、指标、事件与配置证据） |
| RBS-TERM-1192 | 改名并重定义 | State Observability；限定为从输出历史重构系统内部状态 |
| RBS-TERM-1193 | 修订 | Calibration Configuration：一个测量构型/姿态条件或构型设计，不等于完整数据集 |
| RBS-TERM-1194 | 修订 | External Metrology Reference System：仪器、靶标/探头、测量坐标系、校准状态及不确定度组成的系统 |
| RBS-TERM-1195 | 修订 | Laser Tracker：一种具体三维坐标测量设备，不等于完整外部计量参考系统 |
| RBS-TERM-1196 | 修订 | 固定残差正负约定，明确位置和旋转残差、单位与坐标系 |
| RBS-TERM-1197 | 修订 | WLS使用残差协方差逆或白化残差；区分方差倒数与标准差倒数 |
| RBS-TERM-1198 | 修订 | 记录Robust Loss类型、尺度和残差分组；说明不能修复系统偏差 |
| RBS-TERM-1199 | 修订 | 参数协方差仅在局部线性化/正确噪声模型/Jacobian秩等条件下近似成立 |
| RBS-TERM-1200 | 修订 | TCP Calibration估计法兰至TCP固定SE(3)变换 |
| RBS-TERM-1201 | 修订 | Robot Base Frame Calibration估计运动学基座到World/工作单元坐标系注册 |
| RBS-TERM-1202 | 修订 | Hand-Eye区分eye-in-hand与eye-to-hand，并声明变换方向 |
| RBS-TERM-1203 | 保留历史映射 | Measurement Uncertainty仍映射至0119；VIM定义由SRC-01-0124承担 |
| RBS-TERM-1204 | 修订 | Calibration Dataset保存原始观测、构型、时间、坐标、设备与版本追溯 |
| RBS-TERM-1205 | 修订 | Independent Validation Set在拟合和调参前隔离，按构型/轨迹/工作空间/工况分组 |

## 2. 数学边界检查

### 2.1 State Observability 与 Parameter Identifiability

对线性时不变系统：
x(k+1)=Ax(k)+Bu(k)，y(k)=Cx(k)+Du(k)。

可观测矩阵：
O=[C;CA;…;CA^(n−1)]。

当O满列秩n时，系统状态完全可观测。该判据描述给定模型参数下内部状态的重构，不自动回答未知模型参数是否唯一可估。

参数可辨识性关注未知参数向量能否由指定输入、构型与输出数据唯一/稳定地区分。工程审查应检查残差Jacobian的列秩、奇异值谱、条件数、参数尺度、相关性和数据激励；数值求解器成功退出不等于模型参数已可辨识。

### 2.2 Calibration Configuration

对参数θ和测量构型集Q，构造J(Q,θ)=∂r(Q,θ)/∂θ。检查Jacobian列秩、最小奇异值、条件数与参数相关性。参数单位不一致时应按物理尺度规范化。加权信息矩阵可写为F=JᵀWJ；D-optimal/A-optimal是可选设计准则，必须注明噪声/权重/参数尺度假设，还要满足机器人关节限位、碰撞、可达性、测量视线与安全约束。

### 2.3 Calibration Residual

位置残差约定：
r_p=p_meas−p_pred。

旋转残差采用相对旋转的局部对数映射：
r_R=Log(R_predᵀR_meas)^vee。

必须明示平移/旋转分量、单位、坐标系和残差块。不同项目可采用相反残差符号，但不得混用。不要不加说明地把Euler角或旋转矩阵元素直接作普通欧氏相减。

### 2.4 Weighted Least Squares

若残差协方差为Σ_r：
min_θ 1/2 r(θ)ᵀΣ_r⁻¹r(θ)。

若Σ_r=LLᵀ，白化残差为L⁻¹r。独立标量观测的统计权重是1/σ²；必须区分方差倒数和标准差倒数。相关测量应保留完整协方差或采用等价的白化处理。

### 2.5 Robust Loss

Huber、soft-L1、Cauchy和arctan等损失有不同的影响函数与数值行为。必须记录loss类型、尺度阈值f_scale、残差分组以及异常值处理理由。鲁棒损失不是错误模型、坐标错配或系统性测量偏差的修复方法。

### 2.6 Parameter Covariance

在局部线性化、残差噪声模型正确、适当白化且Jacobian满列秩等条件下，常见近似：
Cov(θ_hat)≈(JᵀΣ_r⁻¹J)⁻¹。

秩亏时伪逆仅提供可估计子空间中的广义解，不能证明不可辨识方向已有有限不确定度。鲁棒损失、强非线性和边界约束需要匹配统计方法；参数协方差不是全部测量不确定度预算。

### 2.7 TCP / Base Frame / Hand-Eye

- TCP：法兰F到工具TCP固定变换，常见记号为^F T_TCP。
- Base frame：运动学基座B到World/工作单元W的注册，常见记号为^W T_B。
- Hand-eye：按eye-in-hand或eye-to-hand布局估计传感器/相机与末端/基座之间固定外参。

运动学基座不必等于机械结构的安装/几何基准。必须说明坐标变换方向，不能仅因齐次矩阵形式相似而合并三类标定。

### 2.8 Calibration Dataset 与 Independent Validation Set

原始数据需保留观测、时间戳、构型、坐标系、仪器及校准状态、不确定度、环境、样本剔除、处理脚本和哈希。验证数据在估计、预处理统计、loss/权重及模型选择之前隔离。对连续轨迹按轨迹/构型组/工作空间区域或工况分组，防止相邻样本导致数据泄漏。验证集用于调参后不再独立。

## 3. 来源角色

- SRC-01-0991：Borm & Meng 1991；机器人标定测量构型的误差参数观测性（出版方摘要）。
- SRC-01-0992：SciPy 1.18；残差/Jacobian、WLS构造、鲁棒loss和f_scale。
- SRC-01-0993：Ceres；Jacobian秩、局部协方差、伪逆与SVD边界。
- SRC-01-0994：UW ME547；LTI状态可观测矩阵秩判据。
- SRC-01-0995：NIST/Franaszek & Marvel 2022；完整位姿测量、TCP与Base-to-World注册。
- SRC-01-0996：scikit-learn；数据泄漏和验证数据隔离通用原则。
- SRC-01-0997：IEEE 2017；kinematic base frame与机械基座差异、3D手眼注册。
- 复用SRC-01-0123、0124、0519、0521、0522、0523，不重复登记。

## 4. 静态数据核验结果

- 全局术语CSV：1,407条记录、14列；term_id唯一且从RBS-TERM-0001连续至RBS-TERM-1407。
- 本轮来源引用均可在sources.md解析；related_terms均指向存在的term_id。
- RBS-TERM-1191历史映射唯一指向RBS-TERM-0929；未发现其他术语的related_terms指向1191。
- 本轮后空source_id剩余RBS-TERM-1165和RBS-TERM-1181，均为历史映射记录。没有为消除空字段而添加无关来源。
- 0929、1192及0888定义边界已明确区分。

## 5. 验证限制

本轮为仓库数据、来源与术语关联静态审查。未运行GitHub Actions CI、数值标定程序或实机校准；没有连接机器人、驱动器、激光跟踪仪、相机和其他外部计量设备；未执行HIL、精度/重复性测量或安全验收。论文摘要、理论讲义和软件API文档只在各自声明的适用范围内作为依据。
