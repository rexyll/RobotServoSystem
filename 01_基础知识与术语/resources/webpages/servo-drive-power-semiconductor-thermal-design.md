# 伺服驱动器功率半导体损耗、结温与热设计：公开资料摘要

> 整理日期：2026-12-06；研究游标：56.117。  
> 本文为标准目录、制造商应用说明和开放论文摘要，不替代正式标准、目标芯片/模块数据表或实测结果。

## 1. IEC标准范围

### IEC 60747-9:2019 — Discrete devices: IGBTs
https://webstore.iec.ch/en/publication/32214  
第3版，2019-11-13发布。涵盖离散IGBT的术语、符号、基本额定/特性、额定值验证和测量方法。IEC目录显示此版有效，后续修订仍在开发阶段。它不是模块散热器设计或驱动器热安全的替代文件。

### IEC 60747-8:2010+AMD1:2021 CSV — Field-effect transistors
https://webstore.iec.ch/en/publication/3289  
合并版本3.1。覆盖结型场效应管、耗尽型/增强型绝缘栅场效应管。功率MOSFET或SiC MOSFET仍需读取对应厂家器件数据表和测试条件。

### IEC 61800-5-1:2022 — PDS safety: electrical, thermal and energy
https://webstore.iec.ch/en/publication/62103  
含2025-12更正版本。针对可调速PDS及其组成部分的电气、热、火灾、机械、能量等危险；标准对象包含电力变换、BDM/CDM控制及电机，驱动设备本体另有边界。该标准不是半导体损耗或$Z_{th}$测量方法指南。

## 2. Infineon官方资料

### IGBT Power Losses Calculation Using the Data-Sheet Parameters
https://www.infineon.com/assets/row/public/documents/support/igbt-power-losses-calculation-using-the-data-sheet-parameters.pdf  
Application Note V1.1, January 2009。以数据表参数估算IGBT和反并联二极管导通损耗与开关损耗；包含三相AC电机驱动示例。基础公式仍需使用目标产品数据和试验条件重新计算。该说明日期较早，具体器件参数不可复制到新一代模块。

### AN2015-10 — Transient thermal measurements and thermal equivalent circuit models
https://www.infineon.com/dgdl/Infineon-Thermal_equivalent_circuit_models-ApplicationNotes-v01_01-EN.pdf  
Version 1.2, 2020-04-14。说明功率模块热阻/瞬态热阻抗的测量、用正向压降或IGBT饱和压降作为TSEP校准结温、Foster和Cauer热网络、TIM及散热器建模。文件中引用IEC 60747-9第2版是其发布时的引用，不代表当前版次。

### AN2025-10 — Understanding and interpreting the CoolSiC MOSFET 1200 V datasheet
https://www.infineon.com/assets/row/public/documents/24/42/infineon-an2025-10-understanding-and-interpreting-the-coolsic-mosfet-1200v-datasheet-applicationnotes-en.pdf  
V1.2, 2026-10-30。近期SiC MOSFET数据表解读资料，覆盖额定值、$R_{DS(on)}$、输出电容能量、开关参数、瞬态热阻抗、安全工作区及热稳定性。文中电气/热边界和示例仅适用于指定1200V CoolSiC产品族，不可推广为所有SiC MOSFET通用参数。

### AN2018-07 — 34mm and 50mm Solder Bond Modules: Use and Installation Manual
https://www.infineon.com/assets/row/public/documents/24/42/infineon-use-and-installation-manual-34mm-and-50mm-solder-bond-modules-applicationnotes-en.pdf  
Revision 1.3, 2017-10-13。包含该类模块的功率循环寿命曲线、TIM/导热硅脂涂覆、模块安装和散热器紧固说明。手册明确其寿命曲线绑定34/50mm焊接模块及相同IGBT4技术/工艺。其装配扭矩与涂层信息不可复制到其他器件。

