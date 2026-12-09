# 机器人标定参数估计、观测构型与独立验证来源摘要（56.186）

- 整理日期：2026-12-09
- 新增来源：SRC-01-0991～0997
- 复用来源：SRC-01-0123/0124、0519、0521～0523
- 适用范围：机器人关节零位、运动学参数、TCP/基座坐标注册、外部计量、最小二乘和标定结果的独立验证。

## SRC-01-0991 — Borm & Meng (1991), optimal robot calibration measurement configurations

出版方摘要：https://journals.sagepub.com/doi/10.1177/027836499101000106  
DOI：https://doi.org/10.1177/027836499101000106  
首次发表：1991-02；访问：2026-12-09。

用于说明机器人标定测量构型的选择，应提升误差参数的观测性，降低测量与建模噪声对参数估计的影响。当前核对出版方摘要和元数据；不从摘要外推全文中未核对的算法细节或性能结论。

## SRC-01-0992 — SciPy 1.18 least_squares

官方文档：https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html  
教程：https://docs.scipy.org/doc/scipy/tutorial/optimize.html  
访问：2026-12-09。

用于非线性最小二乘残差向量与Jacobian定义、带权残差构造，以及linear、soft_l1、Huber、Cauchy、arctan等loss和f_scale尺度参数。对于机器人位姿标定，平移/旋转残差、坐标系、单位和残差块仍须由应用模型定义。API文档不是机器人标定标准。

## SRC-01-0993 — Ceres Solver covariance estimation

官方文档：https://ceres-solver.readthedocs.io/latest/nnls_covariance.html  
访问：2026-12-09。

用于局部参数协方差估计、Jacobian满列秩前提、秩亏时伪逆及SVD/近奇异矩阵处理。在残差协方差已白化为单位阵的前提下，常见近似为(JᵀJ)⁻¹；有一般残差协方差时，应使用协方差加权的信息矩阵。该公式不是完整测量不确定度预算。

## SRC-01-0994 — UW ME547 Linear Systems lecture notes

讲义：https://faculty.washington.edu/chx/teaching/me547/UW_ME547_reader_notes_Chen2025-dark.pdf  
访问：2026-12-09。

用于线性时不变状态空间模型的可观测矩阵秩判据：O=[C;CA;…;CA^(n−1)]满列秩n时系统完全状态可观测。该理论对象是内部状态重构，不是未知模型参数估计；非线性机器人模型需另外分析。

## SRC-01-0995 — NIST / Franaszek & Marvel (2022), full-pose robot calibration

NIST出版记录：https://www.nist.gov/publications/using-full-pose-measurement-serial-robot-calibration  
开放论文：https://www.mdpi.com/2076-3417/12/7/3680  
DOI：https://doi.org/10.3390/app12073680  
发布日期：2022-04-06；访问：2026-12-09。

用于说明串联机器人运动学参数、法兰到TCP变换、Base-to-World注册，以及3D位置与完整6D位姿观测的语义。论文中的结果受其机器人模型、测量噪声、数据和实验条件约束，不能泛化为所有机器人/传感器都必须采用完整6D测量。

## SRC-01-0996 — scikit-learn data leakage

官方文档：https://scikit-learn.org/stable/common_pitfalls.html#data-leakage  
文档版本：1.9.1；访问：2026-12-09。

用于测试/验证数据不得参与预处理拟合、模型选择和参数调优的通用数据隔离原则。映射到机器人标定时，应按整组构型、完整轨迹、工作空间区域或任务工况分组隔离，避免同一轨迹相邻样本造成相关性泄漏。该文档不是机器人性能验收标准。

## SRC-01-0997 — Kinematic base frame via hand-eye calibration (2017)

IEEE Xplore：https://ieeexplore.ieee.org/document/7387789/  
DOI：https://doi.org/10.1109/TASE.2016.2517674  
期刊：IEEE Transactions on Automation Science and Engineering, 14(1), 314–324；访问：2026-12-09。

出版方摘要用于说明机器人控制器使用的kinematic base frame可能不同于按机械结构特征定义的基座，并研究通过hand-eye calibration和3D位置数据估计kinematic base与World之间变换的方法。当前只核对出版方摘要与元数据，不把单篇论文方法或精度结果推广至所有机器人。

## 来源角色与适用边界

| 议题 | 来源 | 可支持的范围 | 不支持的推断 |
|---|---|---|---|
| 参数可辨识性/构型设计 | 0991、0993 | 误差参数观测性、Jacobian秩与估计条件 | 求解器收敛即证明参数唯一 |
| 状态可观测性 | 0994 | LTI状态空间秩判据 | 所有非线性模型可直接套用 |
| 残差/WLS/鲁棒loss | 0992、0993 | 残差、Jacobian、加权与loss实现 | 任意权重/loss保证无偏 |
| 参数协方差 | 0993、0124 | 局部近似、测量不确定度语境 | 协方差等于全部系统误差预算 |
| TCP/Base/Hand-Eye | 0519、0995、0997 | 外部测量及坐标注册 | 某一方法通用于所有机器人 |
| 独立验证 | 0519、0995、0996 | 留出数据与防止数据泄漏 | 同一轨迹随机拆分便自动独立 |

复用来源说明：
- SRC-01-0123：本知识库受控工程定义；定义边界参考，不升级为规范标准。
- SRC-01-0124：JCGM VIM 2.26测量不确定度定义。
- SRC-01-0519：NIST机器人原位精度与laser tracker参考测量。
- SRC-01-0521：ROS-Industrial industrial_calibration。
- SRC-01-0522：ISO 9283机器人性能测试方法范围。
- SRC-01-0523：ISO/TR 13309机器人性能评价测试设备与计量方法背景。

注意：ISO 9283和ISO/TR 13309不是参数估计算法规范；ISO/TR 13309也不是VIM测量不确定度定义。受版权保护的标准/论文全文不复制到仓库，仅登记官方URL、出版信息、访问日期和适用边界。
