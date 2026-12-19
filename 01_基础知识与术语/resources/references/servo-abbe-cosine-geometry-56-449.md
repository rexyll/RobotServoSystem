# 56.449 来源摘要：负载侧编码器安装误差、测量轴线偏差与阿贝误差

访问日期：2026-12-19。来源用于几何误差定义、线性编码器安装建议和误差分类。产品资料的具体要求只适用于对应产品/文档，不构成所有机器人伺服系统的统一安装标准。

## SRC-01-1329 — Renishaw, RLE Fibre Optic Laser Encoder Installation Guide

- 文档编号：M-5225-0568-07-A
- 发布/版本信息：Issued 05.2021
- 官方 PDF：https://www.renishaw.com/resourcecentre/download/installation-users-guide-rle-fibre-optic-laser-encoder--121108?userLanguage=en
- 核对位置：印刷页 65–66，章节 “Measurement errors / Geometric errors / Abbé error / Cosine error”。
- 核心内容：
  - 阿贝误差在编码器测量轴与工作轴存在偏置时出现；平台 pitch/yaw 会令工件的运动与编码器读数不同。
  - 对单一 offset d 和 pitch θ，说明公式为 “Abbé error = d × sine θ”。
  - 单独说明测量轴不平行于运动轴时的余弦误差，公式为 “axis length × (1 − cosine angle)”。
  - 指南给出 1000 mm 行程、50 arcsec 夹角下约 29.4 nm 的余弦误差算例。
- 用途：交叉核对本模型对阿贝项和余弦项的分离，以及起止角/行程增量表达。
- 适用边界：RLE 激光编码器产品安装指南；这里使用的是其几何误差说明，不把产品性能规格外推至其他编码器。

## SRC-01-1330 — HEIDENHAIN, Exposed Linear Encoders

- 文档编号：ID208960
- 发布日期：02/2025
- 官方 PDF：https://www.heidenhain.com/fileadmin/pdf/en/01_Products/Prospekte/PR_Exposed_Linear_Encoders_ID208960_en.pdf
- 核对位置：印刷页 14–15，“Measuring accuracy / Application-dependent position error / Mounting location”。
- 核心内容：
  - 不带内置轴承的直线编码器，其整机测量准确度还受实际机器安装的应用相关误差影响。
  - 安装不当会放大导轨误差对测量准确度的影响；为减小阿贝误差，建议将尺安装在机器滑台并尽量接近工作台高度，安装面应平行于机床导轨。
  - 安装面不平可能引起测量刻线变形；还需考虑振动和热源位置。
- 用途：支撑“通过结构布置减小阿贝臂长、提供稳定平行安装基准”的工程建议。
- 适用边界：HEIDENHAIN exposed linear encoder 产品资料。建议是该类尺的安装指导，不是任意机器人或编码器的强制规范。

## SRC-01-1331 — Ted Doiron and John Stoup, “Uncertainty and Dimensional Calibrations”, NIST Journal of Research, Vol. 102, No. 6, Nov–Dec 1997

- 官方 PDF：https://emtoolbox.nist.gov/Publications/NISTJResNov-Dec97-102-6.pdf
- 核对位置：第 3.6 节 “Instrument Geometry”，印刷页 653。
- 核心内容：
  - 说明测量轴具有尺度误差、垂直于运动方向的直线度误差，以及 roll/pitch/yaw 角运动误差。
  - 当测量尺未与实际测量线共线时，角运动会形成 Abbe errors。
  - 图示公式为测量点与测量尺之间的垂直距离 L 乘以 pitch angle error 的正弦，即 “error = L sin θ”。
  - 文档将 Abbe offset 和 instrument geometry errors 与 alignment / cosine errors 分开列入仪器几何误差类别。
- 用途：对照六自由度误差运动的分类，以及阿贝误差和尺度/直线度/角运动误差之间的关系。
- 适用边界：1997 年 NIST 尺寸计量与校准论文；引用其通用几何定义，不将特定校准系统的不确定度数值移植到机器人上。

## 建模交叉核对与限制

1. 模型取 X 为名义运动方向，pitch 为绕 +Y 的右手旋转，yaw 为绕 +Z 的右手旋转；带符号偏置与所选坐标基准绑定。
2. pitch 与 yaw 分别按单平面正弦关系计算后相加。此处不包含任意有限三维复合转角的旋转次序和交叉项。
3. 余弦误差采用有符号行程投影 L(cos α − 1)；其机制与 Abbe offset 不同。
4. 模型的绝对值之和只覆盖已显式建立的几何项，不是全机精度上界，也不是 ISO/GUM 测量不确定度预算。
5. 具体安装公差、角运动和补偿表必须基于被测机器、工件/工具工作点及可追溯几何测量结果确认。
