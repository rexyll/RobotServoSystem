# Festo CMMT-ST：CiA 402状态机资料摘要

- 官方资料：Festo CMMT-ST Servo Drive, Manual—Software, Function, Fieldbus, Device Profile
- 文档编号/版本：8240466，2025-07m
- 原始链接：https://media.festo.com/assets/attachment-files/223c3be8a6f77132cc4c5a7c89146a70a827635c62e8c6f68a30468e38c68a195a5866dd22d4b5a3939afd509a52acb70fae982844b6c9f917f65dbe5eca46f8/CMMT-ST_manual_2025-07m_8240466g1.pdf
- 访问日期：2026-12-05
- 对应来源：SRC-01-0495

## 核对要点
- 第11.7节（约521页起）介绍CiA 402有限状态机、状态转换、0x6040控制字和0x6041状态字。
- 列出Not Ready to Switch On、Switch On Disabled、Ready to Switch On、Switched On、Operation Enabled、Quick Stop Active、Fault Reaction Active和Fault等状态。
- 手册指出Quick Stop Active为可选状态，并区分由上位控制器请求的状态转换与驱动器内部条件引发的状态变化。
- 控制字和状态字按位解释；模式专用位还可能承担PP新设定点、Homing启动、Jog等动作。
- 手册还介绍Festo设备内部状态机（含Enabling、Standstill、Error Stop、Brake Test等），说明设备内部功能状态与CiA 402外部通信状态机并非同一层。

## 使用边界
该手册仅适用于其列明的CMMT-ST产品系列、固件和功能配置。内部状态机、制动器逻辑和停止行为不可推广为所有厂商的通用CiA 402语义。文档分发URL可能发生变化，应在后续版本审计时从Festo官方文档库确认。
