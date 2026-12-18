# 56.436 来源摘要：坐标系、TCP、负载与规划配置版本一致性

## SRC-01-1253 — ROS 2 tf2 overview
https://docs.ros.org/en/rolling/Concepts/Intermediate/About-Tf2.html
tf2 管理多坐标系之间带时间缓存的关系，并支持在指定时间查询 source/target frame 变换。恢复轨迹必须核对 frame 语义、变换方向和时间，而不只是 frame 名称。访问日期：2026-12-18。

## SRC-01-1254 — MoveIt launch files: publishing transforms
https://moveit.picknik.ai/main/doc/how_to_guides/moveit_launch_files/moveit_launch_files_tutorial.html
MoveIt 启动配置示例显式发布 world 到 base_link 的静态变换，并由 robot_state_publisher 根据 URDF 和 joint states 发布机器人 frame transforms。用于说明机器人模型与 TF 发布共同决定规划坐标系。访问日期：2026-12-18。

## SRC-01-1255 — MoveIt URDF/SRDF tutorial
https://moveit.picknik.ai/main/doc/examples/urdf_srdf/urdf_srdf_tutorial.html
URDF 描述物理关节；SRDF 补充关节组、默认配置、碰撞检查信息及额外变换。模型与语义配置应分别纳入版本管理和恢复校验。访问日期：2026-12-18。

## SRC-01-1256 — MoveIt Planning Scene
https://moveit.picknik.ai/main/doc/examples/planning_scene/planning_scene_tutorial.html
PlanningScene 以 RobotModel/URDF/SRDF 为基础维护碰撞与约束检查；Allowed Collision Matrix 会改变哪些对象对需要执行碰撞检测。因此规划场景和 ACM 版本变化必须触发恢复兼容性检查。访问日期：2026-12-18。

## SRC-01-1257 — MoveIt Kinematics and collision checking
https://moveit.picknik.ai/main/doc/concepts/kinematics.html
MoveIt 的 FK/雅可比与 RobotState 集成；IK 通过插件配置；碰撞检查在 Planning Scene 中完成，支持 mesh、primitive 和 Octomap。用于说明机器人模型、运动学插件与碰撞世界均是规划上下文的一部分。访问日期：2026-12-18。

## SRC-01-1258 — ROS 2 URDF physical and collision properties
https://docs.ros.org/en/rolling/Tutorials/Intermediate/URDF/Adding-Physical-and-Collision-Properties-to-a-URDF-Model.html
URDF inertial 属性包括质量与惯量张量；collision 几何用于碰撞表示。用于解释负载/动力学和碰撞模型参数应作为独立配置资产管理。访问日期：2026-12-18。

以上均为官方项目文档链接；本摘要仅作技术要点归纳，不复制完整文档。
