# Servo encoder reference validity — source notes (56.437)

研究日期：2026-12-18。以下为官方资料的适用范围摘要，不替代具体型号手册。

## SRC-01-1259 — PLCopen Motion Control, Part 1, Version 2.0
- URL: https://www.plcopen.org/system/files/downloads/plcopen_motion_control_part_1_version_2.0.pdf
- 官方版本：Version 2.0；发布于 2011-03-17。
- 相关部分：MC_Home 功能块定义。
- 关键点：MC_Home 用于命令轴执行 search-home 序列；Position 用于参考信号检测时设置绝对位置；具体序列参数由厂商/轴配置决定。它是通用功能块，不是统一的设备寻零算法。
- 本专题用途：解释回零抽象、完成/错误状态和厂商差异。标准年代较早，不能据此推断现代特定驱动器的全部行为。
- 使用限制：不复制标准全文；仅记录元数据与转述。

## SRC-01-1260 — Beckhoff AX5000: Position reference systems and encoder systems
- URL: https://infosys.beckhoff.com/content/1033/ax5000_system_doku_hw2/649680011.html
- 官方在线技术文档；访问日期：2026-12-18。
- 关键点：文档区分绝对测量系统、部分绝对系统（如单圈）与增量系统；其示例中绝对系统在全行程唯一且以持久偏置校准时可在重启后不再寻零，而部分绝对与增量系统具有不同的参考需求。
- 本专题用途：建立编码器类型与重启后的坐标唯一性区别。
- 使用限制：这是 Beckhoff 系统文档中的分类示例，不可视为所有供应商的兼容性承诺。

## SRC-01-1261 — Beckhoff TF5200: Reference loss (reference monitoring)
- URL: https://infosys.beckhoff.com/content/1033/tf5200_homing/343718795.html
- 官方在线技术文档；访问日期：2026-12-18。
- 关键点：电池备份型绝对编码器可能因备份电池耗尽而提供错误位置；关键驱动参数变更也可能导致已参考轴失去参考。文档说明通过驱动器 reference signal 对轴参考状态进行监视。
- 本专题用途：支撑“绝对读数不自动等于参考可信”的失效场景，以及对驱动器参考标志进行交叉检查。
- 使用限制：文档明确指出该参考监测功能适用的驱动器类型有限；不能把 Beckhoff 参数或实现外推为通用接口。

## SRC-01-1262 — Beckhoff EL515x: Basics incremental encoder
- URL: https://infosys.beckhoff.com/content/1033/el515x/9828674955.html
- 官方在线硬件文档；访问日期：2026-12-18。
- 关键点：A/B 正交信号决定计数方向，C 通道为零脉冲；文档说明增量编码器需通过参考运行建立无歧义位置，可使用参考凸轮或零脉冲。
- 本专题用途：说明计数、方向、解码和参考信号之间的关系。
- 使用限制：仅作增量编码器原理示例，不据此推断其他编码器接口的位宽、字节序或 PDO 映射。

## SRC-01-1263 — Beckhoff TwinCAT PLC library: MC_Home
- URL: https://infosys.beckhoff.com/content/1033/tcplclib_tc2_mc2/70117515.html
- 官方在线 PLC library 文档；访问日期：2026-12-18。
- 关键点：回零参考模式与编码器类型有关；该实现列出默认寻零、直接设置位置、强制校准、重置校准等模式，并说明具体参考位置与校准凸轮输入。
- 本专题用途：证明不同 MC_Home 模式可能对应运动寻零或不运动的坐标设定/校准，不能仅看功能块名称猜测物理运动。
- 使用限制：这是 TwinCAT 的实现行为，不是 PLCopen 对所有供应商的统一要求。

## SRC-01-1264 — Lenze i950: CiA 402 homing control and status
- URL: https://docs.lenze.com/en/Subsystems/ServoInverter_i950_cabinet_CiA_adv/Content/EN/LenzeServoInverter-i950_TA_CiA402_advanced_43256.html
- 厂商官方在线手册；访问日期：2026-12-18。
- 关键点：该实现以 0x6060 = 6 选择 Homing；0x6040 bit 4 用于启动/取消示例；0x6041 bit 12/13 报告完成/错误，扩展状态字还提供参考已知状态。
- 本专题用途：作为 CiA 402 厂商映射示例，支撑需要分别检查完成、错误和 reference-known 证据。
- 使用限制：不要将该厂商扩展状态字、位语义细节或对象支持范围推广到所有 CiA 402 驱动器。

## SRC-01-1265 — ros2_control: Joint Limiting
- URL: https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/joint_limiting.html
- 官方 ROS 2 Control Rolling 文档；访问日期：2026-12-18。
- 关键点：ros2_control 可针对 joint/interface 配置 command limits，并输出 position/velocity/acceleration 等限位信息。
- 本专题用途：区分软件命令限位与机械零位/编码器参考状态；限位机制不能证明机械参考有效。
- 使用限制：Rolling 是开发版文档，实际接口行为需按目标 ROS 2 发行版确认。

## 总体证据边界
- 官方文档证明的是对应标准/产品/软件的定义与实现说明；不证明所有伺服系统使用相同编码器状态、回零算法或数据对象。
- 电池备份、单圈/多圈范围、掉电保持、电机与负载侧测量关系、制动器/机械联接检查均需回到具体型号资料与机器集成设计确认。
- 本归档保存摘要与链接，不复制受版权保护的标准/手册全文。
