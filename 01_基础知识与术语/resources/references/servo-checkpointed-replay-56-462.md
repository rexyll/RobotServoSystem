# 56.462 来源摘要：历史状态检查点与延迟测量增量重放

## SRC-01-1383 — ROS robot_localization, State Estimation Nodes documentation (rolling-devel)
- 页面：https://github.com/cra-ros-pkg/robot_localization/blob/rolling-devel/doc/state_estimation_nodes.rst
- 访问日期：2026-12-20。
- 相关段落：~smooth_lagged_data 与 ~history_length（行 364–369）；permit_corrected_publication（行 310–312）。
- 用途：官方维护文档说明迟到测量到达后回退到该测量之前的状态并重新处理后续测量直到当前时间；history_length 应至少覆盖迟到测量与当前状态之间的时间差。文档还区分状态被更正后是否重新发布旧时间戳的估计。本专题不复刻 ROS EKF/UKF。

## SRC-01-1384 — Ranganathan, Kaess and Dellaert, Fast 3D Pose Estimation With Out-of-Sequence Measurements, IROS 2007, pp. 2486–2493
- 作者页面：https://www.cs.cmu.edu/~kaess/pub/Ranganathan07iros.html
- PDF：https://www.cs.cmu.edu/~kaess/pub/Ranganathan07iros.pdf
- 访问日期：2026-12-20。
- 用途：机器人 3D 位姿估计使用 fixed-lag smoothing 合并多个异步测量源；论文采用平方根平滑和稀疏矩阵分解处理 OOSM。本专题的标量 alpha-beta checkpoint replay 与其算法不同。

## SRC-01-1385 — Kim, A computationally efficient fixed-lag smoother using recent finite measurements, Measurement, 46(1), January 2013, pp. 846–850
- DOI：https://doi.org/10.1016/j.measurement.2012.09.021
- 出版社页面：https://www.sciencedirect.com/science/article/abs/pii/S0263224112003703
- 访问日期：2026-12-20。
- 用途：有限记忆固定滞后平滑的窗口结构，以及窗口长度与估计性能、在线计算复杂度、内存需求的权衡。论文算法和理论结果不泛化为本专题的 checkpoint 计数模型。
