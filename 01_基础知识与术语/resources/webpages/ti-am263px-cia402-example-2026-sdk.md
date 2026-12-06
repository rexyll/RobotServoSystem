# TI AM263PX EtherCAT SubDevice：CiA 402运行模式与对象语义（2026 SDK）

- 来源ID：SRC-01-0542
- 官方文档：https://software-dl.ti.com/processor-industrial-sw/esd/ind_comms_sdk/am263px/2026_00_00_06/docs/am263px/ethercat_subdevice/example2.html
- 访问日期：2026-12-06
- SDK文档版本路径：2026_00_00_06

## 与术语治理直接相关的内容

TI示例将对象语义区分为：
- 0x6060 Modes of operation：控制器/主站向驱动器请求某个运行模式。
- 0x6061 Modes of operation display：读取驱动器当前模式。
- 0x6040 Controlword、0x6041 Statusword：用于驱动器CiA 402状态机控制与状态反馈；不与0x6060/0x6061构成同一语义对象。

示例列出常见模式及代码：

| 模式 | 代码 |
|---|---:|
| Profile Position | 1 |
| Velocity | 2 |
| Profile Velocity | 3 |
| Profile Torque | 4 |
| Homing | 6 |
| Interpolated Position | 7 |
| Cyclic Synchronous Position | 8 |
| Cyclic Synchronous Velocity | 9 |
| Cyclic Synchronous Torque | 10 |
| Cyclic Synchronous Torque with commutation angle | 11 |

## 使用边界

TI页面将上述模式列为建议驱动器支持的模式；不得把示例表误读为所有CiA 402设备均必须实现的完整模式集合。可用模式、对象访问属性、PDO映射、模式切换条件、动态行为和实际控制环部署仍需核对CiA/IEC适用版本、EDS/ESI及具体驱动器手册。

该文档是TI官方SDK应用示例，可直接支持对象索引和示例模式值的技术解释，但不能替代CiA正式规范、ETG规范或设备认证文件。
