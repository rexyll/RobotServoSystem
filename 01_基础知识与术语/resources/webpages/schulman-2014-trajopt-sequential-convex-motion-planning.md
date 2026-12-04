# Schulman 等（2014）：TrajOpt 序列凸优化

- 论文：Motion planning with sequential convex optimization and convex collision checking
- DOI：https://doi.org/10.1177/0278364914528132
- 出版方：https://journals.sagepub.com/doi/full/10.1177/0278364914528132
- 作者公开 PDF：https://rll.berkeley.edu/~sachin/papers/Schulman-IJRR2014.pdf
- 获取日期：2026-12-04

## 核验摘要

TrajOpt 使用序列凸优化过程，采用 hinge-loss 碰撞惩罚并在外层调整惩罚系数；论文还提出直接考虑连续时间安全的无碰撞约束表达。

## 工程边界

凸性是每次局部近似子问题的性质，不意味着原始非凸运动规划问题全局凸。连续碰撞约束的有效性依赖几何、运动插值、距离计算和数值容差假设。最终轨迹仍应独立复验。
