# ROS 2 Control：Controller Manager与命令接口资源管理资料摘要

- 官方资料：ROS 2 Control, Controller Manager
- 版本：Lyrical documentation；访问日期：2026-12-05
- 原始链接：https://control.ros.org/lyrical/doc/ros2_control/controller_manager/doc/userdoc.html
- 对应来源：SRC-01-0497

## 核对要点
- Controller Manager负责控制器生命周期、硬件组件生命周期及硬件接口访问。
- 控制器声明其需要的CommandInterface与StateInterface；ResourceManager管理硬件资源和命令接口访问关系。
- 控制器切换服务提供激活/停用控制器的策略；默认严格性策略可配置为strict或best_effort。
- 控制器可配置fallback_controllers；官方文档提示回退控制器是否能激活取决于接口可用性，并建议先在仿真中测试。
- 若硬件组件读写失败或控制器更新返回错误，Controller Manager可停用相关控制器或控制器链；硬件自停用时是否停用控制器也有相应策略。
- 命令限制可由Controller Manager按机器人描述中的关节限制执行。

## 使用边界
CommandInterface claim是ros2_control框架内部资源管理，不是跨进程、跨主站或驱动器本地面板的全局控制权锁。任何绕过ResourceManager直接写PDO、驱动API或现场总线的路径都必须在系统架构中另行隔离和治理。Lyrical文档是该发行系列文档，部署时应匹配实际ROS 2发行版和ros2_control软件版本。
