# Kalakrishnan 等（2011）：STOMP 随机轨迹优化

- 论文：STOMP: Stochastic Trajectory Optimization for Motion Planning
- DOI：https://doi.org/10.1109/ICRA.2011.5980280
- IEEE：https://ieeexplore.ieee.org/document/5980280
- 公开 PDF：https://ftp.oregonstate.edu/pub/ros/ros_wiki_mirror/attachments/Papers%282f%29ICRA2011_Kalakrishnan/kalakrishnan_icra2011.pdf
- 获取日期：2026-12-04

## 核验摘要

STOMP 围绕初始轨迹生成多条随机扰动轨迹，评估平滑与障碍等代价，并按代价权重组合扰动更新轨迹。其特定优化算法不需要代价梯度，因此可纳入某些难以微分的代价。

## 工程边界

随机探索可能改善部分局部极小问题，但不是全局最优或概率完备性证明。结果依赖随机种子、扰动分布、样本预算、代价尺度和初始轨迹。
