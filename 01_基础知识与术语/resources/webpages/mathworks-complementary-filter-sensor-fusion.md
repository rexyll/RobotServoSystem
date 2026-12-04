# MathWorks — Complementary Filter and Inertial Sensor Fusion

- 来源：MathWorks Sensor Fusion and Tracking Toolbox / Navigation Toolbox
- 官方链接：https://www.mathworks.com/help/fusion/ref/complementaryfilter.html
- 滤波器选择说明：https://www.mathworks.com/help/nav/ug/introduction-on-choosing-inertial-sensor-fusion-filters.html
- 获取日期：2026-12-04
- 对应来源编号：SRC-01-0080

## 工程摘要

互补滤波器融合加速度计、陀螺仪和可选磁力计估计姿态及角速度。不同传感器按频段和误差特性分配权重；文档同时列出部分惯性滤波器的运动假设，例如不应在持续强线性加速度条件下不加判断地使用重力方向校正。

## 使用边界

坐标系、初始姿态、传感器安装、偏置和磁干扰必须处理。MathWorks 工具箱参数不构成通用机器人伺服参数推荐值。
