# CAN in Automation (CiA), CiA 402 series: CANopen device profile for drives and motion control

- 来源ID：SRC-01-0530
- 官方/原始链接：https://www.can-cia.org/can-knowledge/cia-402-series-canopen-device-profile-for-drives-and-motion-control
- 访问日期：2026-12-06

官方概述说明CiA 402标准化伺服驱动器、变频器和步进驱动控制器的功能行为、状态机、控制字/状态字及多种运行模式；部分内容纳入IEC 61800-7系列。2024年CiA发布修订版，涉及64位位置值和新增模式；设备支持子集与互换性仍需按具体版本/厂商核验。用途：设定值、目标/实际位置速度力矩、模式名与驱动状态的语境。核验等级E2（协议组织官方概述，不代替完整规范）。

## 使用边界

本摘要用于术语语义和工程概念交叉核对，不替代完整标准、协议、论文或具体产品手册。涉及具体设备时，必须核验型号、固件、协议版本、配置对象和测试条件。

## 版本状态核验（2026-12-06）

除CiA 402系列概述外，还核对了CiA官方Technical Documents目录和2025年12月CAN Community News：

| 部分 | 官方目录显示版本 | 目录日期 | 访问时状态/范围 |
|---|---|---|---|
| CiA 402-1 | V5.0.0 | 2023-12-05 | General definitions；PDS功能元素的一般定义与应用模式 |
| CiA 402-2 | V5.0.0 | 2024-02-06 | DSP；Operation modes and application data，含驱动功能行为、运行模式、实时控制对象及PDS FSA |
| CiA 402-3 | V5.0.0 | 2024-02-06 | DSP；PDO通信与映射参数 |

2025-12的CiA新闻称CiA 402系列已启动新一轮修订。访问日期2026-12-06时，官方目录仍显示上述V5.0.0条目；因此不能把V5.0.0 DSP表述为最终发布DS，也不能把“启动修订”误写为新版已发布。项目正式冻结协议基线前，须重新核对CiA/IEC目录、设备手册与EDS/ESI。

参考：
- CiA Technical Documents：https://www.can-cia.org/cia-groups/technical-documents
- CiA CAN Community News 2025-12：https://www.can-cia.org/fileadmin/cia/documents/publications/cnlm/december_2025/25-4_cnlm.pdf