### Dynamic thermal behavior of MOSFETs — Simulation and calculation of high power pulses
https://www.infineon.com/assets/row/public/documents/24/42/infineon-application-note-dynamic-thermal-behavior-of-mosfets-an-en.pdf  
AN_201712_PL11_001, V1.0, 2017-12-19。以单次/重复高功率脉冲说明$Z_{thJC}$、$R_{DS(on)}(T_j)$和脉冲间冷却/温度积累。实例仅是特定器件计算演示。

## 3. TI基础资料

### AN-558 Introduction to Power MOSFETs and Their Applications
https://www.ti.com/lit/an/snva008/snva008.pdf  
National Semiconductor, December 1988（现由TI提供）。用MOSFET说明$R_{\theta JC}$、$R_{\theta CS}$、$R_{\theta SA}$串联热路径，以及稳态热阻不能独立预测短脉冲结温、需用瞬态响应和脉冲叠加。内容作为基础模型参考，不用于当前器件额定或具体封装选型。

## 4. Semikron Danfoss官方资源

### Application Manual Power Semiconductors, 3rd revised edition (2025)
https://www.semikron-danfoss.com/service-support/application-support/application-manual  
官方应用手册概览说明内容覆盖硅IGBT、SiC MOSFET、模块封装、可靠性测试、热管理和功率模块应用设计。完整手册受版权保护；此处只登记官方入口与摘要，不复制其全文。

### SK35GD12T4ETE1-M05 product page
https://www.semikron-danfoss.com/products/p/sk35gd12t4ete1-m05-24921450vm05?tab=documents  
该页面列出一种1200V、35A、六单元IGBT模块，产品特征含集成NTC。该HPTP变体页面另说明指定相变/硅基导热膏配置及导热材料特性。它仅是模块集成传感器和TIM产品示例，不可外推为所有IGBT模块结构。

同一制造商产品文档列表还提供：
- Application Note 20-001 Rev-03 — Calculation of Junction Temperatures；
- Application Note 18-001 Rev-01 — Thermal Paste Application；
- Application Note 14-004 Rev-02 — Thermal resistances of IGBT Modules；
- Application Note 14-003 Rev-01 — Determining switching losses of IGBT modules；
- Application Note 15-001 Rev-03 — Estimation of Watercooler Performance；
- Application Note 21-001 Rev-02 — Power Cycle Model for IGBT Product Lines。
具体文档修订和产品适用范围按对应产品文档列表核对。

## 5. 功率模块寿命与估算实例

### Infineon IPOSIM lifetime calculation report example
https://www.infineon.com/assets/row/public/documents/24/57/infineon-lte-report-example-additionaltechnicalinformation-en.pdf  
2021-11-19生成的示例报告，展示用户定义负载周期、器件损耗、散热器模型、结温波形和功率循环寿命估算的工作流程。报告中的模块、损耗、冷却和循环估算数字仅是该示例输入下的结果，不是行业通用寿命。

### A Review on IGBT Module Failure Modes and Lifetime Testing
https://doi.org/10.1109/ACCESS.2021.3049738  
IEEE Access 2021。综述功率循环、热应力、键合线抬起/裂纹、焊层疲劳等模块失效与寿命测试方法。作为机制综述，不替代具体产品寿命模型。

## 6. 关键资料边界

- $T_j$、$T_c$、$T_s$、$T_{coolant}$和$T_a$必须按具体数据表定义，不可混称“模块温度”。
- $Z_{thJC}$的边界通常以壳温受控为前提；不等于完整结到环境热阻。
- Foster内部节点是拟合节点，不可直接当作芯片/焊层/基板真实界面；Cauer网络更易映射物理层。
- NTC读数不是芯片结温，需经热网络映射或TSEP测量校准。
- 模块TIM、扭矩、散热器和寿命曲线只适用于指定封装/安装程序。
- 热模型和公开资料不证明目标驱动器的实际结温/寿命；必须有目标器件数据、任务剖面、散热装配和台架校验。
