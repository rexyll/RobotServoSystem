# ros2_control Joint Trajectory Controller：执行语义

- ROS 2 Jazzy 官方文档：https://control.ros.org/jazzy/doc/ros2_controllers/joint_trajectory_controller/doc/userdoc.html
- ROS 2 Rolling 文档：https://control.ros.org/rolling/doc/ros2_controllers/joint_trajectory_controller/doc/userdoc.html
- 访问日期：2026-12-04

控制器根据带时间戳的路点在时间上插补，支持 position、velocity、effort 等 command interface，并提供实时安全实现。Rolling 文档进一步描述轨迹替换、从期望状态插补及位置-only action chunks 的上采样行为。Rolling 与 Jazzy 版本功能可能不同；实际项目应锁定发行版和源码版本。
