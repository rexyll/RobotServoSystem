# 电流反馈故障注入与验证参考资料摘要（56.122）

获取日期：2026-12-06。保存可公开的元数据和技术摘要；不复制受版权保护的论文/软件文档全文。

## SRC-01-0707 — Experimental Validation of Current Sensors Fault Detection and Tolerant Control Strategy for Three-Phase PMSM Drives
- 期刊：Machines 2023, 11(9), 873
- DOI：https://doi.org/10.3390/machines11090873
- 开放页面：https://www.mdpi.com/2075-1702/11/9/873
- 摘要：论文在7.2 kW PMSM、dSPACE 1104平台上验证电流传感器故障检测与容错控制，涉及单/多传感器故障、增益、偏置、完全失效和观察器重构。
- 工程启示：文中实验功率等级和硬件平台是论文特定条件，不能据此推定其他驱动器的故障覆盖、稳定性或安全能力。

## SRC-01-0708 — A Comprehensive Diagnosis and Fault-Tolerant Control Method for Multiple Current Sensor Faults in Multiphase PMSM Drives
- IEEE Sensors Journal, Vol.26, Issue 17, 2026-09-01, pp.26401–26412
- DOI：https://doi.org/10.1109/JSEN.2026.3715173
- IEEE：https://ieeexplore.ieee.org/abstract/document/11626007
- 摘要：多相PMSM中研究增益、零偏、卡死和断线故障；以q轴电流交流/直流分量、相电流幅值、归一化均值和自适应阈值构成诊断变量，并报告9kW九相PMSM实验验证。
- 工程启示：多相冗余与九相结构相关，不能直接移植到三相单逆变器。故障类型可用于测试集设计，性能结论需按原论文条件解读。

## SRC-01-0709 — MathWorks, “Write and Run Tests That Inject Faults by Using the Simulink Test Manager”
- https://www.mathworks.com/help/fault-analyzer/ug/run-fault-tests.html
- 文档版本：R2026b；示例说明自R2024a起的功能。
- 摘要：使用Fault Sets为测试用例配置故障，支持多个测试迭代、按模型元素激活故障、运行仿真并通过Temporal Assessments检查故障触发后的时序行为；可编程创建/管理故障集。
- 工程启示：这是工具工作流示例，不是伺服电流反馈诊断算法或安全认证依据；需要相应MathWorks产品许可。

## SRC-01-0710 — MathWorks, “Fault Injection with Simulink Fault Analyzer”
- https://www.mathworks.com/help/fault-analyzer/gs/fault-injection-fault-analyzer.html
- 文档版本：R2026b。
- 摘要：故障行为与触发条件可独立配置，支持仿真、记录故障激活状态和自动化故障仿真。
- 工程启示：适用于模型级故障注入设计参考；目标系统仍需独立验证接口、时间戳、采样同步和真实电气响应。

## SRC-01-0711 — Zhu et al., “A Fault-Tolerant Control Strategy for PMSM Drives With Current Sensor Fault”
- IEEE Transactions on Industry Applications, Early Access
- DOI：https://doi.org/10.1109/TIA.2026.3683652
- 公开发表日期：2026-04-13
- 摘要：结合坐标变换残差、电流差分算子和异常持续时间降低误诊断，并在故障定位期间动态修正反馈量以抑制电流冲击。
- 工程启示：支持“持续时间+差分”作为诊断基线，但阈值和控制补偿需按目标电机参数及运行域重新验证。

## 证据等级说明
- E1：开放期刊论文全文/出版商元数据或原厂/工具厂商官方文档。
- 论文实验结果只证明论文所述平台、工况和配置；不得视作本知识库目标产品的测试结果。
- MathWorks工具文档仅证明该工具的故障注入和测试能力，不证明特定诊断算法的准确率。
