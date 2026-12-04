# Karaman & Frazzoli (2011) — Sampling-based Algorithms for Optimal Motion Planning

- 作者：Sertac Karaman, Emilio Frazzoli
- 期刊：The International Journal of Robotics Research, 30(7), 2011, pp. 846–894
- DOI：https://doi.org/10.1177/0278364911406761
- MIT DSpace 作者最终稿：https://dspace.mit.edu/entities/publication/77dff1d1-ffd6-42f3-a3a5-fef87a964959
- arXiv：https://arxiv.org/abs/1105.1186
- 获取日期：2026-12-04

## 核心摘要
论文分析 PRM/RRT 类采样规划算法的解代价随样本数增加的渐近行为。指出普通 RRT 及固定 k 邻居 PRM 不具备一般意义上的渐近最优性，提出 PRM* 和 RRT*，证明其在论文假设下具有渐近最优性。

## 本项目使用边界
概率完备性与渐近最优性必须分开描述。渐近最优性不意味着有限样本或有限运行时间内获得最优路径；实际结果还受采样、碰撞检测、代价函数、连接策略和环境几何影响。
