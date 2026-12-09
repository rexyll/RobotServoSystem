# 伺服驱动器电流反馈链故障诊断资料摘要（56.121）

获取日期：2026-12-06。仅保存允许的技术摘要与出版商/厂商链接，不复制受版权保护全文。

## SRC-01-0701 — Energies 2025：Current Sensor Fault Diagnosis in PMSM Drives Without Additional Hardware
- DOI：https://doi.org/10.3390/en18236298
- 研究相电流测量通道故障对PMSM转矩影响，提出利用q轴电流控制器输出及其与电角度/机械角度关系辅助诊断。
- 零偏与增益错误对转矩的影响不同；方法依赖电机、控制器、速度和负载，不能照搬论文阈值。

## SRC-01-0702 — IEEE TIA 2026：A Fault-Tolerant Control Strategy for PMSM Drives With Current Sensor Fault
- DOI：https://doi.org/10.1109/TIA.2026.3683652
- 摘要描述坐标变换残差、差分算子、异常持续时间和故障定位期间动态修正反馈/参考。
- 应获取全文核对传感器配置、模型假设、稳定性条件和故障工况。

## SRC-01-0703 — IEEE TIM 2024：Current Sensor Incipient Fault Diagnosis in PMSM Drive Systems Using Novel Interval Sliding Mode Observer
- DOI：https://doi.org/10.1109/TIM.2024.3351232
- 摘要描述区间滑模观察器、自适应上下阈值和观察残差用于渐进性及显著故障诊断。
- 模型不确定性和工况扰动必须纳入阈值设计。

## SRC-01-0704 — TI SBOA162D：Measuring Current To Detect Out-of-Range Conditions
- PDF：https://www.ti.com/lit/ab/sboa162d/sboa162d.pdf
- 介绍电流检测放大器输出越界检测和比较器/告警路径；具体门限、延迟和保护独立性须按器件数据表核验。

## SRC-01-0705 — TI SSZTDF0：Understanding the Open-Load Diagnostic in Automotive Motor Drivers
- https://www.ti.com/document-viewer/lit/html/SSZTDF0
- 电机/线圈开路诊断受续流路径、残余电流、输出节点瞬态和诊断时序影响；故障锁存清除不等于外部条件恢复。
- 汽车集成驱动示例不能直接等同于伺服逆变器相电流传感器诊断。

## SRC-01-0706 — IEEE TCAS-II 2026：Current-Sensor Fault-Tolerant Control for PMSM Drives via Offset-Free Phase Extended Generalized Integrator
- DOI：https://doi.org/10.1109/TCSII.2026.3697500
- 摘要描述单相测量信号丢失时重构三相电流并抑制零偏，报告实验平台为4kW PMSM。
- 必须核对全文的拓扑、频率范围、稳定性和重构误差。

## 工程提炼
- 先检查原始码/接口状态/数据新鲜度，再使用三相电流和、dq控制器输出和观察器残差。
- FDI与FTC分开评估；降级控制须有稳定性、误差和转矩/速度降额边界。
- 快速OCP必须验证物理电流越限至门极关闭的完整路径，不能用CPU中断时间替代。

## 56.192 官方出版记录交叉复核（2026-12-09）
- ISO 13379-1:2025 官方目录确认 Edition 2、2025-10 发布；范围为机器系统状态监测与诊断共同概念、技术特征、系统开发及诊断方法选择。仅作为通用框架，不将其扩写成残差公式或阈值规范。
- SRC-01-0702 的 IEEE Xplore 公开记录确认 2026-04-13 Early Access；摘要说明PMSM电流传感器故障诊断采用坐标变换残差，并结合电流差分算子和异常持续时间；故障定位中将测量值与预测值组合修正反馈。
- SRC-01-0703 的 IEEE 公开记录确认 2024-01-09；摘要明确以实际值与观察器重构值的残差作为检测变量，并采用自适应上下阈值。
- 本轮复核支持故障残差应用范围及来源角色，不把具体PMSM论文的观察器、残差阈值或实验条件推广成通用伺服产品设计值。
- 公开核对入口：ISO https://www.iso.org/standard/88027.html；IEEE TIA https://doi.org/10.1109/TIA.2026.3683652；IEEE TIM https://doi.org/10.1109/TIM.2024.3351232。
