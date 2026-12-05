# MathWorks stepinfo 阶跃响应指标定义摘要

- 来源ID：SRC-01-0527
- 原始资料：https://www.mathworks.com/help/control/ref/dynamicsystem.stepinfo.html
- 访问日期：2026-12-05
- 来源类型：软件厂商官方算法文档

## 主要指标口径
- RiseTime：从初始值到最终变化量10%～90%的时间。
- SettlingTime：误差首次进入并持续留在指定最终值容差带内的时间；文档默认阈值为2%。
- Overshoot：相对于归一化响应超过最终值的百分比。
- PeakTime：达到峰值的时刻。
- SettlingMin/SettlingMax：响应上升后区间内的最小/最大值。

## 使用边界
这些定义是MathWorks stepinfo工具的计算口径示例，默认阈值和算法不是所有标准或所有行业统一强制要求。工程报告必须显式记录阈值、初始值/最终值、采样和数据预处理。
