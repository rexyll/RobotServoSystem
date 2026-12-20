# 56.465 来源摘要：电机侧/负载侧双编码器传动换算与一致性诊断

## SRC-01-1392 — ABB, Servo drive and motor packages, Catalog 3AXD10001072725 Rev A EN
- PDF：https://library.e.abb.com/public/4b0b948ebdab427297707ee13b48c314/Servo_drive_and_motor_packages_Catalog_3AXD10001072725_RevA_EN.pdf
- 文档版本日期：2020-05-25；访问日期：2026-12-20。
- 相关位置：印刷页 8（dual encoder input / dual loop control）、印刷页 12（Dual Encoder Solutions）。
- 用途：厂商驱动器支持电机侧与负载侧双编码器输入，用于 dual-loop/line shaft following 和补偿机械传动误差；并显示电机反馈与负载/线轴编码器分接输入的连接配置。
- 具体驱动器是否支持双编码器、支持哪些反馈协议及两路的回路用途，必须以具体产品手册为准。

## SRC-01-1393 — Yaskawa, Direct Drive Servo Technology, White Paper WP.MTN.16
- PDF：https://www.yaskawa.com/delegate/getAttachment?cmd=documents&documentId=WP.MTN.16&documentName=WP.MTN.16.pdf
- 访问日期：2026-12-20。
- 相关位置：印刷页 8–10，Backlash / Accuracy and Repeatability / Full Closed Loop。
- 用途：解释齿轮回差在换向时产生 lost motion、传动刚度/回差会使电机编码器指示位置与负载实际位置不同，以及附加负载编码器用于 full closed-loop 位置反馈的架构。本文是直驱技术白皮书，不为具体减速器提供本项目所需误差界数值。

## SRC-01-1394 — Yamada and Fujimoto, Precise Joint Torque Control Method for Two-inertia System with Backlash Using Load-side Encoder, IEEJ Journal of Industry Applications, 8(1), 2019, pp. 75–83
- DOI：https://doi.org/10.1541/ieejjia.8.75
- J-STAGE：https://www.jstage.jst.go.jp/article/ieejjia/8/1/8_75/_article
- 出版日期：2019-01-01；访问日期：2026-12-20。
- 用途：两惯量/回差系统使用负载侧编码器信息进行关节控制与回差补偿的研究背景。论文模型和实验结果不转化为本专题通用机械容差。

## SRC-01-1395 — Weigand, Gafur and Ruskowski, Flatness Based Control of an Industrial Robot Joint Using Secondary Encoders, Robotics and Computer-Integrated Manufacturing, 68, 2021, Article 102039
- DOI：https://doi.org/10.1016/j.rcim.2020.102039
- DFKI publication page：https://www.dfki.de/web/forschung/projekte-publikationen/publikation/11639
- 出版日期：2021-04；访问日期：2026-12-20。
- 用途：工业机器人关节采用次级编码器反馈，建模柔性关节、非线性摩擦、非线性刚度和传动回差的工程/研究背景。论文的控制器设计和真实机器人实验不作为本专题实机验证证据。

## SRC-01-1396 — Mesmer et al., Robust design of independent joint control of industrial robots with secondary encoders, Robotics and Computer-Integrated Manufacturing, 73, 2022, Article 102232
- DOI：https://doi.org/10.1016/j.rcim.2021.102232
- ScienceDirect：https://www.sciencedirect.com/science/article/abs/pii/S0736584521001149
- 出版日期：2022-02；访问日期：2026-12-20。
- 用途：工业机器人二次编码器、关节侧位置反馈、关节柔顺性识别及鲁棒控制设计的研究背景。具体系统设计和性能数字不泛化。
