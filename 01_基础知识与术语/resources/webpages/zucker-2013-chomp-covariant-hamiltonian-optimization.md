# Zucker 等（2013）：CHOMP 协变 Hamilton 优化

- 论文：CHOMP: Covariant Hamiltonian Optimization for Motion Planning
- DOI：https://doi.org/10.1177/0278364913488805
- 作者公开 PDF：https://personalrobotics.cs.washington.edu/publications/zucker2013chomp.pdf
- CMU：https://publications.ri.cmu.edu/chomp-covariant-hamiltonian-optimization-for-motion-planning
- 获取日期：2026-12-04

## 核验摘要

论文将轨迹表示为函数空间中的优化变量，构造平滑泛函和障碍泛函，并利用轨迹空间度量形成协变梯度更新。障碍代价可由距离场构造，平滑项可纳入高阶导数或构型相关度量。

## 工程边界

重参数化不变性针对论文所定义的泛函和路径参数化假设，不意味着时间参数化后速度、加速度和 jerk 均满足约束。避障代价也不能替代最终碰撞验证。
