# Faroni, Beschi & Pedrocchi — Inverse kinematics of redundant manipulators with dynamic bounds on joint movements

- 作者公开论文：https://re.public.polimi.it/retrieve/08ad5071-1478-4b96-96f2-1dff1e3cdac2/11311-1255958_Faroni.pdf
- 获取日期：2026-12-04
- 资料类型：机器人运动控制研究论文

## 核心摘要
研究冗余机械臂 IK 中的关节动态边界，提出限制 IK 解相对于无碰撞名义关节空间轨迹的偏差，并通过线性约束及次级任务权重调节处理冗余分配问题。论文说明路径跟踪、碰撞规避和关节运动边界需要协调考虑。

## 本项目使用边界
用于说明几何 IK 与动态可执行性不是同一判定。具体速度/加速度边界、动力学约束和控制策略必须基于目标机器人参数、驱动能力和任务剖面重新建模；不得将论文算法直接视为通用安全保证。
