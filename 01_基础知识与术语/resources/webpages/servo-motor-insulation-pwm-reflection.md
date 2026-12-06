# 伺服电机绝缘系统、PWM 电压反射与电缆长度：公开资料摘要

获取/核对日期：2026-12-06  
关联研究：01.01 / 56.115  
本文件为来源摘要和适用边界，不替代标准全文或产品手册。

## SRC-01-0643 — IEC 60034-18-41:2014+A1:2019 CSV

- 发布者：International Electrotechnical Commission (IEC)
- 标题：Rotating electrical machines — Part 18-41: Partial discharge free electrical insulation systems (Type I) used in rotating electrical machines fed from voltage converters — Qualification and quality control tests
- 已发布合并版本：IEC 60034-18-41:2014+A1:2019 CSV，包含 2020-12-11 corrigendum；IEC 官方目录给出稳定日期 2029。
- 官方链接：https://webstore.iec.ch/en/publication/65356
- 官方基础出版物页：https://webstore.iec.ch/en/publication/118
- 主要内容：评估承受电压源 PWM 驱动的单相/多相 AC 机器绕组绝缘系统；给出资格测试、型式测试和例行质量控制测试的标准框架。
- 版本状态核对：截至 2026-12-06，官方产品信息仍列出 2014+A1:2019 合并版本；第 2 版处于 CCDV 阶段，目录预测发布日期为 2027-01-01。预测日期不是正式发布日期，需后续重新核验。
- 使用边界：标准全文受版权/购买许可约束，本知识库只保留公开目录信息与摘要。不得将某一厂商对 IVIC 的解释或实例当作整个标准所有条款。

## SRC-01-0644 — IEC 60034-18-42:2017+A1:2020 CSV

- 发布者：IEC
- 标题：Rotating electrical machines — Part 18-42: Partial discharge resistant electrical insulation systems (Type II) used in rotating electrical machines fed from voltage converters — Qualification tests
- 已发布合并版本：IEC 60034-18-42:2017+A1:2020 CSV，Edition 1.1，发布日期 2020-08-18；官方目录给出稳定日期 2029。
- 官方链接：https://webstore.iec.ch/en/publication/67486
- 基础出版物页：https://webstore.iec.ch/en/publication/28040
- 主要内容：针对预计在变流器供电期间经历并承受局部放电活动的单相/多相 AC 机器绕组绝缘系统，规定电气资格测试和可靠运行边界分类。
- 使用边界：Type II 的耐 PD 能力仅在声明的电压/脉冲/重复率和资格类别条件内成立；不代表任意电压和放电活动都安全。全文受版权/购买许可约束。

## SRC-01-0645 — Siemens SINAMICS S120 Chassis-2 Configuration Manual

- 发布者：Siemens AG
- 标题：SINAMICS S120 Chassis-2, S120 Cabinet Modules-2 — Configuration Manual
- 版本：Edition 08/2025，文档号 A5E50674935B AB。
- 官方 PDF：https://cache.industry.siemens.com/dl/files/862/109791862/att_1342119/v1/S120_Chassis-2_ext_config_man_0825_en-US.pdf
- 相关章节：§1.9.3（印刷页126起）电机端电压反射；后续章节介绍 IVIC 和电机绝缘选型。
- 主要内容：
  - 该系列 IGBT 边沿上升时间与电缆传播速度示例；
  - 电机端阻抗与电缆特性阻抗不匹配造成反射；
  - 反射峰值可能达到约两倍 DC link 电压；
  - 以 v≈150 m/µs、Tr=0.1 µs 计算示例长度约 7.5 m；
  - 实际产品应用中显著反射常见于约20～25 m及更长电缆；
  - 将电机端峰值、上升时间和反射因素用于对应电机绝缘类别/IVIC选择。
- 使用边界：公式和参数是 SINAMICS 指定产品/电压等级条件的工程说明，不是其他厂商伺服电机的统一阈值。

## SRC-01-0646 — Danfoss iC7-Automation Frequency Converters Design Guide

- 发布者：Danfoss A/S
- 标题：iC7-Automation Frequency Converters Design Guide
- 版本：1.3-1260 A，2023-05，文档号 AJ319739940640en-000301 / 136R0269。
- 官方 PDF：https://assets.danfoss.com/documents/354483/AJ319739940640en-000301.pdf
- 相关章节：§11.4.3 Motor Insulation。
- 主要内容：AC drive 的快速开关与电缆反射可能导致电机端脉冲峰值接近 DC 母线电压的两倍；根据电压和电缆长度确定是否需要 dU/dt 滤波器或更强电机绝缘；提供对应系列的产品建议表。
- 使用边界：仅用于 Danfoss iC7 配套指导；不得把表中长度/电压范围直接用作其他伺服驱动器的限制。

## SRC-01-0647 — ABB Technical Note 176

- 发布者：ABB
- 标题：Motor cable distance from drives — Technical Note 176
- 版本：REV A，生效日期 2024-06-24，文档号 LVD-EOTKN176U-EN。
- 官方 PDF：https://library.e.abb.com/public/6704602d55da42778215ff96c7bd3d7c/Technical_Note_176_MotorCableDistanceFromDrives.pdf
- 主要内容：分析电机端电压过冲和反射波，列出电机/电缆阻抗、长度、尺寸和 IGBT 上升时间等影响因素；以同一电机的30 m与15 m布线波形展示峰值变化。
- 使用边界：示波器案例的 4 kW/460 V/672 V DC link 等参数是特定测试组合，不能将峰值外推到小型机器人伺服电机。

## 交叉核验要点

1. IEC 60034-18-41 Type I 和 IEC 60034-18-42 Type II 的绝缘目标和测试路线不同，不能仅写“符合 IEC 60034-18”。
2. 电机额定电压、DC 母线电压和电机端脉冲峰值是不同量；相间和相对地应力也必须分别声明。
3. 电缆反射是分布参数与阻抗失配问题，必须记录单程长度、端接、传播速度/特性阻抗、上升时间和电机端测点。
4. 7.5 m、20～25 m 等来自 Siemens 特定参数/产品的示例，不是任何伺服系统的统一安全电缆长度。
5. 额定绝缘热等级不代表绕组已通过对应 PWM 脉冲/局放资格。
6. 工厂资格测试和例行质量控制测试不能被现场短时运行或低频绝缘电阻测试替代。

## 资料保存状态

本轮归档标准/厂商网页的公开元数据、原始 URL 和技术摘要。IEC 标准全文未复制；Siemens/Danfoss/ABB 原厂 PDF 未在本轮确认再分发许可，因此不将原始 PDF 复制进仓库。后续如有合法采购/许可文件，可按项目许可要求归档并记录 SHA-256。
