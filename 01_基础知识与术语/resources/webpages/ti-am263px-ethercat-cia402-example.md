# TI AM263PX EtherCAT SubDevice：CiA 402 示例

- 官方 SDK 文档：https://software-dl.ti.com/processor-industrial-sw/esd/ind_comms_sdk/am263px/2025_00_00_08/docs/am263px/ethercat_subdevice/example2.html
- 访问日期：2026-12-04

示例列出 PP=1、PV=3、PT=4、IP=7、CSP=8、CSV=9、CST=10 等模式，说明 0x6060/0x6061 模式对象、0x6040/0x6041 状态机对象及典型目标/反馈对象。资料明确 CiA 402 FSA 与 EtherCAT ESM 独立；并给出 DC 同步模式下 Sync0 ISR、SM 同步模式下 PDI ISR 与 PDO 数据缓冲处理示例。它是 TI SDK 应用示例，不替代 CiA/ETG 正式规范或具体驱动器手册。
