# 伺服电机热设计、损耗与保护：公开资料摘要

> 整理日期：2026-12-06；对应研究游标：56.116。  
> 本文为官方目录、制造商资料和开放学术论文摘要，不替代标准全文、型号手册或试验数据。

## 1. IEC标准目录

### IEC 60034-1:2026 — Rating and performance
https://webstore.iec.ch/en/publication/89961  
第15版，发布日期2026-03-13，取代2022版。用于旋转电机额定与性能一般要求。集成PDS中的变流器供电电机按对象边界理解；不能把PDS整体要求等同于电机单体。

### IEC 60034-2-1:2024 — Standard methods for determining losses and efficiency from tests
https://webstore.iec.ch/en/publication/67756  
第3版，2024-03-12发布。用于通过试验确定旋转电机损耗和效率。具体机型、额定和试验供电条件需逐项确认，不能未经适配用作所有PWM伺服工况的完整损耗地图。

### IEC 60034-11:2020 — Thermal protection
https://webstore.iec.ch/en/publication/64293  
第3版，2020-10-05发布。公开适用范围主要是单速三相50/60Hz笼型感应电机、最高1000V、直接或星—三角起动条件下的绕组热保护器/热敏电阻。不得泛化为PMSM伺服或机器人关节通用规范。

### IEC 60751:2022 — Industrial platinum resistance thermometers and platinum temperature sensors
https://webstore.iec.ch/en/publication/63753  
第3版，2022-01-27发布。用于工业铂电阻温度计/传感器要求和电阻—温度关系。探头标准不自动规定驱动器输入接线、采样和安全响应。

### IEC 60034-6:1991 — Methods of cooling (IC Code)
https://webstore.iec.ch/en/publication/143  
用于电机冷却安排与冷却介质运动方式的IC代码分类；不直接承诺机器人安装工况下的热阻或连续转矩。

## 2. 制造商资料

### maxon Product Range 2026/27
https://online.flippingbook.com/view/1042987/128/  
第128页列出部分集成驱动电机不同环境温度下的连续力矩/电流、短时峰值、绕组传感器及部件温度限制。数值仅限对应产品系列、安装、环境和冷却条件。

### Kollmorgen — Managing PM AC Servo Motor Overloads: Thermal Time Constant
官方页面：https://www.kollmorgen.com/en-us/service-and-support/knowledge-center/white-papers/managing-servo-motor-overloads  
官方PDF：https://www.kollmorgen.com/sites/default/files/Kollmorgen%20Managing%20Servo%20Motor%20Overloads%20WhitePaper.pdf  
页面日期：2025-06-18。解释线圈与整机热响应时间，以及短时过载热估算；算式基于给定热时间常数、初始条件和损耗假设，不能跨型号直接套用。PDF正文部分可读取，但本轮截图工具无法访问原PDF，未复制图表。

### Kollmorgen Technical Data Terminology
https://webhelp.kollmorgen.com/essentials/English.Build_665/Content/Resources/_MOTORS-Common/EN-English/MOTORS-Technical-Data-Terminology.htm  
说明电机热阻、热时间常数及安装/环境条件边界，具体数值须读取对应型号数据。

### Kollmorgen Thermal Protective Device
https://webhelp.kollmorgen.com/essentials/english/Content/Resources/_MOTORS-Common/EN-English/MOTORS-Standard-Features/MOTORS-Thermal-Protective-Device.htm  
说明部分电机提供隔离PTC、传感器需由驱动器输入支持，并提示绕组传感器不能覆盖所有短时重过载。

### Harmonic Drive SE — IHD Servo Actuators Engineering Data, 1049299, 05/2021
https://harmonicdrive.de/fileadmin/user_upload/ED_IHD_E_1049299_05_2021_V00.pdf  
相关章节含温度传感器和过载保护说明。特定IHD系列提及集成Pt1000，且零速高负载时需结合过载持续时间限制/I²t监测；不代表所有伺服都有相同配置。PDF截图工具无法访问，摘要基于可读正文。

### maxon — DC/EC Motor Key Information, Nov 2014
https://www.maxongroup.com/medias/sys_master/root/8815460712478/DC-EC-Key-Information-14-EN-42-50.pdf?attachment=true  
说明铜绕组电阻温度关系、绕组/定子/壳体热路径、安装散热座影响和不同节点热时间常数。铜系数与散热座数值仅作该手册示例。

### Arnold Magnetic Technologies — Temperature Effects on Magnetic Output, TN 0303 rev2015a
https://www.arnoldmagnetics.com/wp-content/uploads/2017/10/TN_0303_rev_150715.pdf  
说明磁体剩磁、内禀矫顽力及退磁曲线的温度依赖，并区分可逆磁性能变化与不可逆退磁；须按具体牌号和工作点使用，不能给未知磁钢设通用温度上限。本轮成功查看PDF图像页。

## 3. 学术综述

### LPTN applied to radial PMSM
Fernández-de-Palencia-Navarro et al., “Literature Review on LPTN Applied to Radial PMSM: Formulation and Approaches”, Energies 2026, 19(15), 3585.  
DOI：https://doi.org/10.3390/en19153585  
全文：https://www.mdpi.com/1996-1073/19/15/3585  
发布日期：2026-07-30。综述PMSM LPTN节点划分、热阻/热容、换热关系和试验验证；模型参数必须针对具体结构、安装和冷却条件校验。

### PMSM magnet loss review
Sirimanna et al., “A Review on Magnet Loss Analysis, Validation, Design Considerations, and Reduction Strategies in PMSMs”, Energies 2022, 15(17), 6116.  
DOI：https://doi.org/10.3390/en15176116  
全文：https://www.mdpi.com/1996-1073/15/17/6116  
发布日期：2022-08-23。综述永磁体涡流损耗机理、谐波来源、分析与验证。槽效应、绕组空间谐波和逆变器开关谐波可贡献磁体损耗，需根据具体转子结构判断。

## 4. 综合边界

- 温度传感器类型、曲线、位置和驱动输入必须逐型号核对。
- 不能用机壳温度替代绕组热点或永磁体温度。
- 不可将IEC 60034-11:2020的感应电机范围泛化到PMSM伺服。
- 不可将单一线圈热时间常数或峰值持续时间外推到其他型号。
- 不可用RMS力矩一项代替完整速度/电流/损耗/热任务剖面。
- 磁钢不可逆退磁温度必须绑定牌号、磁路工作点和反向电流。
- 公开研究和模型模板不构成目标机器人热验证；需要真实BOM、安装、工况和温升测量。
