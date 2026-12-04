# ros2_control Joint Trajectory Controller：轨迹插值

- ROS 2 Jazzy 官方文档：https://control.ros.org/jazzy/doc/ros2_controllers/joint_trajectory_controller/doc/trajectory.html
- 源码：https://github.com/ros-controls/ros2_controllers
- 访问日期：2026-12-04

文档区分 none 与 spline 插值。spline 策略根据路点字段选择：仅位置采用线性插值；位置和速度采用三次样条；位置、速度和加速度采用五次样条。文档明确位置-only 线性插值会产生路点处速度不连续。这是 ROS 2 Jazzy 中该控制器的实现行为，不是所有运动控制器的统一规范。
