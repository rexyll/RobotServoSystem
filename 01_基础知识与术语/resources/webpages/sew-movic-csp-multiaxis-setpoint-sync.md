# SEW MOVI-C：CSP 周期同步位置给定

- 来源 ID：SRC-01-0176
- 官方文档：https://download.sew-eurodrive.com/download/html/31550045/en-EN/21942965899.html
- 版本：Edition 07/2023
- 访问日期：2026-12-04

## 核验摘录

- CSP 用于位置控制；PLC 的 profile generator 计算位置轮廓，位置给定以周期、时钟同步方式发送至变频器。
- 文档列出的控制对象包括模式、Controlword、Target position、Interpolation time period；反馈包括模式显示、Statusword、Position actual value 和推荐的 Following error actual value。
- 手册要求核对距离/角度/时间单位、用户单位、齿轮比、最大速度和加减速参数，并通过 mode display 确认模式反馈。

## 工程边界

该页面描述 MOVI-C 具体产品及其 PDO 约束。它用于说明一种 CSP 工程实现，不定义所有 CiA 402 驱动器的统一 PDO 数量、内部插补周期或动态性能。
