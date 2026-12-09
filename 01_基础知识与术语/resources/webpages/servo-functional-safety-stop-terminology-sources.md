# 机器人伺服安全停止子功能、黑通道与机器停止类别来源摘要（56.187）

- 日期：2026-12-09
- 审查范围：RBS-TERM-1398～1407
- 新增来源：SRC-01-0998
- 复用来源：SRC-01-0789～0795、0798、0814、0839

## SRC-01-0790 — IEC 61800-5-2:2016+AMD1:2026 CSV

IEC官方目录：https://webstore.iec.ch/en/publication/117563  
合并版：Edition 2.1；发布日期：2026-10-30；访问：2026-12-09。

IEC官方目录确认该版针对安全相关可调速电力驱动系统PDS(SR)的设计、开发、集成和验证。公开修订摘要说明将“safety function”统一改为“safety sub-function”，并调整监控子功能/输出功能分类。此处只依据官方目录和公开变更摘要，不外推完整条文细节；具体功能定义、约束和验证方法应以受控标准全文与目标驱动器安全手册为准。

## SRC-01-0998 — SEW-EURODRIVE MOVITRAC advanced（Edition 08/2025）

官方文档索引：https://download.sew-eurodrive.com/download/html/33088977/en-EN/4014183898758355003147.html  
SS1-t：https://download.sew-eurodrive.com/download/html/33088977/en-EN/4305895412358355019147.html  
SS1-r：https://download.sew-eurodrive.com/download/html/33088977/en-EN/4305902477958355044491.html  
SS2-t：https://download.sew-eurodrive.com/download/html/33088977/en-EN/4305941671558355084299.html  
SS2-r：https://download.sew-eurodrive.com/download/html/33088977/en-EN/4305938701958355079819.html  
SOS：https://download.sew-eurodrive.com/download/html/33088977/en-EN/4305932391558355070859.html  
SLS：https://download.sew-eurodrive.com/download/html/33088977/en-EN/4305905831558355048971.html  
访问：2026-12-09。

产品文档分别说明SS1-t、SS1-r、SS2-t、SS2-r、SOS和SLS：
- SS1-t：用安全相关时间条件切换到STO；该MOVITRAC实现不监控实际减速斜坡/是否停稳。
- SS1-r：监控减速斜坡/速度条件；发生规定偏差或达到停止条件时执行配置的安全反应。
- SS2-t：以时间条件完成减速后进入SOS；该产品实现的时间阶段不监控实际减速斜坡。
- SS2-r：监控减速斜坡并在达到停止条件后转SOS。
- SOS：监测位置偏差；该产品实例在越过窗口时触发STO故障反应。
- SLS：安全监控速度上限；超限后触发配置故障反应，文档举例为SS1。

这是特定产品及版次的实现证据，不能推广为所有厂商的固定变体、超时、制动器、编码器、安全反应或认证范围。

## SRC-01-0795 — ABB Technical Guide No.10, Functional Safety

官方PDF：https://library.e.abb.com/public/acd23f92341a4d50bf3500a245494af8/EN_TechnicalguideNo10_REVF.pdf  
Rev.F；访问：2026-12-09。

作为STO、SS1-t、SS1-r、SS2、SOS、SLS等功能的工程解释交叉参考。属于厂商技术指南，不替代现行IEC标准或目标驱动器安全手册。

## SRC-01-0789 / 0791 — ETG FSoE与IEC 61784-3

ETG FSoE：https://www.ethercat.org/en/safety.html  
IEC 61784-3:2021+AMD1:2024 CSV：https://webstore.iec.ch/en/publication/92494  
ETG安全实施指南：https://www.ethercat.org/download/documents/ETG2200_V3i1i1_G_R_SlaveImplementationGuide.pdf

FSoE（FailSafe over EtherCAT）是采用black-channel approach的安全通信协议实例。底层传输介质和常规网络设备不承担安全完整性，端到端安全协议由安全端点负责。FSoE并不是“black channel”的缩写或同义词；共享EtherCAT介质不意味着普通PDO自动成为安全数据。黑通道原则也不等于加密或OT网络安全控制。

## SRC-01-0793 — IEC 60204-1:2016+AMD1:2021 CSV

IEC官方目录：https://webstore.iec.ch/en/publication/71256  
Edition 6.1；发布日期：2021-09-15；访问：2026-12-09。

用于机器电气设备总体要求、停止类别0/1/2、PDS和急停边界。Stop Category不是ISO 13849-1架构类别，也不是PL/SIL等级。

## SRC-01-0794 — ISO 13850:2015 Emergency Stop

ISO官方目录：https://www.iso.org/standard/59970.html  
Edition 3；2015-11发布；访问：2026-12-09。

截至访问日仍标记Published，页面列出最近review/confirmation为2020；当前生命周期阶段90.92 “To be revised”。此状态不等于替代标准已发布。用于标准版本/状态与急停范围追溯；具体复位/重启条款应核对合法取得的受控标准文本。

## SRC-01-0792 / 0798 / 0814 — 机器级安全及防护距离语境

- IEC 62061:2021+AMD1:2024+AMD2:2026 CSV：https://webstore.iec.ch/en/publication/112847。用于机器安全相关控制系统设计、集成和验证。
- ISO 13849-1:2023：https://www.iso.org/standard/73481.html。用于安全相关控制系统/安全功能PL方法。
- ISO 13855:2024：https://www.iso.org/standard/80590.html。用于按人体接近方向确定防护装置位置/尺寸；需结合适用风险、实际测量边界与停止性能资料。

## 来源边界总结

- 标准官方目录用于核对版次、日期、状态及公开摘要；受版权保护的全文不复制到仓库。
- ABB、SEW资料只代表其对应产品/文档版次，不泛化为行业统一实现。
- FSoE协议能力不自动赋予任意设备或机器人整机某一SIL/PL。
- 实际应用须取得具体驱动器安全手册、证书/声明、参数记录、机器SRS、风险评估及安全验证证据。
