# 56.448 来源摘要：负载侧编码器双反馈与传动比、方向、坐标标定一致性

访问日期：2026-12-19。来源用于产品架构和配置关系对照；所有参数须按具体型号、固件、选件和机械结构复核。

## SRC-01-1324 — Beckhoff AX5000 Functional Description, Version 1.10.0 (2025-11-21)
URL: https://download.beckhoff.com/download/Document/motion/ax5000_hw2_functional_description_en.pdf

查阅章节：16 Configuration of a second feedback on the AX5000，尤其 16.1–16.6（手册印刷页 89–95）。
要点：
- 电机反馈对 AX5000 换相和速度控制仍为必要；第二反馈可用于位置控制。
- 第二反馈的初始调试先仅使用电机反馈，配置 NC 轴比例与速度环，再配置第二编码器。
- 核对两套反馈时，不比较绝对原始计数值；记录两者并移动已知距离，然后比较变化量和计数方向。
- 两者计数方向不一致时可在产品配置中反转第二反馈；方向相同但增量数不同时，应检查 signal periods per rotation 与 length per signal period。
- 反馈齿轮比示例将 125 mm 皮带轮周长和 i=3 齿轮比组合，给第二反馈设置 1/3 feedback gear ratio，使其与电机每转增量相匹配。
PDF 可检索正文已阅读；截图端点在本次研究中不可访问，故未将截图作为核对依据。配置语义仅适用于指定 AX5000 文档版本。

## SRC-01-1325 — Beckhoff InfoSys: Configuration of a second feedback on the AX5000 servo drive
URL: https://infosys.beckhoff.com/content/1033/ax5000_function_doku_hw2/10492870539.html

要点：
- 官方在线说明第二个编码器可直接安装于负载侧；电机反馈仍用于换相/速度，第二反馈用于位置控制。
- 应与 AX5000 固件、第二反馈类型和硬件选件限制一并阅读。

## SRC-01-1326 — maxon Support: EPOS4 Dual loop control
URL: https://support.maxongroup.com/hc/en-us/articles/360012314820-EPOS4-Dual-loop-control

页面日期显示 2024-08-29，访问日期：2026-12-19。
要点：
- 电机侧 encoder 作为 auxiliary loop 的反馈，负载侧 encoder 作为 main loop 的反馈。
- EPOS4 双反馈方案与内层电流环级联，需准确配置两传感器之间的总传动比和方向。
- maxon 对负载侧编码器分辨率给出产品应用建议：通常至少达到目标定位精度的 2–4 倍；这是该厂商的选型建议，不是行业标准。
- 资料说明减速器、丝杠、皮带中的回差/弹性可能导致负载位置振荡或定位不准，第二负载编码器可直接观察负载侧位置。

## SRC-01-1327 — maxon EPOS4 Application Notes Collection, Chapter 10 Dual Loop Control, rel9611 (2021-03)
URL: https://support.maxongroup.com/hc/en-us/article_attachments/4413372799634

要点：
- Auxiliary loop 使用电机编码器进行速度控制；main loop 使用负载编码器进行位置控制。
- 文档给出双环结构、主环/辅环任务和该产品的采样周期示例。
- 主环比例增益调度与二阶滤波用于缓和动态柔性/共振相关问题；具体算法和参数是 EPOS4 产品实现，不能作为通用控制算法。
- PDF 截图端点在本次研究中不可访问；已检索文本，没有声称完成图像页核对。

## SRC-01-1328 — Beckhoff AX5701 / AX5721 Encoder Option Cards
URLs:
- https://www.beckhoff.com/en-us/products/motion/servo-drives/ax5000-digital-compact-servo-drives/ax5701.html
- https://www.beckhoff.com/en-us/products/motion/servo-drives/ax5000-digital-compact-servo-drives/ax5721.html

要点：
- AX5000 多反馈接口需要结合正确编码器选件卡和反馈协议能力核对。
- AX5701、AX5721 支持的接口类型不同；不能假定任何编码器协议都能直接接入。
- 选件型号与接口列表是产品硬件能力资料，不可推广至其他驱动器。

## 交叉核对原则
1. 确认两只编码器的安装位置、协议、分辨率、计数方向和信号质量。
2. 通过共同机械参考位置建立坐标零偏；随后用独立已知行程比较两侧增量。
3. 齿轮比或电子齿轮参数要结合机械减速比、丝杠导程/皮带轮周长、编码器计数定义和驱动器单位体系一起核对。
4. 位置残差不自动等于零偏错误；受载弹性变形、回差、安装位置和传感器不同步均可能造成残差。
