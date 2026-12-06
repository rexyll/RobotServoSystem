# 机器人伺服电气设计、供电保护和再生能量资料摘要（56.113）

访问日期：2026-12-06。以下为标准目录、官方厂商手册和公开技术资料摘要；正式设计使用适用标准全文、设备型号手册和当地法规。

## SRC-01-0627 — IEC 60204-1:2016+AMD1:2021 CSV, Electrical equipment of machines
https://webstore.iec.ch/en/publication/71256

适用于非手持工作机器的电气、电子和可编程电子设备/系统，也包括协同工作机器组；适用边界从机器电气设备供电连接点开始。修订涉及PDS应用、EMC、过流保护、短路电流额定能力、保护联结、STO/急停/控制回路保护及技术文件。

## SRC-01-0628 — IEC 61800-5-1:2022, Safety requirements — Electrical, thermal and energy
https://webstore.iec.ch/en/publication/62103
更正2： https://webstore.iec.ch/en/publication/110707

用于可调速电力驱动系统（PDS）及其电气、热、火灾、机械、能量等相关危险。覆盖含功率变换、BDM/CDM控制和电机的PDS；不覆盖被驱动设备本身的完整安全要求（接口要求除外）。记录2022版和截至本次访问的2025-12更正。

## SRC-01-0629 — IEC 61439-1:2020 and IEC 61439-2:2020, Low-voltage switchgear and controlgear assemblies
- Part 1: https://webstore.iec.ch/en/publication/67026
- Part 2: https://webstore.iec.ch/en/publication/30043

Part 1规定低压开关柜组件通用定义、服务条件、结构、技术特性和验证要求；Part 2适用于电力开关柜组件（PSC-assembly）。组件符合性应按系列适用部分及设计验证/例行验证要求执行，不能仅凭器件单独有证书推导整柜符合性。

## SRC-01-0630 — IEC 60947-2:2024, Circuit-breakers
https://webstore.iec.ch/en/publication/66277

第六版适用于额定电压不超过1000 V AC或1500 V DC等范围的断路器，2024-09发布，替代2016+A1:2019旧版。用于断路器产品要求和分断能力/性能核查，不代替整机短路保护协调计算。

## SRC-01-0631 — IEC 60947-3:2020+AMD1:2025, Switches/disconnectors/fuse-combination units
https://webstore.iec.ch/en/publication/107159

涵盖配电和电机电路用开关、隔离开关、负荷隔离开关和熔断器组合单元，额定电压范围包括最高1000 V AC/1500 V DC。2025修订增加DC开关关键负载电流试验和其他内容。应根据实际交流/直流电路、负载类别和隔离用途选型。

## SRC-01-0632 — IEC 60947-4-1:2023, Electromechanical contactors and motor-starters
https://webstore.iec.ch/en/publication/74487

覆盖机电接触器和电动机起动器及其附件，适用于相应配电/电机电路额定电压范围；IEC官方提供2026-03更正版。用于接触器/起动器产品类别和使用条件核查，接触器应用仍需按驱动器厂商规定的负载类别和开断时序设计。

## SRC-01-0633 — IEC 60364 installation protection and wiring
- IEC 60364-4-41:2005+AMD1:2017, protection against electric shock: https://webstore.iec.ch/en/publication/60169
- IEC 60364-4-43:2023, protection against overcurrent: https://webstore.iec.ch/en/publication/28432
- IEC 60364-5-52:2009+AMD1:2024, wiring systems: https://webstore.iec.ch/en/publication/103734
- IEC 60364-5-54:2011+AMD1:2021, earthing/protective conductors: https://webstore.iec.ch/en/publication/68865

分别覆盖电击防护、过流保护协调、布线系统/导线选型与安装、接地安排/保护导体。具体安装应核对当地采用标准、接地型式、线路敷设和保护装置配合。

## SRC-01-0634 — IEC 61000-3-2:2018+AMD1:2020+AMD2:2024 CSV, Harmonic current emissions ≤16 A/phase
https://webstore.iec.ch/en/publication/28164

适用于计划接入公共低压配电系统、额定输入电流每相不超过16 A的电气/电子设备，规定谐波电流限值。是否适用于具体伺服产品须结合额定输入和供电系统判断。

## SRC-01-0635 — IEC 61000-3-12:2011+AMD1:2021 CSV, Harmonic current emissions >16 A to ≤75 A/phase
https://webstore.iec.ch/en/publication/69084

适用于公共低压交流配电系统中每相额定输入电流超过16 A且不超过75 A的设备；官方范围包括指定单相/三相电压和50/60 Hz系统。更大电流设备、专用工业配电系统和地区性并网要求需另行核对。

## SRC-01-0636 — Delta, ASDA-A3 User Manual (2024-01-24) and regenerative resistor FAQ
手册：https://filecenter.deltaww.com/Products/download/06/060201/Manual/DELTA_IA-ASD_ASDA-A3_UM_EN_20240124.pdf
FAQ：https://www.deltaww.com/en-US/service-support/faq/216
补充A3目录：https://filecenter.deltaww.com/Products/download/06/060201/Catalogue/DELTA_IA-ASDA_ASDA-A3_C_EN_20250224.pdf

A3手册解释减速/垂直轴负载下的再生能量、DC Bus电压升高及内置/外接再生电阻选择，给出特定型号接线/阻值和能量估算示例。FAQ说明阻值/端子连接取决于内置/外接电阻方案。所有数值和P/P3/C/D端子操作仅适用于明确型号及其手册版本，不能跨系列照搬。

## SRC-01-0637 — Siemens SINAMICS S120 Engineering Configuration Manual, 2025-07
https://cache.industry.siemens.com/dl/files/185/83180185/att_1340689/v1/G130_G150_S120_S150_ext_config_man_0725_en-US.pdf

描述特定SINAMICS S120拓扑的DC母线、Motor Module接入、双极隔离、熔断开关、接触器及预充电接触器/电阻。用于说明共享DC母线系统的工程架构与预充电、支路隔离要求；所有模块和端子配置以目标系统工程手册为准。

## 使用边界

- 额定电流、断路器/熔断器、线径、RCD、SPD、变压器和制动电阻必须按具体型号、供电短路能力、布线/环境和当地规范计算。
- 电机额定kW、驱动输出电流或单一PF均不足以独立决定整机供电容量。
- 共用DC母线必须为制造商明确支持的模块组合，不能凭端子名称相似跨型号/品牌并接。
- 维修隔离需切断所有能源、执行规定放电等待并测量验证；STO不等于电气隔离。
- 本轮无目标机器人最终电气设计、保护协调计算、短路电流计算、接地/绝缘测试或实机通电验收结果。
