# 伺服电机周期负载热模型资料摘要（56.210）

获取日期：2026-12-10。以下只记录公开页面元数据和技术摘要，不复制付费标准或受版权保护全文。

## IEC 旋转电机额定与温升试验

- IEC 60034-1:2026 — Rotating electrical machines — Part 1: Rating and performance.
  官方页面：https://webstore.iec.ch/en/publication/89961
  Edition 15.0，发布日期2026-03-13，访问时状态Valid。适用于一般旋转电机；对集成变频器的机器，标准适用于电机部件，驱动系统还需结合IEC 61800系列。用于确认额定/工作制/热评价应以现行标准和制造商声明为准；本项目简化程序不替代标准规定的试验与温度限值。
- IEC 60034-1:2022 官方历史版本：https://webstore.iec.ch/en/publication/65446
  该版已于2026-03-13被2026版替代，仅保留版本沿革，不作为当前版次引用。

## 热网络与伺服电机建模参考

- MathWorks, Motor Thermal Circuit.
  https://www.mathworks.com/help/simscape/ug/motor-thermal-circuit.html
  官方示例将定子铁耗、绕组铜耗和转子损耗作为独立热源，并通过热导、热容和对流路径连接绕组、定子、机壳、转子、端盖、轴承座、安装法兰和环境。该多节点示例说明真实电机热路径通常比单节点复杂；本项目首版计算器有意只实现单节点绕组等效模型。
- Static sensor assisted rotor temperature estimation of permanent magnet machine for the low-speed servo applications.
  IET Electric Power Applications, DOI: https://doi.org/10.1049/elp2.12296
  研究讨论低速伺服PMSM的集中参数热网络、绕组/定子/转子磁体温度估计及实验辨识；文中指出热参数解析估算依赖结构和材料信息，实际参数难以完全准确获得。用于支持热参数需要试验/辨识并验证的方法边界，不移植论文电机参数。
- Hybrid Thermal Modeling With LPTN-Informed Neural Network for Multinode Temperature Estimation in PMSM.
  IEEE Transactions on Power Electronics, 2024, DOI: https://doi.org/10.1109/TPEL.2024.3409388
  公开摘要讨论多节点LPTN参数不确定性、参数辨识与实验温度验证。用于提示多节点参数辨识和模型不确定性，不作为本工具精度证据。

## 建模解释

热网络节点温度满足能量守恒：热容量乘温度变化率等于热源功率减去流出热流。热阻描述节点间/节点到环境的温差与热流关系，热容描述储热能力。电机损耗至少需区分绕组铜耗、定转子铁耗、永磁体涡流损耗、机械损耗；逆变器损耗属于驱动器热边界，不能未经热路径分析全部分配到电机绕组节点。

本轮单节点模型的铜耗输入是参考温度下的等效铜耗功率；other_loss_w是明确指定并分配到同一节点的其他损耗，不代表已完成损耗分离。Rth/Cth必须按具体电机、安装、冷却和工况测量或辨识。模型未使用厂商具体型号参数。
