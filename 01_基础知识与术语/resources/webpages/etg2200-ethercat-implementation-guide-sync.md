# ETG.2200 EtherCAT Implementation Guide：同步模式

- 官方 PDF：https://www.ethercat.org/download/documents/ETG2200_V3i2i3_G_R_EtherCATImplementationGuide.pdf
- 访问日期：2026-12-04
- 相关位置：4.4.7 Synchronization among SubDevices and the MainDevice

资料区分 Free Run（从站本地定时器）、SM-event（过程数据接收事件）和 DC 同步（SYNC0/SYNC1 本地硬件事件）。三者应用触发机制与抖动来源不同。具体同步模式和时序能力由 ESC、固件、ESI 和设备配置决定。
