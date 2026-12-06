# 伺服驱动器门极驱动、死区与短路保护：公开资料核验摘要

> 访问日期：2026-12-06。此文件记录官方网页/公开PDF的元数据、重点和适用范围，不复制标准或受版权保护的手册全文。源编号与全局索引 resources/sources.md 对应。

## 1. Infineon — Gate driver requirements for MOSFETs, IGBTs, SiC

- URL: https://www.infineon.com/product-information/gate-driver-requirements-mosfet-igbt-sic-gan
- 来源ID：SRC-01-0675；证据等级E1（制造商官方技术页面）。
- 页面概述IGBT、Si MOSFET、SiC MOSFET和GaN门极驱动需求，涵盖UVLO、DESAT、受控短路关断、主动Miller钳位、CMTI、偏置负压和驱动源/灌电流。
- 页面提到部分IGBT系列短路耐受典型范围3～10µs，该数值是对特定产品族的概览，不可作为全部IGBT的统一SCWT。对目标器件必须查准确型号的数据表和应用条件。
- 该页面建议结合器件Qg/门极电压、驱动源/灌电流、传播延迟与延迟匹配、CMTI、保护功能和布局选择驱动器；还建议采用DPT和应用测试验证。

## 2. Infineon — Gate driver features explained

- URL: https://www.infineon.com/product-information/gate-driver-features-explained
- 来源ID：SRC-01-0676；证据等级E1（制造商官方技术页面）。
- 汇总UVLO、DESAT、OCP/ITRIP、主动Miller钳位、两级关断、Shoot-through interlock、死区控制、短路钳位和软关断的定义。
- 页面明确：驱动器的Shoot-through interlock阻止高低侧同时激活，但补充而不是替代系统死区设计；软关断速度应在过压尖峰和故障能量之间权衡。
- 这些是功能定义，不构成某一驱动器器件的具体电气参数。

## 3. Texas Instruments — UCC21750 datasheet, Rev. C

- URL: https://www.ti.com/lit/ds/symlink/ucc21750.pdf
- 产品页：https://www.ti.com/product/UCC21750
- 文件编号SLUSD78C；2019-02发布，Rev.C修订日期2023-01；来源ID：SRC-01-0677；证据等级E1（器件数据表）。
- 作为单通道隔离门极驱动器案例，公开参数包括±10A典型峰值输出驱动能力、主动Miller钳位、DESAT、软关断、故障输出和CMTI等。
- 数据表DESAT章节说明检测VDS（SiC MOSFET）或VCE（IGBT），LEB、滤波及传播延迟需要分项考虑。其“200ns response”属于数据表规定测试条件下的内部时间参数，不能直接等价为从短路发生到器件电流完全消失的整机时间。
- 软关断说明明确存在关断过压与短路能量之间的权衡；必须按目标开关、母线和门极回路重新验证。此资料仅作为一个器件功能和数据定义示例，不推荐将UCC21750直接指定为目标产品。

## 4. Texas Instruments — Driving SiC MOSFETs with Non-Isolated Gate Drivers

- URL: https://www.ti.com/lit/an/sluaay0/sluaay0.pdf
- 文件编号SLUAAY0，2025-09；来源ID：SRC-01-0678；证据等级E1（厂商应用说明）。
- 解释非隔离低侧SiC MOSFET驱动方案，讨论UVLO、短路保护、负压偏置、外部门极电阻及门极驱动功耗。
- 其中DESAT说明通过VDS上升检测过流/短路，并给出简化blanking电容计算关系；OCP章节以分流器电压比较为例；soft turn-off说明寄生电感的L·di/dt过压和降低关断di/dt的作用。
- 案例为低侧PFC，不直接等同于高压三相伺服逆变桥，须迁移原理而非移植电路参数。

## 5. Texas Instruments — External Gate Resistor Design Guide for Gate Drivers

- URL: https://www.ti.com/lit/ab/slla385a/slla385a.pdf
- 文件编号SLLA385A，2018-05发布，2020-03修订；来源ID：SRC-01-0679；证据等级E1（厂商TechNotes）。
- 介绍驱动器内部输出电阻、外部门极电阻、器件内部Rg及栅极回路寄生电感/电容；用门极振铃和简化RLC模型指导阻尼设计。
- 说明Rg过小可能产生更强振铃/过冲，Rg过大则延长开关时间；其Q值建议是该文特定振铃分析方法，不是所有SiC/IGBT模块的统一门极电阻设定值。
- 文档特别指出Rg是调节门极波形的重要元件；实际设计仍须以器件门极规格、驱动器峰值能力、开关损耗、dv/dt、EMI和温度共同确定。

## 6. Infineon — Calculate and minimize the dead time for IGBTs

