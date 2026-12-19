# 56.450 来源摘要：直线轴六自由度误差运动与多轴几何误差

访问日期：2026-12-19。

## SRC-01-1332 — ISO 230-1:2012, Test code for machine tools — Part 1: Geometric accuracy of machines operating under no-load or quasi-static conditions

- 官方标准页面：https://www.iso.org/standard/46449.html
- 官方在线浏览入口：https://www.iso.org/obp/ui?_escaped_fragment_=iso:std:iso:230:-1:ed-3:v1:en
- 状态：ISO 页面说明该 2012 版于 2023 年复审确认继续有效。
- 用途：机器几何精度测试的通用框架；在线浏览条款定义区分轴运动轨迹局部扰动与关联参考直线，并区分轴间 squareness/parallelism 与功能表面 perpendicularity。
- 限制：标准全文受版权保护；此处仅记录公开摘要与在线浏览可见定义，不复制标准全文，也不宣称本合成模型满足标准试验程序。

## SRC-01-1333 — Renishaw, XL-80 laser interferometer system for machine calibration

- 官方产品资料：https://www.renishaw.com/en/laserovy-system-xl-80--8268
- 用途：说明 XL-80/CARTO 可采集 linear、angular、straightness、squareness 等不同几何误差测量；可用于机器运动系统误差识别与测量后的补偿验证。
- 关键注意：厂商产品能力说明不代表所有测量配置均可同时测量全部误差；光学附件和测量方法需按轴向和测量范围选择。

## SRC-01-1334 — Renishaw, XL-80 laser system User Guide

- 官方用户指南：https://www.renishaw.com/resourcecentre/download/user-guide-xl-80-laser-system--133086?userLanguage=en
- 用途：目录区分 pitch/yaw angular measurement、horizontal/vertical straightness 与 horizontal-to-horizontal squareness；用于说明这些误差需要不同测量布置。
- 核对位置：目录印刷页 4（PDF 文本 lines 90–144）；章节分别从应用页 99、124、134、173 开始。
- 限制：产品指南只用于测量方法分类参考，不把 XL-80 特定光学配置推广成所有机器人结构的通用工艺。

## SRC-01-1335 — Traceability of On-Machine Tool Measurement: A Review

- PubMed Central：https://pmc.ncbi.nlm.nih.gov/articles/PMC5539775/
- 用途：综述以刚体行为假设描述机器轴六项误差运动：线性轴的 positioning、两向 straightness、roll、pitch、yaw；并区分轴在机器坐标系中的 location errors。
- 限制：研究综述用于分类交叉核对，不替代 ISO 标准文本或具体机器的测量程序。

## 建模边界

模型使用一阶小角度近似。误差运动向量、轴系方向误差、功能点杠杆臂和轴间角度关系必须分别定义；模型不做完整有限旋转、不含串联机器人 SE(3) 参数辨识、不含热/载荷/动态/柔性项。所有测试数据为合成数据。
