# Rockwell Motion Axis Homing — 资料摘要

- 原始资料：https://literature.rockwellautomation.com/idc/groups/literature/documents/um/motion-um001_-en-p.pdf
- 来源ID：SRC-01-0515；MOTION-UM001K-EN-Q，2022-11。
- 内容要点：区分Active、Passive和Absolute Homing；Active会命令轴运动搜索配置事件，Passive不由控制器命令轴运动，Absolute依赖支持绝对反馈的硬件和配置。文档还说明Homed Status与Feedback Integrity的不同语义。
- 工程应用：将参考建立完成与反馈可信度分别管理，断电、重连、反馈故障和shutdown可能影响Homed状态。
- 适用边界：Rockwell轴类型和指令语义不能直接视为所有驱动器通用行为。