- URL: https://www.infineon.com/dgdl/Infineon-Deadtime_calculation_for_IGBT_modules-ApplicationNotes-v01_00-EN.pdf
- 文件AN2007-04，V1.10，2021-12-10；来源ID：SRC-01-0680；证据等级E1（厂商应用说明）。
- 说明死区时间用于防止桥臂直通，同时应尽可能短以避免逆变器输出失真/二极管续流损耗。
- 计算式将器件最坏关断延迟与最早开通延迟之差、驱动传播延迟不匹配相加，再乘以该文1.2安全系数。系数和测试方案属于该厂商IGBT模块应用说明，需按目标器件和驱动器重新确定。
- 文档强调应测量器件延迟，不能只用数据表典型值乘任意经验系数。

## 7. Toshiba — Smart Gate Driver Coupler Tips for Designing DESAT Detection Circuits

- URL: https://toshiba.semicon-storage.com/info/TLP5222_application_note_en_20220510_AKX00766.pdf
- 文件日期：2022-05-09，Rev.2.0；来源ID：SRC-01-0681；证据等级E1（厂商应用说明）。
- 说明DESAT通过检测IGBT集电极电压异常上升识别过流/短路；给出Cblank、Rdesat和DESAT二极管选择注意点。
- 文档解释消隐时间必须小于器件SCWT，同时指出增大Cblank可抑制高频/尖峰噪声但会延长blanking；邻相切换、电磁感应、导线寄生电容和大电流路径均可能导致误触发。
- 其Cblank、Rdesat示例仅适用于对应TLP系列及示例IGBT，不得直接用于其他器件。

## 8. Renesas — Gate Driver IC for IGBTs and SiC MOSFETs (RAJ2930004AGM)

- URL: https://www.renesas.com/en/document/apn/application-note-raj2930004agm
- 文件编号R33AN0022EJ0100，Rev.1.00，2024-02-26；来源ID：SRC-01-0682；证据等级E1（厂商应用说明）。
- 讨论外部门极电阻、驱动器源/灌峰值电流、门极驱动功耗、DESAT阈值和blanking设计。
- 文档要求DESAT反应时间与软关断时间的总和小于该器件SCWT；示例给出的SiC 3µs、IGBT 6µs仅为对应说明的示例器件条件，不是工艺类别统一规格。
- 明确DESAT检测时间与抗噪声能力存在权衡。

## 9. IEC功能安全和电气安全标准目录

### IEC 61800-5-2:2016+AMD1:2026 CSV

- URL: https://webstore.iec.ch/en/publication/79135
- 来源ID：SRC-01-0683；证据等级E1（IEC官方标准目录）。
- IEC目录记录AMD1:2026发布日期为2026-10-30，合并文本标题为IEC 61800-5-2:2016+AMD1:2026 CSV，版次显示Edition 2.0。
- 基础版范围是可调速电力驱动系统安全要求—功能安全，面向安全相关PDS(SR)的设计、开发、集成和验证。应将其用于安全相关驱动子系统的生命周期和验证框架，不可据此将普通DESAT/OCP信号自动视作安全功能。

### IEC 61800-5-1:2022 corrected version 2025-12

- URL: https://webstore.iec.ch/en/publication/62103
- 来源ID：SRC-01-0684；证据等级E1（IEC官方标准目录）。
- IEC目录显示2022版，合并2023-09和2025-12更正内容；范围涵盖可调速PDS的电气、热、火灾、机械、能量等危险要求。用于驱动器功率级的电气/热/能量安全边界核对。

### IEC 60204-1:2016+AMD1:2021 CSV

- URL: https://webstore.iec.ch/en/publication/26037
- 来源ID：SRC-01-0685；证据等级E1（IEC官方标准目录）。
- 机器电气设备一般要求；适用范围从机器电气设备供电连接点开始，包含PDS相关要求。与IEC 61800-5-1/-5-2分别从机器电气设备和PDS层级相互衔接。

## 10. 应用时不可忽略的边界

1. 驱动器数据表给出的传播延迟、DESAT响应、LEB或软关断电流定义并不等于整机总短路清除时间。
2. SCWT、RBSOA、SCSOA、雪崩能量和常规SOA均是条件化参数，不能互相替代，也不能跨产品线移植。
3. 驱动器内部Shoot-through interlock是额外保护层，不替代控制器/系统级死区。
4. DESAT阈值必须同时考虑正常导通压降、器件温度、二极管压降、阻容公差和噪声；缩短blanking与提高抗扰度存在权衡。
5. 软关断需折中关断过压和短路能量；最合适的关断斜率由器件、母线、寄生电感和保护时间窗共同决定。
6. 普通门极驱动保护与STO/安全相关转矩切断不同；安全功能必须单独论证和验证。
