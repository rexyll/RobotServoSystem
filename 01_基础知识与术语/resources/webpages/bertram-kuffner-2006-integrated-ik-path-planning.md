# Bertram et al. (2006) — An Integrated Approach to Inverse Kinematics and Path Planning for Redundant Manipulators

- 作者：Dominik Bertram, James Kuffner, Ruediger Dillmann, Tamim Asfour
- 会议：IEEE International Conference on Robotics and Automation (ICRA), 2006
- DOI：https://doi.org/10.1109/ROBOT.2006.1641979
- 作者公开论文：https://publications.ri.cmu.edu/storage/publications/pub_files/pub4/bertram_dominik_2006_1/bertram_dominik_2006_1.pdf
- 获取日期：2026-12-04
- 资料类型：同行评审会议论文

## 核心摘要
论文将冗余机械臂的 IK 目标构型选择与路径搜索结合。若先独立选择单一 IK 目标，可能出现目标构型与初始构型处于自由配置空间不同连通分量的情况，导致路径规划失败；同时其他 IK 解可能存在可行路径。论文采用工作空间启发式函数引导 RRT 搜索目标构型区域。

## 本项目使用边界
用于支持“静态 IK 解存在不等于从当前构型路径可达”以及 IK 目标选择与路径规划应联合考虑的论点。论文方法不是所有机械臂的唯一规划算法，也不构成安全认证。
