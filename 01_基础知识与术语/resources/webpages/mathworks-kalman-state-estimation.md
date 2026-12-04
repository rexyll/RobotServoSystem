# MathWorks — Kalman Filter and State Estimation

- 来源：MathWorks Control System Toolbox / Simulink documentation
- 官方链接：https://www.mathworks.com/help/control/ref/kalmanfilter.html
- 官方概览：https://www.mathworks.com/help/control/state-estimation.html
- 获取日期：2026-12-04
- 对应来源编号：SRC-01-0079

## 工程摘要

Kalman Filter block 根据状态空间模型和过程/测量噪声协方差估计状态，并可输出状态估计误差协方差。文档列出可检测性和噪声协方差相关约束；状态估计工具链还包括 EKF、UKF 和粒子滤波等非线性估计方法。

## 使用边界

软件工具箱的算法说明不能替代嵌入式定点/浮点实现、实时性、数值稳定性和目标传感器噪声的验证。Q/R 不能仅凭视觉平滑效果随意设定。
