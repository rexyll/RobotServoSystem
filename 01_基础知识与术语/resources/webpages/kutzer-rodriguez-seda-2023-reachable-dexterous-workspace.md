# ASME IMECE2023：可达工作空间与灵巧工作空间

- 来源 ID：SRC-01-0136
- 作者：Michael D. M. Kutzer、Erick Rodriguez-Seda
- 论文：Teaching the Reachable and Dexterous Workspace of Articulated Robotic Manipulators Using Matlab Animation
- 会议：Proceedings of the ASME 2023 International Mechanical Engineering Congress and Exposition
- 论文编号：IMECE2023-113471
- 访问日期：2026-12-04
- 原始链接：https://www.usna.edu/Users/weaprcon/rodrigue/pubs/C23.pdf

## 核心核验摘要

1. 论文以末端执行器或工具中心点（TCP）为参考点，区分 reachable workspace 与 dexterous workspace。
2. Reachable workspace 是 TCP 在至少一种末端姿态下能够到达的位置区域。
3. Dexterous workspace 是 TCP 能够以全部可行末端姿态到达的位置区域；作者特别说明“可行姿态”应按机械臂受约束任务来定义。
4. 论文的二维工作空间生成方法以正运动学和关节限位为输入，通过逐关节运动和几何区域变换生成可视化区域。
5. 论文明确其方法依赖 MATLAB 二维 polyshape 可视化，因此不能把它当作通用三维工作空间计算或碰撞检测算法。

## 使用边界

- 同行评审会议论文，证据等级用于支持概念和教学算法摘要，不是标准规范。
- 论文对 Yaskawa 机器人工作范围图的引用只作为论文中的图示案例，不应将图中具体型号尺寸泛化为行业参数。
- 工程工作空间还需另行考虑碰撞、负载、速度/加速度、热、工具偏置和安全约束；这些约束不是论文所述二维算法自动覆盖的全部内容。

## 归档说明

本地保存本摘要、论文元数据与原始链接；未复制受版权保护论文全文。
