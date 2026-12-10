# 伺服电机热试验与测量不确定度资料摘要（56.212）

获取日期：2026-12-10。标准全文不复制；只登记官方目录/元数据和技术范围摘要。仪器厂商应用说明只用于测量架构方法参考，不代表对特定设备的认证。

## 旋转电机温升与损耗试验标准

- IEC 60034-1:2026, Rotating electrical machines — Part 1: Rating and performance.
  官方目录：https://webstore.iec.ch/en/publication/89961
  Edition 15.0，发布日期2026-03-13，访问日期2026-12-10，官方目录列为Valid。适用于一般旋转电机；集成EMC-active组件（例如变频器）的机器作为PDS考虑，IEC 60034-1适用于PDS中的电机部件。用作额定、性能、工作制和热试验的标准基线；具体测温方法、热稳态与温度限值必须核对完整标准和产品适用条件。SRC-01-1038，核验等级E1。
- IEC 60034-2-3:2024, Rotating electrical machines — Part 2-3: Specific test methods for determining losses and efficiency of converter-fed AC motors.
  官方目录：https://webstore.iec.ch/en/publication/67758
  Edition 2.0，发布日期2024-03-12。规定变频供电交流电机损耗/效率测试及插值程序，包含恒磁通、弱磁、过载负载区域和七个标准负载点。其测试适用性仍需核对电机额定和变频供电条件，不直接等价于机器人完整周期任务热认证。SRC-01-1034已在56.211登记，本轮复用。
- IEC 60034-2-1:2024, Rotating electrical machines — Part 2-1: Standard methods for determining losses and efficiency from tests.
  官方目录：https://webstore.iec.ch/en/publication/67756
  Edition 3.0，发布日期2024-03-12；主要针对按工频供电额定的电机效率/损耗试验。SRC-01-1033已在56.211登记，本轮复用。

## 温度传感器校准与测量不确定度

- NIST, Industrial Thermometer Calibrations.
  https://www.nist.gov/pml/sensor-science/thermodynamic-metrology/industrial-thermometer-calibrations
  页面创建2009-04-29，更新2025-12-22；访问日期2026-12-10。公开IPRT、热敏电阻和热电偶校准不确定度数据，并注明某些数字读出仪表校准数据不包括读出装置不确定度。用于说明校准证书与完整现场测量链不确定度的区别，不把NIST实验室不确定度移植为项目传感器精度。SRC-01-1039，核验等级E1。
- NIST, Thermocouples Calibrations Services.
  https://www.nist.gov/pml/sensor-science/temperature-humidity/thermocouples-calibrations-services
  访问日期2026-12-10。页面提供S/R/B型热电偶固定点和比较校准不确定度示例；仅说明校准服务和不确定度报告方法，不能作为现场安装后的总测温误差。SRC-01-1040，核验等级E1。
- NIST Technical Note 1297, 5. Combined Standard Uncertainty.
  https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-5-combined-standard-uncertainty
  说明Type A/Type B标准不确定度通过不确定度传播定律结合，并在适用时考虑协方差；显著系统效应需应用修正并给出修正的不确定度。SRC-01-1041，核验等级E1。
- NIST Technical Note 1297, 6. Expanded Uncertainty.
  https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-6-expanded-uncertainty
  定义U=k·uc；k的选择取决于期望覆盖水平，约95%解释需正态分布适用且uc估计具有足够可靠性等假设。不能机械把所有k=2称为95%置信区间。SRC-01-1042，核验等级E1。
- NIST Technical Note 1297, Appendix D1. Terminology.
  https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-appendix-d1-terminology
  明确Type A和Type B描述不确定度分量的评定方法，与随机/系统不确定度或“Type A/B error”不等同。SRC-01-1043，核验等级E1。
- ISO/IEC Guide 98-1:2024, Guide to the expression of uncertainty in measurement — Part 1: Introduction.
  https://www.iso.org/standard/82708.html
  Edition 2，2024-02。官方摘要说明其提供从车间到基础研究的测量不确定度评定/表达通则。SRC-01-1044，核验等级E1（ISO官方目录）。

## 电机与驱动系统同步功率测量

- Yokogawa Test & Measurement, Power and Efficiency Measurement of Motors and Inverters.
  https://tmi.yokogawa.com/library/resources/application-notes/power-and-efficiency-measurement-of-motors-and-inverters/
  访问日期2026-12-10。厂商应用说明指出，电机/逆变器评价需要观察加减速和稳态的瞬态电压/电流波形，并同步测量电机转矩、转速、其他传感器及控制数据；同时说明不同仪器之间同步采集的能力。用于确定采集架构和时间对齐关注点，不是指定仪器采购要求。SRC-01-1045，核验等级E1（测量仪器厂商公开应用说明）。
- Yokogawa Test & Measurement, Electric Motor & VSD Testing.
  https://tmi.yokogawa.com/us/library/resources/white-papers/electrical-motor-and-variable-speed-drive-testing/
  访问日期2026-12-10。应用说明将VFD系统测试分为驱动器三相输入、DC bus、电机端/逆变器输出和电机机械功率等测量边界，用于提醒驱动器损耗与电机损耗边界必须分开。SRC-01-1046，核验等级E1（仪器厂商公开白皮书页面）。

## 资料使用限制

- 以上标准和厂商页面用于方法范围核查；执行正式符合性或型式试验需采用完整标准、规定版本、测量程序和认可设施。
- NIST校准数据不是本项目某个传感器、延长线、DAQ、安装接触和热梯度构成的总不确定度。
- 应使用实际仪器的校准证书、规格书、测量范围和频率响应，不能复制仪器网页上的最高精度值作为全工况不确定度。
