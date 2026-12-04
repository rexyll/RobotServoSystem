# Åblad 等（2021）：速度不确定性下机器人运动对的连续碰撞检测

- 论文：Continuous Collision Detection of Pairs of Robot Motions Under Velocity Uncertainty
- Fraunhofer-Chalmers 页面：https://fcc.chalmers.se/publication/continuous-collision-detection-of-pairs-of-robot-motions-under-velocity-uncertainty/
- 出版信息：IEEE Transactions on Robotics，2021
- 获取日期：2026-12-04

## 核验摘要

论文研究机器人运动对之间的连续碰撞检测，使用扫掠体不相交判定思路，考虑速度不确定性，并采用受 conservative advancement 启发的清除距离下界方法提高查询效率。

## 工程边界

验证结果依赖运动模型、速度不确定性范围、扫掠体构造、距离下界和终止条件。名义路径之间不相交不代表在时间同步或速度存在不确定性时仍然安全。
