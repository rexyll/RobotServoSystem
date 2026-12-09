# 机器人伺服功能安全与FSoE：官方标准和厂商资料核对

访问日期：2026-12-07

## 标准版本基线
- IEC 61800-5-2:2016+AMD1:2026 CSV，Edition 2.1，2026-10-30发布。驱动系统安全相关PDS(SR)的设计、集成和验证。
- IEC 61784-3:2021+AMD1:2024 CSV，Edition 4.1。功能安全现场总线通用规则和profile，采用black-channel原则。
- IEC 62061:2021+AMD1:2024+AMD2:2026 CSV，Edition 2.2，2026-03-20发布。机器安全相关控制系统设计、集成和验证。
- IEC 60204-1:2016+AMD1:2021 CSV，Edition 6.1。机器电气设备要求，包含PDS/STO/急停。
- ISO 13850:2015仍为已发布版本；ISO/WD 13850于2026年启动修订工作。
- ISO 13849-1:2023用于SRP/CS设计方法；ISO 10218-1/-2:2025用于工业机器人本体和应用安全。

## 功能理解
- STO：不再提供可产生转矩的能量；不监测静止，不等于电气隔离。
- SS1：受控减速后STO；常见产品变体有SS1-t和SS1-r。
- SS2：受控减速后SOS，驱动功率保持可用。
- SOS：监测静止状态/位置偏差，保持驱动控制能力。
- SLS：安全监控速度上限。
- SBC：安全相关制动器控制，不能忽略制动器反馈和机械验证。

## FSoE
ETG说明FSoE为安全通信层，使用black-channel方法，标准化于IEC 61784-3。共享EtherCAT物理介质不使普通PDO成为安全通信；普通MainDevice路由FSoE也不代表它本身实现安全逻辑。系统安全等级需由安全端点、子系统、配置和整体安全生命周期共同评估。

## 停止与复位
IEC 60204-1停止类别0/1/2与ISO 13849-1类别B/1/2/3/4不是同一分类。急停复位不得直接启动机器。急停复位、安全功能复位、驱动器使能和程序启动应分别管理。

## 官方/厂商来源
- SRC-01-0789 ETG FSoE Safety: https://www.ethercat.org/en/safety.html
- SRC-01-0790 IEC 61800-5-2:2016+AMD1:2026: https://webstore.iec.ch/en/publication/117563
- SRC-01-0791 IEC 61784-3:2021+AMD1:2024: https://webstore.iec.ch/en/publication/92494
- SRC-01-0792 IEC 62061:2021+AMD1:2024+AMD2:2026: https://webstore.iec.ch/en/publication/112847
- SRC-01-0793 IEC 60204-1:2016+AMD1:2021: https://webstore.iec.ch/en/publication/71256
- SRC-01-0794 ISO 13850:2015: https://www.iso.org/standard/59970.html
- SRC-01-0795 ABB Technical Guide No. 10: https://library.e.abb.com/public/acd23f92341a4d50bf3500a245494af8/EN_TechnicalguideNo10_REVF.pdf

- SRC-01-0796 ISO 10218-1:2025: https://www.iso.org/standard/73933.html
- SRC-01-0797 ISO 10218-2:2025: https://www.iso.org/standard/73934.html
- SRC-01-0798 ISO 13849-1:2023: https://www.iso.org/standard/73481.html


## 2026-12-09 56.187 标准状态与驱动停止子功能更新

- IEC 61800-5-2:2016+AMD1:2026 CSV官方目录列Edition 2.1，发布日期2026-10-30。官方修订摘要显示全篇将“safety function”统一更新为“safety sub-function”，并调整监控子功能/输出功能分类。此处只记录公开修订摘要；具体条文仍以受控标准全文为准。
- IEC 60204-1:2016+AMD1:2021 CSV官方目录列Edition 6.1，发布日期2021-09-15。
- ISO 13850:2015官方页面仍标记Published/Edition 3，最近review/confirmation日期为2020，当前生命周期阶段90.92 “To be revised”；尚无已发布替代版。
- 新增SRC-01-0998：SEW-EURODRIVE MOVITRAC advanced官方安全子功能在线文档（Edition 08/2025），提供SS1-t/SS1-r、SS2-t/SS2-r、SOS与SLS产品示例。该产品文档明确时间控制SS1-t/SS2-t阶段不监控实际减速斜坡；其他厂商产品不可据此类推。
- 56.187将驱动层功能统一称安全相关驱动子功能；FSoE仅作为黑通道原则的协议实例；整机SRS、风险评估、PL/SIL及机械停止性能仍须独立验证。
