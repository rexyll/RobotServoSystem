# ROS 2 Control：控制器链与参考接口资料摘要

- 官方资料：ROS 2 Control, Controller Chaining / Cascade Control
- 版本：Lyrical documentation；访问日期：2026-12-05
- 原始链接：https://control.ros.org/lyrical/doc/ros2_control/controller_manager/doc/controller_chaining.html
- 对应来源：SRC-01-0498

## 核对要点
- Controller Chaining通过参考接口把前级控制器输出连接到后级控制器输入；级联控制是控制器链的一种。
- CommandInterface是读写接口，常用于向硬件提交命令；StateInterface是只读接口，常用于读取实际状态。
- Controller Manager/ResourceManager跟踪命令接口的claimed状态。
- 示例中控制器进入chained mode后可停用原先的Topic订阅入口，避免外部Topic与链式参考同时作为输入。
- 链式控制器的激活和停用有依赖顺序；链路中断时需要按规则停用相关控制器。
- 参考接口的可用/占用状态可用于调试链式模式是否生效。

## 使用边界
控制器链只描述ros2_control内部控制器之间的数据流和接口管理，不负责驱动器Control Place选择、现场总线多主站仲裁或功能安全授权。框架外命令源必须另设统一入口和写保护。
