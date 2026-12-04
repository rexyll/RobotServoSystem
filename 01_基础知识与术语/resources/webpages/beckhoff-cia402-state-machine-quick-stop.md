# Beckhoff CiA 402 状态机与 Quick stop

- 来源：SRC-01-0051；发布者：Beckhoff Automation
- ET9300 官方应用说明：https://download.beckhoff.com/download/Document/io/ethercat-development-products/an_et9300_v1i10.pdf
- 0x605A 官方对象说明：https://infosys.beckhoff.com/content/1033/ax8xxx_object/18797960203.html
- 获取日期：2026-12-04；证据等级 E1

ET9300 展示 CiA 402 驱动状态机，包括 Quick stop active、Fault reaction active 等状态。对象 0x605A Quick stop option code 用于选择快速停止后的动作；可选行为及默认值依设备和修订版而异。

EtherCAT ESM 的 INIT、PRE-OP、SAFE-OP、OP 与 CiA 402 驱动状态机是不同层次。Quick stop 是驱动停止行为，不因名称而成为安全急停，也不等同 STO。

仅保存官方 URL 和摘要。
