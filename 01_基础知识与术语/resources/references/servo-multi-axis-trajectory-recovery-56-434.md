# 56.434 参考来源摘要

访问日期：2026-12-18。

## SRC-01-1242 — ROS 2 Design: Actions
https://design.ros2.org/articles/actions.html

ROS 2 Action 用于长时目标，支持 feedback、result 和可选 cancel；goal server 维护 ACCEPTED、EXECUTING、CANCELING、SUCCEEDED、ABORTED、CANCELED 状态。cancel 请求由 server 接受后才进入 CANCELING，完成取消由 server 转为 CANCELED。用于说明请求与完成状态必须区分。该设计文档不定义底层伺服轴停止过程。

## SRC-01-1243 — PLCopen Motion Control Part 1, Version 2.0
https://plcopen.org/system/files/downloads/plcopen_motion_control_part_1_version_2.0.pdf

PLCopen Motion Control 标准化运动控制功能块接口。MC_Halt 用于受控减速至零速，BufferMode 影响命令排队/覆盖语义；不能简单将其等同于不可中断的停止操作。用于运动控制状态与命令仲裁背景。不同实现需核对具体版本和厂商说明。

## SRC-01-1244 — Kollmorgen KAS MC_Stop
https://webhelp.kollmorgen.com/kas/content/11.techrefs/motion-plcopen/Control/MC_Stop.htm

厂商文档说明该实现的 MC_Stop 会中止当前 move、移除队列下一 move、执行受控停止并进入 Stopping；在停止状态期间同轴不允许其他运动 FB，Done 后转 StandStill。用于具体实现案例，不推广为所有 PLCopen 设备行为。

## SRC-01-1245 — Kollmorgen KAS MC_Halt
https://webhelp.kollmorgen.com/kas-beta/Content/11.TechRefs/Motion-PLCopen/PLCopenMotion/MC_Halt.htm

厂商文档说明 MC_Halt 将轴减速到零速，属于可排队的单轴运动；与 MC_Stop 不同，某些配置下后续运动命令可覆盖正在执行的 Halt。用于对比可覆盖减速与不可中断停止语义。

## SRC-01-1246 — ABB PLCopen function blocks overview
https://help.plc.abb.com/Overview%20of%20PLCopen%20function%20blocks.html

ABB 文档列出单轴运动功能块与多轴功能块（例如 cam、gear、combine axes 等），说明多轴协调动作属于独立功能类别，不可简单由多个单轴命令拼接推断。用于多轴运动控制范围背景。

## 证据分级与限制

ROS 2 Design、PLCopen 标准文档及厂商官方手册属于一手技术来源。它们支持任务取消、运动停止与多轴功能分类的概念依据；不直接规定通用多轴轨迹中断恢复协议、共同检查点格式或安全恢复授权。本专题状态机与测试为应用层设计模型，不替代机器人厂商文档、风险评估或安全验证。
