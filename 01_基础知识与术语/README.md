# 01 基础知识与术语

## 章节目标

系统整理“基础知识与术语”相关知识，建立其与机器人类别、伺服技术栈、工程选型和验证活动之间的联系。

## 任务清单

| 编号 | 小章节 | 状态 |
|---|---|---|
| [01.01](01.01_基本概念与定义.md) | 基本概念与定义 | 进行中 |
| [01.02](01.02_伺服系统发展历史及技术路线.md) | 伺服系统发展历史及技术路线 | 未完成 |
| [01.03](01.03_伺服系统基本组成与工作原理.md) | 伺服系统基本组成与工作原理 | 未完成 |
| [01.04](01.04_工作模式与控制模式.md) | 工作模式与控制模式 | 未完成 |
| [01.05](01.05_伺服性能指标、单位及定义.md) | 伺服性能指标、单位及定义 | 未完成 |
| [01.06](01.06_专业术语和缩写.md) | 专业术语和缩写 | 未完成 |

## 文档与资料规则

- 每个小章节独立成文，按编号命名。
- 参数必须注明单位、工况、来源和版本。
- 区分理论、厂商声明、仿真、SIL、HIL 和实物验证。
- 所有本章节实际引用/使用的资料归档在本目录 resources/，并登记于 resources/sources.md。
- 章节 README 的任务状态是导航镜像，根目录 Taskplan.md 是全局状态权威源。
## 当前研究进度
- 2026-12-14 最新内部研究游标推进至56.335：验证 POSIX default ACL 只在文件创建时继承，外部 staging 移入接收目录不自动合并目标 default ACL；chmod 可改变 ACL mask 和命名用户有效权限。仅独立 Linux/POSIX 测试模型，01.01仍进行中，01.02未启动。
- 2026-12-14 最新内部研究游标推进至56.334：验证原子替换后目标继承 staging inode 的 UID/GID/mode；setgid 接收目录不会自动改写移入文件的 group；特权跨 UID 演练确认发布后服务身份可能失去读取权限。仅独立 POSIX 测试模型，01.01仍进行中，01.02未启动。
- 2026-12-14 最新内部研究游标推进至56.333：以线程同步验证进程级 umask 竞争；其他线程创建文件会受到临时 umask 影响，显式请求 mode 0600 的私有 staging 创建不被放宽。仅 POSIX 测试侧模型，01.01仍进行中，01.02未启动。
- 2026-12-14 最新内部研究游标推进至56.332：新增 staging 权限快照过期与 mode 竞态测试，确认 fd fchmod 可修复此前已发生的 mode 放宽，但最后复核至 replace 之间仍存在 TOCTOU 窗口。仅独立 POSIX 测试侧模型，不代表生产接收端已加固；01.01仍进行中，01.02未启动。

- 01.01 正文内部研究游标：56.331「checkpoint接收端发布文件权限、umask与目录访问边界验证」；新增 POSIX 专项测试并接入 FRACAS，验证 staging mode、umask 与父目录 write/execute 权限语义。该研究仅描述测试侧发布模型，不代表生产接收服务已增加权限加固；01.01整体仍进行中，01.02尚未启动。该编号为章节内部追加研究进度，不改变V1.0二级任务编号。
- 全局术语索引：`resources/datasets/robot-servo-terminology.csv`，当前1,413条记录、14列，term_id唯一连续；历史映射状态63条、活动词条1,350条。仅RBS-TERM-1165、1181两个既有历史映射仍为空source_id，其他来源均可解析。
- 本轮残差诊断直接资料：SRC-01-0088、SRC-01-0702、SRC-01-0703；摘要及2026-12-09出版记录复核位于`resources/webpages/servo-current-feedback-fault-diagnostics.md`。
- 术语治理：2026-12-06 第一批13项、第二批8项、第三批11项、第四批8项、第五批8项共48项完成初审；第五批记录位于 `resources/term-audits/2026-12-06-core-terms-batch-05.md`。本批复核广义坐标、驱动输入、任务空间/关节空间、雅可比、非完整约束、串联弹性执行器和驱动冗余。48项初审完成；已完成首轮跨批次状态一致性检查，报告位于 `resources/term-audits/2026-12-06-core-terms-cross-batch-status-audit.md`。已于56.183完成核心48项定义适用范围/别名/来源质量深度复核；全局语义治理仍在继续，01.01尚未达到章节验收条件。
- 01.01 仍为进行中；01.02 尚未开始。

- 2026-12-10 内部研究游标推进至56.237并完成双平台CI验收（Run #238：macOS job 149289994733、Linux validate job 149290115662均success）；随后开始56.238：将父目录F_FULLFSYNC ENOTSUP故障覆盖到正式CLI子进程退出与结果重发布恢复路径。初版测试提交7cac3a8747a418a4d3204b358e4dbf415e4290a5在Run #239/#240暴露断言错误：checkpoint磁盘文件为COMPLETED，而加载函数返回的内存对象状态为IN_PROGRESS。修正提交2890cf93ab73db6aa3a11b67dfdfa5981085e0d5改为断言内存IN_PROGRESS并验证磁盘字节不变。Run #241 Linux validate已success，checkpoint专项58/58通过、新增CLI恢复测试ok及后续smoke/schema/resume检查成功；macOS首次job 149298987054 cancelled，无runner/steps/logs，随后单独重跑的新job 149311452997进入queued，56.238尚未完成双平台验收。
- 2026-12-09推进56.175～56.182：Linux host、CSI、node mount和四层关联输入可封装为离线证据包，并可通过包外DSSE Ed25519签名和独立信任策略进行真实性验证；CI #239通过：50组测试602/602，其中签名认证专题16/16。未做真实目标节点、TSA、Sigstore或WORM现场验证。未做真实目标节点或WORM现场验证，软件CI与现场验证不能相互替代。

- 2026-12-06 全局术语治理首轮盘点：首次统计中文首选词碰撞候选82组/178条、英文首选词碰撞候选71组、缺少来源ID 34条；详见 `resources/term-audits/2026-12-06-global-terminology-collision-inventory.md`。随后完成SBOM组治理，3条历史ID映射至0512并保留旧记录；排除历史映射后，当前活动术语中文重复组81、英文重复组70（大小写敏感）。

- 2026-12-06 完成“周期抖动”碰撞组4条记录的语义复核，区分周期长度抖动、周期事件时间偏差、释放/唤醒延迟、DC偏差及端到端延迟；未改CSV，处置建议见 `resources/term-audits/2026-12-06-cycle-jitter-collision-semantic-review.md`。

- 2026-12-06 SBOM术语组已完成归一：0512保留为唯一活动主条目，0599/0609/0683保留历史ID并映射至0512；0720～0739仍作为细分术语簇。详见 `resources/term-audits/2026-12-06-sbom-collision-semantic-review.md`。

- SBOM术语治理已落盘：RBS-TERM-0512为唯一首选条目，0599/0609/0683作为历史ID映射保留；关联迁移和旧来源追溯见 `resources/datasets/terminology-id-mapping.csv` 及 `resources/term-audits/2026-12-06-sbom-collision-semantic-review.md`。

- 2026-12-06 分布式时钟、参考时钟及同步过程术语组已完成归一：0148为DC体系主条目，0957为参考时钟主条目，0261为独立同步过程条目；0285/0956映射至0148，1036映射至0957。历史映射台账累计6条。当前活动术语1199条，中文首选词重复组79、英文重复组69（大小写敏感）。专项审查见 `resources/term-audits/2026-12-06-distributed-clocks-collision-semantic-review.md` 和 `resources/term-audits/2026-12-06-reference-clock-and-dc-synchronization-semantic-review.md`。
- 01.01仍进行中，内部研究游标为56.182；尚未进入01.02。

- 参考时钟资料摘要：`resources/webpages/ethercat-reference-clock-selection-and-dc-sync-process.md`，涵盖Reference Clock选举、DC System Time与UTC/主机时钟边界，以及传播延迟、偏移和漂移补偿过程。

- 2026-12-06 伺服驱动器重复组已归一：0016保留唯一活动主条目，0082保留历史ID并映射至0016；明确与驱动器、伺服控制器、伺服系统和IEC BDM/CDM/PDS系统边界的差异。历史映射台账累计7条。当前活动记录1198条，中文重复组78、英文重复组68（大小写敏感）。详见 `resources/term-audits/2026-12-06-servo-drive-collision-semantic-review.md`。
- 新增IEC 61800-5-1:2022（含2025-12 COR2）本地范围摘要：`resources/webpages/iec-61800-5-1-2022-pds-and-drive-module-boundaries.md`，并登记来源SRC-01-0541。

- 2026-12-06 驱动器运行模式重复组已归一：0087保留活动主条目，0271保留历史ID并映射至0087；与模式显示对象0270、类别术语0088/0089及具体模式0263～0269分层。历史映射累计8条；活动术语1197条，中文重复组77、英文重复组68（大小写敏感）。新增报告及TI AM263PX SDK 2026资料摘要见 `resources/term-audits/2026-12-06-drive-mode-of-operation-collision-semantic-review.md` 与 `resources/webpages/ti-am263px-cia402-example-2026-sdk.md`。

- CiA 402版次边界已补充：V5.0.0官方目录状态及2025-12启动后续修订的说明见 `resources/webpages/cia-402-version-status-2026-12.md`（SRC-01-0543）。

- 2026-12-06 周期时序术语组完成治理：0149统一为“周期长度偏差 / Cycle-period deviation”，明确J_k=(t_k−t_{k−1})−T；0260独立改为“周期事件时刻偏差 / Periodic-event timing deviation”，明确E_k相对独立参考网格；0948、1026保留历史ID映射到0149。历史映射累计10条，活动术语1195条。详细报告：resources/term-audits/2026-12-06-cycle-jitter-collision-semantic-review.md；ITU与Microchip时序术语摘要：resources/webpages/timing-jitter-and-time-error-terminology.md。

- 2026-12-06 释放抖动术语组完成治理：1112保留为“任务释放抖动 / Task release jitter”，定义job实际release/READY时刻相对预期release时刻的偏差；1027保留历史ID并映射至1112；0292独立更名为“计划释放至首次执行延迟”，明确总延迟包含release偏差和READY后调度等待。历史映射累计11条，活动术语1194条；当前活动首选词重复组统计（去除首尾空格，英文大小写敏感）：中文75组、英文66组。详情见 `resources/term-audits/2026-12-06-release-jitter-collision-semantic-review.md`；新增资料摘要 `resources/webpages/task-release-jitter-and-release-to-run-latency.md`。

- 2026-12-06 CPU亲和性术语组完成治理：0964保留为CPU affinity活动主条目，定义限定为任务/线程可运行CPU集合；1032、1126保留历史ID并映射至0964。1032原定义混淆线程CPU affinity与IRQ affinity，后者独立保留在1136；CPU isolation 1127、cpuset/CPU partition 1132亦不与线程亲和性合并。历史映射累计13条，活动术语1192条；当前活动首选词重复组统计（去除首尾空格，英文大小写敏感）：中文74组、英文65组。详细报告见 resources/term-audits/2026-12-06-cpu-affinity-collision-semantic-review.md，来源摘要见 resources/webpages/linux-thread-cpu-affinity-vs-irq-affinity-cpu-isolation.md。

## 2026-12-06 CPU隔离术语治理

- 完成RBS-TERM-1033/1127的语义碰撞审查：1127保留为唯一活动CPU Isolation主条目，1033保留历史ID并映射至1127。1127定义为Linux多层系统级干扰治理；1131隔离调度域、1132 CPU Partition、1128 Housekeeping CPU、1136 IRQ affinity和0964 CPU affinity均保持独立。
- 复核并更新SRC-01-0509至Linux Kernel当前CPU Isolation文档；新增SRC-01-0551（cgroup v2 cpuset）和SRC-01-0552（Housekeeping）。来源摘要：`resources/webpages/linux-cpu-isolation-cpuset.md`；专项报告：`resources/term-audits/2026-12-06-cpu-isolation-collision-semantic-review.md`。
- 历史映射累计14条，活动术语1,191条；中文首选词重复组73组、英文重复组64组（英文大小写敏感）。CSV 1,205条/14列、ID唯一连续，source_id及related_terms目标均可解析。
- 本轮未执行实际控制器CPU隔离或IRQ迁移A/B测试；01.01研究游标仍为56.101，未进入01.02。

## 2026-12-06 PDO / SDO / SyncManager术语治理

- 完成8组重复术语治理：OD 0272保留、1006映射；PDO 0274保留、0970/1009映射；RxPDO 0971保留、1011映射；TxPDO 0972保留、1012映射；SDO 0273保留、0976/1010映射；SyncManager 0283保留、0973映射；FMMU 0284保留、0974映射；CoE 0975保留、1018映射。
- 相关但不同的PDO Mapping 0275、PDO Assignment 0276、PDO通信参数1013、PDO映射参数1014、SDO传输变体1015～1017、Mailbox 0982和Domain过程映像1019均独立保留。
- 新增来源SRC-01-0553～0555，细化SRC-01-0481；更新CiA PDO/SDO、Beckhoff SM/PDO Assignment、IgH 1.6 PDO/SDO API资源摘要。专项报告：`resources/term-audits/2026-12-06-pdo-sdo-syncmanager-collision-semantic-review.md`。
- 历史映射累计24条，活动术语1,181条；活动首选词重复组中文67组、英文64组（英文大小写敏感）。CSV 1,205条/14列、ID唯一连续，source_id及related_terms均可解析。
- 01.01研究游标仍为56.101，不进入01.02；本轮未进行实机PDO动态重映射或HIL性能测试。

## 2026-12-06 Controlword / Statusword术语治理

- 完成RBS-TERM-0093/1056（Controlword）与0094/1057（Statusword）两组同义重复审查：0093、0094保留活动主条目，1056→0093、1057→0094保留历史ID映射。
- Controlword 0x6040定义为主站写入的控制/状态转换请求；Statusword 0x6041定义为驱动器回报的FSA状态及附加标志。二者互补但不可合并；FSA、EtherCAT ESM、0x6060/0x6061运行模式和实际值对象保持分层。
- TI AM263PX SDK 2026与Beckhoff AX8xxx/EL72x1资料显示若干bit的产品定义差异，具体位表必须按型号/固件/版次核对。已更新正文46.7，新增SRC-01-0556/0557及对应网页摘要。
- 历史ID映射累计26条，活动术语1,179条；中文首选词重复组65组、英文重复组62组（英文大小写敏感）。专项报告：resources/term-audits/2026-12-06-controlword-statusword-collision-semantic-review.md。
- 本轮未进行实物驱动器对象读写、状态机验证或HIL/实机测试；01.01研究游标56.101保持不变。

## 2026-12-06 设定值、驱动目标值、实际值与新鲜度治理

- 0020继续作为控制环参考输入“设定值 / Setpoint”；0091更名为“驱动目标值 / Drive target value”，定义为主站/控制器接口提交给驱动器的目标对象。两者保留不同ID，不再把Target value/command value与Setpoint当作无条件同义词。
- 0092实际值明示可来自传感器测量、编码器解算、驱动器观测或模型换算；1098目标值回显必须标明内部监视节点，不能替代实际反馈。
- 0297命令年龄按t_observe - t_generate定义并注明时间域、命令ID和消费测点；与0296端到端延迟分层。
- 0628通用Data Freshness保留；1025更名Feedback Data Freshness；0978保留为周期过程数据新鲜度；1165映射到0628。新增来源SRC-01-0558～0560和对应网页摘要。
- 专项报告：resources/term-audits/2026-12-06-setpoint-target-actual-freshness-command-age-semantic-review.md。本轮未做实物反馈冻结/丢帧、命令延迟、PDO无效标志或HIL测试；01.01研究游标56.101不变。
- 当前统计：术语总计1,205条，历史映射27条，活动术语1,178条；活动首选词重复组中文63组、英文60组（英文大小写敏感）。source_id与related_terms引用缺失均为0。


## 2026-12-06 剩余使用寿命（RUL）术语治理

- 将 RBS-TERM-0420 保留为唯一活动首选条目；RBS-TERM-0171、0376 保留原始 ID、定义、scope 与来源元数据，标记为“历史映射（非首选条目）”，分别映射到 0420。
- 统一 RUL 定义为条件于预测起点的剩余时间/暴露量；时间型采用 \(RUL(t_p)=T_{EOL}(t_p)-t_p\)。明确当前健康状态、未来任务/载荷、失效终止阈值和退化模型的条件依赖；维护阈值、功能失效阈值及整机任务终点不可混淆。
- 修正 0420 来源映射：SRC-01-0274（ISO 13381-1:2025）、0276（NIST退化数据阈值外推及限制）、0277（NASA RUL数学定义和不确定性传播）。移除错误归入该词条直接依据的 SRC-01-0278（Duane趋势图）；该来源保留登记并继续用于趋势分析。
- 迁移 0171 的出向关联 0169/0170/0172 和入向引用；迁移 0376 的出向关联 0363/0374/0375 和入向引用。所有活动关系统一指向 0420，旧行关联历史保留在映射台账。
- 新增专项报告 resources/term-audits/2026-12-06-rul-collision-semantic-review.md；更新术语 CSV、历史 ID 映射台账和正文 56.49.7。引用资料均已存在于本章 resources 并登记在 sources.md，本轮未新增来源条目。
- 数据验证：1,205 条/14 列，ID 唯一连续；历史映射 29 条、活动术语 1,176 条；活动中文首选词重复组 62 组，英文重复组 59 组（大小写敏感）；source_id 无效引用 0、related_terms 无效引用 0、活动行残留历史 ID 引用 0、映射目标缺失 0。
- 本轮为资料与文档治理，不是实物寿命试验、RUL模型性能验证、驱动器 HIL 或现场预测验收。01.01 继续进行中，研究游标 56.101 不变，不进入 01.02。
- 相关提交：报告统计修正、章节README、根Taskplan和当日日志见本日提交记录；术语 CSV 0cce48b807d9f5a056b931c5b321fa7696e6fc37；映射台账 057fb3c74e3070fdb35d1f4136612aae49695493；正文 1a992dba2f4df82bf21312a844e36a5e64ed84b3。


## 2026-12-06 电机参数与机械摩擦术语治理

- 完成六组重复词条治理：0931→0063（负载/电机惯量比）、0932→0056（转矩常数）、0933→0057（反电动势常数）、0934→0060（电气时间常数）、0935→0065（库仑摩擦）、0936→0064（粘性摩擦）。历史 ID 全部保留。
- 明确 Kt 与 Ke 是相关但不同的电磁常数；仅在统一电流/电压端口、相/线和峰值/RMS约定后才能换算。电气时间常数 \(L/R\) 仅为简化 RL 模型，不等同电流环带宽。
- 负载/电机惯量比按负载折算至电机轴后的惯量除以电机转子惯量定义；加入 MR-J5 与 SigmaWin+ 产品特定辨识来源。粘性摩擦与库仑摩擦分别保留；静摩擦/脱离摩擦另行区分。
- 新增来源 SRC-01-0561（Elhami & Brookfield, 1996）及摘要归档；全文受限，仅保留出版者元数据和摘要级技术信息。
- 专项报告：resources/term-audits/2026-12-06-motor-parameters-friction-collision-semantic-review.md。
- 术语统计：总计1,205条/14列；历史映射35条、活动术语1,170条；活动中文首选词重复组58、英文重复组53（英文大小写敏感）；source_id 与 related_terms 无效引用均0。
- 本轮不涉及电机台架实测、摩擦参数辨识实验、惯量比实机标定或HIL。01.01继续进行中，研究游标56.101不变。
- 相关提交：摩擦论文摘要 86d9145b31eb454836c8fa8aca582876358fb150；来源登记 cdd7248bf1138f37fa76d498f56344d8aa290bb0；术语 CSV 87f0ef0cf5582dd8d39eaa45db8e6ae4b6446cbe；映射台账 230c4f6e0cca388c1461fd3ad15aa925e61ae5c9；正文 e150acab4898962a7dbec7571ee18781b41b077f；专项报告 65332ed5a8c69d9f72fca117c2f350a9e94a71a1。

## 2026-12-06 测量不确定度术语治理

- 完成 RBS-TERM-0119/1203 同义重复审查：0119保留为活动主条目，1203保留旧ID并映射至0119；既有引用保持在0119。
- 0119直接定义来源采用JCGM 200:2012 VIM 2.26（SRC-01-0124）。Type A/Type B作为分量评定路径分类，不等同于随机/系统误差分类；测量不确定度与误差、准确度、重复性、分辨率、公差及统计置信区间分别处理。
- 纠正1203历史行的来源信息：SRC-01-0523实际为ISO/TR 13309:1995机器人性能测试设备/计量方法技术报告，不是ISO 9283标准；该来源仅保留为应用背景。新增SRC-01-0562（JCGM GUM 2026非线性测量模型修正案）及官方网页摘要。
- 新增专项报告 resources/term-audits/2026-12-06-measurement-uncertainty-collision-semantic-review.md；更新术语CSV、映射台账、sources.md、正文48.6/56.29.5/56.45.3和全局碰撞清单。
- 当前统计：1,205条/14列；历史映射36条、活动术语1,169条；活动中文首选词重复组57、英文重复组53（大小写敏感）；source_id和related_terms无效引用均0。01.01仍进行中，研究游标56.101不变。
- 本轮为标准来源和文档治理，不是实物机器人性能测试、传感器校准或测量不确定度预算实验。
- 全量来源登记核验中还规范了SRC-01-0226的Markdown标记，并补充IEC 61709:2017 Annex D任务剖面摘要；来源引用与related_terms无效项均为0。

## 2026-12-06 电角度术语治理

- RBS-TERM-0070 保留为唯一活动主条目；RBS-TERM-0105 保留历史 ID 并映射至 0070。统一定义明确极对数、机械角、电角、零位参考及电周期回绕。
- 迁移 0105 的出向关系至 0070；将 0103、0104、0106、0108 对 0105 的入向引用全部重定向到 0070。0106“换相偏置”保持为独立校准参数。
- maxon SRC-01-0032 直接支持每个电周期对应 (360°/p) 机械转角；HEIDENHAIN SRC-01-0052 和 Harmonic Drive SRC-01-0055 仅作为反馈/换相接口补充背景。
- 来源摘要：`resources/webpages/maxon-electrical-angle-pole-pair-and-commutation.md`；专项报告：`resources/term-audits/2026-12-06-electrical-angle-collision-semantic-review.md`。
- 术语CSV 1,205条/14列，历史映射37条，活动术语1,168条；活动中文重复组56、英文重复组52（英文大小写敏感）；source_id与related_terms无效引用均为0。
- 本轮未进行驱动器在线校准或实机/HIL测试；01.01保持进行中，研究游标56.101。

## 2026-12-06 导纳控制术语治理

- RBS-TERM-0027 保留为唯一活动主条目；RBS-TERM-0055 保留原始 ID 并映射至 0027。两条均描述外力/力矩经虚拟导纳动力学生成运动参考、由内层运动控制器执行的同一控制原理。
- 0055 的原出向关联 0025（力控制）、0026（阻抗控制）、0033（带宽）、0047（串联弹性执行器）并入 0027；未发现指向 0055 的入向 related_terms 引用。
- Keemink 等人 2018 年论文第3.1节明确采用 admittance control 作为 force-to-desired-motion 关系的通用名称，并记录文献命名变体。阻抗控制和导纳控制仍然是不同主概念。
- 论文详细分析以单自由度、单接口 LTI 系统为边界；具体多轴/非线性控制器须单独验证稳定性、无源性与接触性能。
- 更新术语CSV、历史映射台账、SRC-01-0018 来源登记与本地摘要；专项报告：`resources/term-audits/2026-12-06-admittance-control-collision-semantic-review.md`。
- CSV 1,205条/14列，历史映射38条，活动术语1,167条；活动中文/英文重复组55/51；source_id与related_terms无效引用均为0。

## 2026-12-06 PREEMPT_RT 术语治理

- 完成 RBS-TERM-0961/1031 同义重复审查：0961 保留为唯一活动主条目，1031 保留原始 ID、原定义、范围及来源元数据，标记为“历史映射（非首选条目）”并映射至 0961。
- 统一定义基于 Linux 内核官方文档，覆盖优先级继承锁、线程化中断和增加内核可抢占点的机制；明确入口代码、调度器和低层中断处理等仍有受限不可抢占路径，PREEMPT_RT 不等于 SCHED_FIFO，也不构成无条件硬实时保证。
- 0961 的活动定义来源为 SRC-01-0458/0459。SRC-01-0490 与 SRC-01-0458 URL 完全相同，已在 sources.md 中标记为重复来源登记，不作为独立证据计数；1031 原来源中其余 EtherCAT/PROFINET 资料只保留为历史背景元数据。
- 线程化中断 1129、CPU亲和性 0964、CPU隔离 1127 继续作为不同概念保留。0961/1031 原 related_terms 均为空，全库没有入向引用，故本轮无关联迁移。
- 专项报告：`resources/term-audits/2026-12-06-preempt-rt-collision-semantic-review.md`；官方来源摘要：`resources/webpages/linux-preempt-rt-scheduling-timers.md`。
- 本轮为 Linux 内核官方公开文档核验和知识库术语治理，未在目标硬件执行实时延迟、deadline miss、EtherCAT HIL 或机器人实机验收。

## 2026-12-06 EtherCAT SYNC0 / SYNC1 术语治理

- 完成两组独立同义重复审查：RBS-TERM-1039→0959（SYNC0）、RBS-TERM-1040→0960（SYNC1）。0959和0960各自保留为活动主条目；两个事件信号绝不合并。旧ID、原定义、范围和来源元数据均保留，状态标记为历史映射。
- SYNC0定义为支持DC的ESC按DC时间和配置生成的基础同步事件/输出；SYNC1定义为第二路同步事件，其与SYNC0的关系依ESC实现。Beckhoff ESC Technology v2.5说明SYNC1是依赖SYNC0的派生SyncSignal，可设相对偏移，零值时反映SYNC0；该行为明确限定为Beckhoff实现，不推广为所有EtherCAT从站通则。
- 新增来源SRC-01-0563（Beckhoff ESC Technology v2.5，2025-07-28）和本地摘要；活动定义还引用ETG.2200 V3.2.3、IgH API及Beckhoff AX5000产品案例。原批次中Linux PREEMPT_RT与PROFINET IRT等来源仅保留在历史元数据，不作为SYNC直接定义证据。
- 两个旧词条原related_terms为空，全库未发现对1039/1040的入向引用；活动0959和0960建立双向related_terms关系，并分别关联DC（0148）、DC同步（0261）及同步相位偏移（0289）。
- 专项报告：`resources/term-audits/2026-12-06-sync0-sync1-collision-semantic-review.md`；新来源摘要：`resources/webpages/beckhoff-esc-sync0-sync1-generation.md`。
- 本轮为官方资料和知识库治理，未对ESC寄存器、SYNC输出波形、驱动器输入锁存/输出生效时间进行在线或HIL实测。
- 数据验证：术语CSV 1,205条/14列、ID唯一连续；历史映射台账累计41条、活动术语1,164条；活动中文/英文重复组52/48；source_id与related_terms无效引用均0；活动行引用历史ID1039/1040均0，映射目标缺失0。


## 2026-12-06 EtherCAT传播延迟补偿术语治理

- RBS-TERM-0958 保留为唯一活动主条目；RBS-TERM-1037 保留历史 ID 并映射至 0958。定义范围限定为 EtherCAT DC 参考时钟到各从站的拓扑路径传播延迟。
- 统一区分路径传播延迟、System Time Offset 和运行期 Drift compensation。Beckhoff ESC v2.5 的示例使用各端口本地接收时间戳、拓扑计算，并将单从站路径 delay 写入 0x0928:0x092B；不同未同步从站的原始时间戳不可直接相减。
- 复用既有 SRC-01-0563（同一份 Beckhoff ESC Technology v2.5 手册），补充 §9.1.1/§9.1.2 和传播延迟测量摘要；型号寄存器、环网测量和方向能力均需逐个 ESC 核对。
- 专项报告：resources/term-audits/2026-12-06-propagation-delay-compensation-collision-semantic-review.md；资料摘要：resources/webpages/beckhoff-esc-propagation-delay-measurement.md。
- 本轮仅完成官方资料核验、术语归一和文档治理；未执行 ESC 在线寄存器操作、传播延迟实测、HIL 或机器人实机测试。01.01继续进行中，研究游标56.101不变，不进入01.02。


## 2026-12-06 端到端延迟术语治理

- RBS-TERM-0296 保留为唯一活动主条目；RBS-TERM-1029 保留旧 ID 并映射至 0296。统一采用同一事件实例的源事件到对应目标事件时间差，明确事件ID/trace ID、起止事件、测点、方向和时钟域。
- 命令路径、反馈路径及明确事务定义的闭环往返路径分别测量；不将命令年龄、任务响应时间、周期抖动、DC时钟偏差等相邻指标混为端到端延迟。
- 新增 SRC-01-0564（Linux Kernel SO_TIMESTAMPING 测点）与 SRC-01-0565（ROS 2 tracing消息关联和callback测点），并建立资料摘要及专项报告。网卡时间戳不等于从站应用锁存/消费，ROS追踪不自动覆盖驱动固件内部事件。
- 专项报告：resources/term-audits/2026-12-06-end-to-end-latency-collision-semantic-review.md；资料摘要：resources/webpages/end-to-end-latency-trace-and-timestamping.md。
- 本轮仅完成公开资料核验、术语归一和测量方法文档；未在目标网卡设置SO_TIMESTAMPING、未进行真实伺服端到端延迟测量、HIL或机器人实机验收。01.01继续进行中，研究游标56.101不变，不进入01.02。


## 2026-12-06 响应时间术语治理

- RBS-TERM-0294保留为唯一活动“响应时间 / Response time”主条目；RBS-TERM-0950保留原ID及历史元数据，映射至0294。
- 响应时间起点统一为作业实际释放/到达并具备可调度资格；预定释放至实际释放偏差属于任务释放抖动（1112）。计划释放至完成可另作总时延报告，不与响应时间混称。
- 0294与0292、0293、0295、0296、1112保持不同测量边界。未发现活动related_terms对0950的入向引用。
- 专项报告：resources/term-audits/2026-12-06-response-time-collision-semantic-review.md；资料摘要：resources/webpages/real-time-task-response-time-release-to-completion.md。
- 本轮未进行实时任务trace采集、WCRT证明、EtherCAT HIL或机器人实机验收。01.01继续进行中，研究游标56.101不变，不进入01.02。


## 2026-12-06 WCET/WCRT边界与术语治理

- RBS-TERM-0300保留为唯一活动“最坏情况执行时间 / Worst-case execution time (WCET)”主条目；RBS-TERM-0885、0951、1034、1106保留原ID和历史元数据，映射至0300。
- WCET是声明的程序/任务、目标硬件、输入路径和分析假设下的执行时间安全上界；最大观测执行时间（1107）只是样本极值，pWCET是带统计超越概率的概率上界。WCRT（0294）是作业实际释放至完成的响应时间上界，需结合WCET及阻塞、抢占/中断、其他任务干扰和RTOS开销。
- 已复核WCET 2014论文集关于上下文无关WCET与interference analysis分层的论述；新增SRC-01-0567及资料摘要、专项审查报告。
- 0293执行时间、0294响应时间、1107最大观测执行时间、0300 WCET继续保持不同语义。未发现活动词条对四个旧WCET ID的入向引用。
- 本轮仅完成公开资料核验与术语治理，未对机器人伺服目标硬件执行静态WCET分析、覆盖性证明、pWCET估计、WCRT证明或HIL/实机验收。01.01继续进行中，研究游标56.101不变，不进入01.02。


## 实时任务集模型与可调度性分析（2026-12-06）

- 新增56.102，覆盖周期/sporadic任务模型、C/T/D/J/B参数、RM充分利用率界、单核固定优先级RTA固定点迭代、EDF、Linux SCHED_DEADLINE/GEDF/CBS、多核干扰和机器人伺服任务建模。
- 新增SRC-01-0568（Liu & Layland 1973，JACM）和SRC-01-0569（Linux kernel SCHED_DEADLINE官方文档）及本地摘要；复用SRC-01-0566固定优先级响应时间分析论文、SRC-01-0559 ros2_control架构资料和SRC-01-0567 WCET/干扰分析资料。
- 明确经典RM利用率界与EDF U≤1结论只在对应理想单处理器模型下成立；固定优先级RTA递推需声明完全抢占、任务到达、阻塞和干扰模型。单核结论不推广到多核，内核SCHED_DEADLINE准入不等于伺服端到端实时性证明。
- 更新术语RBS-TERM-1113～1117、1125的来源、定义/范围、关系和状态；不新增或删除术语ID，不改变V1.0任务基线。
- 本轮仅完成公开论文/内核文档核验和分析方法整理；未对目标机器人平台采集完整任务参数、执行静态WCET/RTA、部署SCHED_DEADLINE、注入deadline miss、进行HIL或实机验收。01.01继续进行中，研究游标更新为56.102，不进入01.02。


## 26. 优先级反转、PI与PCP语义治理（2026-12-06）

- RBS-TERM-0963与RBS-TERM-1120中英文名称相同，定义均为高优先级任务因低优先级owner持锁而间接等待，判定同义重复；保留较早0963为唯一活动主条目，1120保留原ID和原始元数据，历史映射1120→0963。
- 更新RBS-TERM-1130优先级继承，明确owner有效优先级、最高优先级waiter、PI chain传递、unlock/超时/撤销后的优先级重算与恢复。
- 新增RBS-TERM-1206优先级天花板协议，明确POSIX PTHREAD_PRIO_PROTECT与经典PCP、ICPP、SRP的术语边界。
- 新增SRC-01-0570 Linux RT-mutex官方实现文档、SRC-01-0571 POSIX mutex protocol接口及实现手册；新增本地摘要和专项审查报告。
- 明确PREEMPT_RT内核锁PI能力不等于用户态所有pthread/std::mutex自动具备PI；默认PTHREAD_PRIO_NONE不因实时内核自动升级。目标系统必须检查protocol配置返回码和实际实现支持。
- 本轮仅完成公开文档研究与术语治理；未在目标机器人平台执行NONE/PI/PROTECT对照、PI chain/优先级恢复trace、锁持有时间上界测量、HIL或实机验收。01.01继续进行中，研究游标更新为56.103，不进入01.02，V1.0基线不变。


## 27. 共享资源阻塞界与经典PCP定理（2026-12-06）

- 新增56.104，补充共享资源模型、临界区最长执行时间、RTA阻塞项B_i、Basic PIP与经典PCP阻塞差异、嵌套锁、多核边界和机器人伺服资源清单。
- 新增SRC-01-0572：Sha、Rajkumar、Lehoczky 1990年IEEE Transactions on Computers论文，正式区分Basic PIP与经典PCP。只有在论文定义的单处理器固定优先级资源模型及完整天花板准入规则下，才可引用PCP“最多一个低优先级临界区”阻塞界及死锁预防性质。
- 明确Basic PIP可能出现多个资源/临界区阻塞；不能把经典PCP单临界区阻塞界用于Basic PIP、POSIX PTHREAD_PRIO_PROTECT或多核系统。
- 更新RBS-TERM-0963、1130、1206的来源映射，新增RBS-TERM-1207“基本优先级继承协议”，保留原有术语ID并追加新ID。
- 本轮为公开论文研究和模型整理；未在目标机器人平台测量临界区WCET/阻塞上界，未执行PI/PCP对照、HIL或实机验收。研究游标56.104，01.01继续，不进入01.02。


## 2026-12-06 无锁数据交换与并发同步机制
- 新增56.105，覆盖lock-free/wait-free/obstruction-free、SPSC/MPSC/SPMC/MPMC、双/三缓冲、C++ atomic memory order、seqcount/seqlock、RCU、ABA与hazard pointer、缓存一致性及EtherCAT周期线程数据通道。
- 新增RBS-TERM-1208～1219共12条术语；未发现需要合并的同义重复，不新增历史映射。
- 新增SRC-01-0573～0578，资料摘要位于`resources/webpages/nonblocking-progress-and-cpp-atomics.md`与`resources/webpages/linux-seqlock-rcu-and-hazard-pointers.md`；专项审查位于`resources/term-audits/2026-12-06-lock-free-concurrency-semantic-review.md`。
- 明确lock-free不等于wait-free或deadline保证；C++普通payload不能直接套用Linux内核seqcount示例；RCU/hazard pointer等必须分析延迟回收与内存积压。
- 01.01继续进行中，研究游标更新为56.105；01.02尚未开始。


## 2026-12-06 多轴数据一致性与时间戳管理
- 新增56.106，覆盖多轴版本/时间/语义/事务一致性、周期计数器与boot epoch、EtherCAT DC与主机时钟域、数据年龄、轴间采样偏斜、命令批次/有效期、丢周期/过载策略、降级状态机和验证矩阵。
- 不新增术语ID，复用既有活动主条目：0141物理采样时刻、0144数据年龄、0145通道采样偏斜、0147时间戳、0148分布式时钟、0149周期长度偏差、0260周期事件时刻偏差、0288多轴同步、0290轴间反馈时间偏差、0295截止时间违约、0296端到端延迟、0978过程数据新鲜度等。
- 为0147、0148、0149、0260、0288、0290、0295、0296、0978补充SRC-01-0579～0583来源映射和边界备注；保留既有术语ID及历史映射。
- 新增EtherCAT DC、Linux时钟域和ROS 2实时性资料摘要；新增多轴时序一致性专项审查报告。
- 01.01继续进行中，研究游标更新为56.106；01.02尚未开始。


## 2026-12-06 反馈数据新鲜度与PDO有效性
- 新增56.107，覆盖EtherCAT WKC能力边界、SM/PDI watchdog、设备样本计数/源时间戳、冻结/重复/跳号/乱序检测、数据年龄不确定度、ROS 2/DDS QoS边界和多轴反馈质量状态机。
- 不新增术语ID；复用0144、0145、0147、0288、0295、0296、0978、1025、1079等活动条目，保留既有ID及历史映射。
- 新增SRC-01-0584～0587及两份网页摘要、专项审查报告，均归档至resources。
- 明确WKC正确不等于设备采样更新，SM/PDI watchdog监测对象不同，数值不变不等于样本冻结；缺少设备源采样证据时只能声明通信/PDO接收新鲜度。
- 本轮仅完成公开资料研究与文档治理；未执行目标ESC watchdog寄存器验证、真实采样冻结故障注入、HIL或机器人实机验收。01.01继续进行中，研究游标更新为56.107；01.02尚未开始。


## 2026-12-06 多轴反馈质量与安全控制关联设计
- 新增56.108，覆盖反馈质量/CiA 402状态正交关系、单轴/运动组/系统故障传播、应用故障分级、协调停止策略、STO/SS1/SS2/SOS/SBC边界、恢复状态机、重新同步与重新使能。
- 不新增术语ID；复用已有CiA 402、反馈质量、多轴同步、Quick Stop及功能安全术语。
- 新增SRC-01-0588～0591及两份网页资料摘要、专项审查报告，均归档至resources。
- 明确普通0x6040控制字命令不等于安全功能；STO不主动制动；Quick Stop Active不证明机械静止；通信恢复不等于允许运动恢复。
- 本轮仅完成公开资料研究与架构文档；未验证目标驱动器安全选件、FSoE、安全I/O、机械制动、整机停止性能或安全认证。01.01继续进行中，研究游标更新为56.108；01.02尚未开始。


## 2026-12-06 多轴伺服FTA、FMEA与诊断覆盖率资料
- `webpages/fta-fmea-and-fault-detection-metrics.md`：IEC 60812、IEC 61025、NASA FTA手册及NREL故障检测指标资料摘要（SRC-01-0592～0595）。
- `term-audits/2026-12-06-multiaxis-servo-fta-fmea-review.md`：多轴伺服FTA/FMEA数据质量、共因失效、诊断指标、安全DC边界和分层验证专项审查。


## 2026-12-06 多轴伺服故障树与诊断分析
- 新增56.109：FTA三个顶事件、跨层FMEA起始清单、共因/依赖失效审查、诊断指标及安全DC边界、故障码映射和分层故障注入验证矩阵。
- 新增SRC-01-0592～0595，归档于`resources/webpages/fta-fmea-and-fault-detection-metrics.md`；专项审查报告位于`resources/term-audits/2026-12-06-multiaxis-servo-fta-fmea-review.md`。
- 01.01研究游标更新为56.109；尚未进入01.02。所有FTA/FMEA内容为设计模板，尚未对目标机器人完成定量可靠性分析、安全DC计算、HIL或实机验证。


## 2026-12-06 机器人伺服可靠性与可维修性资料
- `webpages/servo-reliability-availability-maintainability.md`：IEC 60300、IEC 61709、IEC TR 63162、ISO 14224、NIST和NASA资料摘要（SRC-01-0596～0606）。
- `term-audits/2026-12-06-servo-reliability-availability-review.md`：单轴/多轴/整机可靠性、MTBF/MTTR/Ai/Ao、删失数据、维修策略和数据质量专项审查。
- `templates/servo-reliability-maintenance-event-template.csv`：设备、暴露量、故障事件、维修时间和证据字段模板。

- 对应研究游标：56.110。

## 2026-12-06 机器人伺服可靠性增长与寿命试验资料
- `webpages/servo-reliability-growth-demonstration-alt.md`：IEC 61014、IEC 62506、IEC 61124、IEC 60300-3-5、MIL-HDBK-189C、NIST和NASA资料摘要（SRC-01-0607～0615）。
- `term-audits/2026-12-06-servo-reliability-growth-alt-review.md`：增长试验、符合性演示、ALT、耐久/环境和生产筛选的目的、模型和有效性边界。
- `templates/servo-reliability-test-plan-template.csv`：样机、应力单元、任务剖面、数据采集、故障事件、修正措施、统计模型和验收结果字段模板。
- 对应研究游标：56.111。


## 2026-12-06 机器人伺服环境适应性与EMC资料
- `webpages/servo-environmental-and-emc-reliability.md`：IEC 60721/60068/60529/61800-3/61000-4/60204-1、ETG.1600和Beckhoff AX8000环境与EMC资料摘要（SRC-01-0616～0626）。
- `term-audits/2026-12-06-servo-environment-emc-review.md`：多轴伺服热/湿/振动/IP/EMC/接地布线设计和试验有效性专项审查。
- `templates/servo-environment-emc-test-plan-template.csv`：环境剖面、样机配置、试验参数、EtherCAT/驱动反馈监测和试验结论字段模板。
- 对应研究游标：56.112。


## 2026-12-06 机器人伺服电气设计与供电保护资料
- `webpages/servo-electrical-power-protection-and-dc-bus.md`：IEC 60204-1/61800-5-1/61439/60947/60364/61000及Delta ASDA-A3、Siemens SINAMICS公共DC母线资料摘要（SRC-01-0627～0637）。
- `term-audits/2026-12-06-servo-electrical-design-review.md`：多轴供电拓扑、短路/过载保护、DC母线预充/放电、再生制动、接地和电能质量专项审查。
- `templates/servo-electrical-bom-template.csv`：电气器件位号、型号、额定值、保护要求和选型依据。
- `templates/servo-electrical-cable-terminal-template.csv`：电缆起止点、端子、截面、屏蔽、PE、敷设及电压降校核字段。
- `templates/servo-electrical-verification-template.csv`：供电、PE/绝缘、保护器件、DC母线、制动、24V和电能质量验证记录。
- 对应研究游标：56.113。


## 2026-12-06 PWM伺服驱动器共模电压与轴承电流专题
- [56.114 PWM伺服驱动器共模电压、轴电压与轴承电流风险治理](01.01_补充研究_56.114_PWM共模电压与轴承电流风险治理.md)：定义、机理、电流路径、机器人关节风险、滤波/绝缘措施及验证矩阵。
- `webpages/servo-common-mode-bearing-current.md`：IEC TS 60034-25、Siemens、ABB与Danfoss官方资料摘要（SRC-01-0638～0642）。
- `term-audits/2026-12-06-common-mode-bearing-current-review.md`：新术语范围、证据和与既有差分接口共模电压术语的边界审查。
- `term-additions/RBS-TERM-1220-1228.md`：新增9条活动术语，已同步全局术语CSV。
- `templates/servo-bearing-current-risk-assessment-template.csv`：每轴驱动器/电机/电缆/轴承/接地/测量和整改风险记录字段。
- `diagrams/servo-common-mode-bearing-current-path.mmd`：自绘概念回路图，非原厂接线图。
- 对应研究游标：56.114。


## 2026-12-06 伺服电机绝缘与PWM电压反射专题
- [56.115 伺服电机绝缘系统、PWM电压反射、电缆传输线效应与绕组寿命](01.01_补充研究_56.115_电机绝缘及PWM电缆反射.md)：绕组绝缘层级、反射波计算、Type I/II、滤波和测试验证。
- `webpages/servo-motor-insulation-pwm-reflection.md`：IEC 60034-18-41/42、Siemens、Danfoss、ABB资料摘要（SRC-01-0643～0647）。
- `term-audits/2026-12-06-motor-insulation-reflected-wave-review.md`：术语、标准适用性和证据边界专项审查。
- `term-additions/RBS-TERM-1229-1240.md`：新增12条活动术语，已同步全局术语CSV。
- `templates/servo-motor-insulation-verification-template.csv`：每轴驱动器、电机、绝缘类别、电缆、滤波和电机端波形验证字段。
- `diagrams/servo-pwm-cable-reflection.mmd`：自绘PWM电缆反射与绕组绝缘路径概念图，非原厂电路图。
- 对应研究游标：56.115。


## 2026-12-06 伺服电机热设计与热保护专题

- [56.116 伺服电机热设计、损耗模型、温升计算与热保护系统](01.01_补充研究_56.116_电机热设计与热保护.md)：损耗账、热阻/热容/LPTN、绕组热点、温度传感器、I²t、零速保持、磁钢退磁、机器人关节热耦合和验证流程。
- resources/webpages/servo-motor-thermal-design-loss-and-protection.md：IEC 60034-1/2-1/6/11、IEC 60751、maxon/Kollmorgen/Harmonic Drive/Arnold制造商资料及PMSM热网络/磁体损耗综述摘要（SRC-01-0648～0661）。
- resources/term-audits/2026-12-06-servo-thermal-design-review.md：损耗、热节点、传感器、保护、标准适用性和证据层级专项审查。
- resources/term-additions/RBS-TERM-1241-1253.md：新增13条活动术语，已同步全局术语CSV；既有热时间常数、NTC/PTC/RTD和连续/峰值能力术语保留原ID并增补来源。
- resources/templates/servo-motor-thermal-model-parameters-template.csv：每轴热节点、热阻/热容、损耗、测量/拟合方法和证据来源字段。
- resources/templates/servo-motor-thermal-test-plan-template.csv：环境、安装、工作制、负载剖面、温度测点、稳定判据、降额/保护验收字段。
- resources/diagrams/servo-motor-multinode-thermal-network.mmd：自绘多节点热耦合概念图，非原厂结构图或定量热网络。
- 对应研究游标：56.116；01.01继续进行中，01.02尚未开始。


## 2026-12-06 伺服驱动器功率半导体热设计专题

- [56.117 伺服驱动器功率器件热设计、IGBT/MOSFET结温、开关损耗与散热系统](01.01_补充研究_56.117_驱动器功率器件热设计.md)：IGBT/二极管/MOSFET损耗、结温和瞬态热阻抗、Foster/Cauer、散热器/TIM、功率循环和热保护。
- resources/webpages/servo-drive-power-semiconductor-thermal-design.md：IEC 60747-8/-9、IEC 61800-5-1、Infineon/TI/Semikron Danfoss器件、热模型、装配和寿命公开资料摘要（SRC-01-0662～0674）。
- resources/term-audits/2026-12-06-servo-drive-power-thermal-review.md：器件损耗、温度参考点、热阻抗模型、TIM装配、功率循环和证据边界专项审查。
- resources/term-additions/RBS-TERM-1254-1268.md：新增15条活动术语，已同步全局CSV；复用既有热阻、热网络和热降额术语。
- resources/templates/servo-drive-power-stage-loss-and-thermal-model-template.csv：器件型号、PWM/门极条件、导通/开关能量、热路径、TIM和冷却边界。
- resources/templates/servo-drive-power-module-thermal-verification-template.csv：NTC/TSEP、结温估算、散热装配、风扇/泵故障、降额和保护验收。
- resources/diagrams/servo-drive-power-semiconductor-thermal-path.mmd：自绘功率芯片至冷却介质热路径概念图。
- 对应研究游标：56.117；01.01继续进行中，01.02尚未开始。


## 2026-12-06 伺服驱动器门极驱动、死区与短路保护专题

- [56.118 伺服驱动器门极驱动、死区控制、短路保护与功率器件安全工作区](01.01_补充研究_56.118_驱动器门极驱动与短路保护.md)：门极驱动架构、Qg/Miller平台、Rg、死区/互锁、DESAT/OCP、SCWT、软关断、SOA及STO边界。
- resources/webpages/servo-drive-gate-driver-deadtime-and-short-circuit-protection.md：Infineon、TI、Toshiba、Renesas官方门极驱动/短路保护资料和IEC 61800-5-2/-5-1、IEC 60204-1标准目录摘要（SRC-01-0675～0685）。
- resources/term-audits/2026-12-06-servo-drive-gate-driver-protection-review.md：门极术语、保护时间预算、死区与互锁、SOA分类、标准适用性和验证证据边界审查。
- resources/term-additions/RBS-TERM-1269-1285.md：新增17条活动术语；复用既有栅极驱动器和功率半导体SOA词条。
- resources/templates/servo-drive-gate-driver-selection-and-settings-template.csv：每轴/每桥臂器件和驱动器规格、门极偏置、Qg/Rg、源/灌电流、CMTI及保护能力登记。
- resources/templates/servo-drive-deadtime-characterization-template.csv：驱动时序、器件延迟、死区、续流时间、开关节点过冲和电流畸变实测。
- resources/templates/servo-drive-short-circuit-protection-verification-template.csv：DESAT/OCP阈值与总保护时序、SCWT、软关断、故障锁存和保护验证记录。
- resources/diagrams/servo-drive-gate-driver-and-fault-protection.mmd：自绘门极控制、保护、硬件封锁和功能安全边界图。
- 对应研究游标：56.118；01.01继续进行中，01.02尚未开始。


## 2026-12-06 伺服驱动器电流检测与硬件过流保护专题

- [56.119 伺服驱动器电流检测链、硬件过流保护、采样前端与故障诊断](01.01_补充研究_56.119_电流检测链与过流保护.md)：相内/低侧/DC-link拓扑、分流器/Kelvin、Hall/Fluxgate、PWM rejection、隔离AFE、比较器OCP、同步ADC、sample-to-update和传感器诊断。
- resources/webpages/servo-drive-current-sensing-and-protection.md：TI机器人电流检测、AMC3302/INA381、Infineon TLI4971、LEM Hall/LAH、ADI ADC采样时序公开资料摘要（SRC-01-0686～0695）。
- resources/term-audits/2026-12-06-servo-current-sensing-and-protection-review.md：测量位置、AFE误差、PWM共模、ADC时序、快速OCP独立性和术语边界审查。
- resources/term-additions/RBS-TERM-1286-1293.md：新增8条活动术语；复用并更新既有分流器、Hall传感器、电流检测放大器和ADC时间术语。
- resources/templates/servo-drive-current-sensor-and-afe-selection-template.csv：每轴拓扑、传感器、分流器、AFE/隔离、放大器和ADC规格登记。
- resources/templates/servo-drive-pwm-adc-current-sampling-timing-template.csv：PWM触发、孔径、转换、DMA/IRQ、控制计算、PWM latch和sample-to-update时序记录。
- resources/templates/servo-drive-hardware-overcurrent-protection-verification-template.csv：比较器门限、滤波、全链路响应、硬件trip独立性和故障注入验证。
- resources/diagrams/servo-drive-current-feedback-and-protection-chain.mmd：自绘相电流反馈、硬件OCP与软件诊断三链图。
- 对应研究游标：56.119；01.01继续进行中，01.02尚未开始。


## 2026-12-06 伺服驱动器隔离式Σ-Δ电流采样与Sinc滤波PWM同步专题

- [56.120 伺服驱动器隔离式Σ-Δ电流采样、Sinc数字滤波与PWM同步](01.01_补充研究_56.120_隔离式ΣΔ采样与Sinc滤波同步.md)：Σ-Δ位流、Sinc抽取、群延迟/建立时间、PWM冲激响应对齐、flushing Sinc、FPGA/RTL实现和SDFM Comparator Filter/OCP路径边界。
- resources/webpages/servo-drive-sigma-delta-sinc-synchronization.md：ADI Part 1/2、TI AMC1306x Rev. D、SBAA607A和C2000 F2838x SDFM API公开资料摘要（SRC-01-0696～0700）。
- resources/term-audits/2026-12-06-servo-sigma-delta-sinc-synchronization-review.md：位流/滤波时间语义、PWM对齐、SDFM比较器滤波和目标硬件验证边界审查。
- resources/term-additions/RBS-TERM-1294-1301.md：新增8条活动术语；同步到术语数据集并关联RBS-TERM-0146群延迟。
- resources/templates/servo-drive-sigma-delta-sinc-filter-and-pwm-sync-template.csv：调制器时钟、抽取参数、滤波群延迟/建立、PWM采样中心和实际滤波相位误差记录。
- resources/templates/servo-drive-sdfm-comparator-path-verification-template.csv：Comparator Filter门限、抽取、硬件Trip路由、CPU独立性及完整保护响应验证。
- resources/diagrams/servo-drive-sigma-delta-sinc-sampling-and-protection.mmd：Σ-Δ位流数据路径、PWM同步、FOC反馈与可选比较器/快速保护链概念图。
- 对应研究游标：56.120；01.01继续进行中，01.02尚未开始。


## 2026-12-06 电流反馈链故障模式、诊断覆盖与恢复策略（56.121）
- [56.121](01.01_补充研究_56.121_电流反馈故障诊断与恢复.md)：电流反馈链故障分类、诊断层级、FDI状态机、冗余容错边界、快速OCP分工和故障注入验证指标。
- resources/webpages/servo-current-feedback-fault-diagnostics.md：PMSM传感器故障诊断/容错论文与TI输入越界、开路诊断资料摘要（SRC-01-0701～0706）。
- resources/term-additions/RBS-TERM-1302-1309.md：新增8条活动术语并同步全局术语数据集。
- resources/templates/servo-current-feedback-fault-injection-matrix.csv：故障注入、检测延迟、隔离、重构误差、降级与恢复记录模板。
- resources/diagrams/servo-current-feedback-fault-diagnosis-and-recovery.mmd：电流反馈故障监测、FDI、容错/停机和重新使能流程图源。
- 研究游标：56.121；01.01继续进行中，01.02尚未开始。


## 2026-12-06 电流反馈故障注入与诊断验证（56.122）
- [56.122](01.01_补充研究_56.122_电流反馈故障注入与诊断验证.md)：故障数学模型、注入点映射、工况矩阵、事件级指标、诊断基线和MIL/SIL/PIL/HIL/台架/实机分级。
- resources/webpages/servo-current-feedback-fault-injection-validation.md：PMSM实验验证论文、多相PMSM故障诊断研究及MathWorks故障注入官方文档摘要（SRC-01-0707～0711）。
- resources/templates/servo-current-feedback-fault-injection-test-cases.csv：可追溯故障注入测试用例模板。
- resources/templates/servo-current-feedback-diagnostic-metrics.csv：Recall、FPR/FNR、FAR、检测延迟、隔离正确率、重构误差等指标定义。
- resources/diagrams/servo-current-feedback-fault-validation-pipeline.mmd：从MIL到实机的分级验证流程图源。
- 本轮无新增术语；复用RBS-TERM-1302～1309。未执行目标产品MIL/SIL/PIL/HIL/台架或实机试验。


## 2026-12-06 电流反馈故障诊断算法设计与实现（56.123）
- [56.123](01.01_补充研究_56.123_电流反馈故障诊断算法设计与实现.md)：Clarke/Park、三相物理约束、PMSM电流观察器、归一化残差、自适应阈值、故障隔离和容错准入。
- resources/webpages/servo-current-feedback-diagnostic-algorithms.md：鲁棒状态观察器、区间滑模观察器、滑模电流观察器和Luenberger容错实验资料摘要（SRC-01-0712～0715）。
- resources/algorithms/servo_current_feedback_diagnostics.py：Python离线算法参考原语；非生产固件、非完整PMSM观察器。
- resources/algorithms/test_servo_current_feedback_diagnostics.py：算法原语单元测试脚本。
- resources/term-additions/RBS-TERM-1310-1314.md：新增归一化残差、自适应诊断阈值、电流观察器估计值、故障隔离评分和观测创新量。
- 本轮未取得目标电机参数/驱动器电压模型/MCU固件接口，未完成目标参数整定、WCET、SIL/PIL/HIL或实机验证。
- 研究游标：56.123；01.01继续进行中，01.02尚未开始。

- resources/diagrams/servo-current-feedback-diagnostic-algorithm.mmd：电流反馈诊断算法的数据流、观察器残差、阈值确认、隔离与容错准入流程图源。


## 2026-12-06 PMSM电流观察器建模、离散化与实时实现（56.124）
- [56.124专题](01.01_补充研究_56.124_PMSM电流观察器建模离散化与实时实现.md)：dq/αβ模型、Luenberger/扰动/滑模观察器、Euler/Tustin/ZOH离散化、诊断独立性、参数不确定性和实时实现边界。
- [公开资料摘要](resources/webpages/pmsm-current-observer-modeling-discretization.md)：新增SRC-01-0717～0722六条来源。
- `resources/algorithms/pmsm_dq_current_observer.py`：二维dq模型系数构造、Euler/Tustin离散化和一步预测参考实现。
- `resources/algorithms/test_pmsm_dq_current_observer.py`：参考实现的单元测试。
- `resources/term-additions/RBS-TERM-1315-1319.md`：新增Luenberger观察器、扰动观察器、滑模观察器、零阶保持离散化、观察器独立性五条术语。
- 本轮未取得目标电机参数、PWM时序、逆变器误差模型和MCU目标；未进行目标增益整定、稳定性证明、WCET、SIL/PIL/HIL或实机测试。
- 研究游标：56.124；01.01继续进行中，01.02尚未开始。

- resources/diagrams/pmsm-current-observer-model-and-discretization.mmd：dq模型、PWM电压输入、离散化、预测残差和诊断独立性流程图源。


## 2026-12-06 PMSM滑模电流观察器设计与离散实现（56.125）
- [56.125专题](01.01_补充研究_56.125_PMSM滑模电流观察器设计稳定性与离散实现.md)：αβ电流模型、滑模面/到达条件、Sign/Sat/Tanh、边界层、等效注入、超螺旋、高阶滑模、离散采样和诊断残差独立性。
- [公开资料摘要](resources/webpages/pmsm-sliding-mode-current-observer-design.md)：新增SRC-01-0723～0727五条论文来源，覆盖故障/扰动解耦、区间SMO、故障重构和IPMSM电流诊断。
- [Python离线参考](resources/algorithms/pmsm_alpha_beta_sliding_current_observer.py)：简化αβ电流模型、预测残差、Sat注入校正；明确同采样残差在校正前计算。
- [单元测试](resources/algorithms/test_pmsm_alpha_beta_sliding_current_observer.py)：覆盖预测、校正前残差、注入限幅、偏置故障和输入检查。
- [流程图源](resources/diagrams/pmsm-sliding-current-observer-diagnostic-flow.mmd)：预测残差、滑模校正、诊断确认和容错准入数据流。
- [术语补充](resources/term-additions/RBS-TERM-1320-1325.md)：新增RBS-TERM-1320～1325六条活动术语，已同步全局CSV。
- 本轮未取得目标电机/驱动器参数和目标MCU/ADC/PWM配置；未完成严格离散稳定性证明、目标增益整定、WCET、SIL/PIL/HIL、台架或实机验证。
- 研究游标：56.125；01.01继续进行中，01.02尚未开始。


## 2026-12-06 PMSM滑模观察器离散稳定性、采样延迟与量化鲁棒性（56.126）
- [56.126专题](01.01_补充研究_56.126_PMSM滑模观察器离散稳定性采样延迟与量化鲁棒性.md)：准滑模、离散边界层局部稳定性、一步延迟增广模型、Schur/Jury条件、ADC量化、数据年龄和故障残差预算。
- [公开资料摘要](resources/webpages/pmsm-discrete-smo-sampling-delay-quantization.md)：新增SRC-01-0728～0733六条来源，区分离散PMSM电流控制与电流传感器故障诊断研究。
- [Python标量参考模型](resources/algorithms/discrete_smo_scalar_reference.py)：采样误差递推、Sat边界层、可选一步延迟、噪声与量化输入。
- [单元测试](resources/algorithms/test_discrete_smo_scalar_reference.py)：6项离线测试通过；不代表PMSM目标固件测试。
- [流程图源](resources/diagrams/discrete-smo-delay-quantization-validation.mmd)：采样、输入电压时间对齐、校正前残差、滑模更新与诊断判定。
- 未取得目标ADC/PWM/MCU时序、实际有效位数和扰动边界；未完成目标离散稳定性证明、定点实现、WCET、SIL/PIL/HIL、台架或实机验证。
- 研究游标：56.126；01.01继续进行中，01.02尚未开始。

## 2026-12-06 PMSM滑模观察器自适应增益、残差阈值与故障检测灵敏度（56.127）
- [56.127专题](01.01_补充研究_56.127_PMSM滑模观察器自适应增益残差阈值与故障检测灵敏度.md)：固定/自适应增益、有界投影和变化率、工况调度、健康残差统计、MAD/分位数、双侧阈值、阈值冻结、迟滞和最小可检测故障幅值。
- [公开资料摘要](resources/webpages/pmsm-adaptive-smo-gain-residual-threshold-diagnosis.md)：新增SRC-01-0734～0736，覆盖自适应SMO增益、PMSM自适应故障阈值和NIST稳健尺度统计；复用SRC-01-0717、0732/0724、0714/0733。
- [Python离线参考](resources/algorithms/adaptive_smo_diagnostic_reference.py)：有界自适应增益、MAD健康尺度、固定健康基线阈值和滞回诊断状态机。
- [单元测试](resources/algorithms/test_adaptive_smo_diagnostic_reference.py)：9项测试全部通过；仅验证合成标量逻辑。
- [合成残差流复现脚本](resources/algorithms/simulate_adaptive_smo_residual_stream.py)：随机种子127，复现TP=29、FP=0、FN=11、TN=260。
- [流程图源](resources/diagrams/adaptive-smo-residual-threshold-diagnostic.mmd)：观察器增益、预测残差、阈值冻结、故障确认与恢复数据流。
- [术语补充](resources/term-additions/RBS-TERM-1330-1335.md)：新增自适应滑模增益、增益投影、健康残差包络、MAD、阈值滞回和最小可检测故障幅值，已同步全局CSV。
- 合成残差流（随机种子127）样本级TP=29、FP=0、FN=11、TN=260，TPR=72.5%、FPR=0%；仅是指定合成数据与参数的演示结果。
- 未取得目标PMSM/ADC/AFE/PWM/MCU参数和健康残差数据；未完成目标稳定性证明、阈值标定、SIL/PIL/HIL、台架或实机验证。
- 研究游标：56.127；01.01继续进行中，01.02尚未开始。


## 2026-12-07 机器人伺服安全功能需求规格与PLr/SIL研究（56.137）

- [56.137专题](01.01_补充研究_56.137_机器人伺服安全功能需求规格与PLr_SIL分配及验证.md)：机器边界、风险评估、SRS字段、ISO 13849与IEC 62061路线区分、多轴安全组、定量分析、验证和确认闭环。
- `resources/webpages/servo-safety-requirements-plr-sil-validation.md`：ISO 12100、ISO 13849-1/-2、ISO/TR 13849-3:2026、IEC 62061、ISO 10218与IFA SISTEMA官方资料摘要（SRC-01-0799～0803及既有来源）。
- `resources/diagrams/servo-safety-function-lifecycle-flow.mmd`：从风险评估至SRS、PLr/SIL、设计验证、机器确认和变更管理的流程图源。
- `resources/templates/servo-safety-function-specification-template.csv`：安全功能需求规格字段模板；样例行仅为占位。
- `resources/templates/servo-safety-function-validation-traceability-template.csv`：安全功能验证/确认的配置、工况、响应时间、停止距离、证据和审批追溯模板。
- `resources/term-audits/2026-12-07-servo-safety-plr-sil-requirements-review.md`：复用既有安全/PLr/PFHd/DCavg/验证术语，不新增重复词条。
- 本轮未对具体机器人单元确定PLr/SIL、执行SISTEMA或Markov定量计算、开展故障注入/HIL/停止距离实测或安全认证。
- 对应研究游标：56.137；01.01继续进行中，01.02尚未开始。


## 2026-12-07 机器人伺服安全链架构分解与子系统故障模型（56.138）

- [56.138专题](01.01_补充研究_56.138_机器人伺服安全链架构分解与子系统故障模型.md)：输入/逻辑/安全通信/驱动安全/机械制动/诊断分解、子系统边界、接口合同、故障模型和CCF。
- `resources/webpages/servo-safety-subsystem-architecture-and-delta-a3-example.md`：ISO 13849/IEC 62061验证及架构边界回顾；Delta ASDA-A3两版官方英文用户手册STO证据摘要（SRC-01-0804～0805）。
- `resources/diagrams/servo-safety-subsystem-decomposition.mmd`：从SRS到输入、逻辑、安全通信、驱动安全、机械保持、诊断和验证证据的结构图。
- `resources/templates/servo-safety-subsystem-decomposition-template.csv`：每个安全子系统的边界、型号/认证、PL/SIL/PFH、任务时间、接口和证据字段。
- `resources/templates/servo-safety-interface-contract-template.csv`：子系统间信号、安全状态、故障行为、时序、配置和CCF接口合同。
- `resources/templates/servo-safety-failure-mode-analysis-template.csv`：失效模式、原因、局部/系统/危险影响、诊断、潜伏、CCF、故障排除和验证字段。
- 本轮未对任何具体机器人完成定量安全链计算或故障注入/HIL/实机验证；Delta产品数据仅按型号和手册发行版进行案例引用，不作采购/认证结论。
- 对应研究游标：56.138；01.01继续进行中，01.02尚未开始。


## 2026-12-07 多轴伺服安全功能 PFH 与 Markov 建模（56.139）

- [56.139专题](01.01_补充研究_56.139_多轴伺服安全功能PFH定量计算与Markov建模.md)：ISO 13849 / IEC 62061双路线边界、多轴安全链量化、CTMC状态转移、危险吸收态和验证要求。
- resources/webpages/servo-safety-pfh-markov-modeling.md：ISO/TR 13849-3:2026、IEC 61165:2006、IEC 61508-6:2010及2026预发布版的官方资料摘要。
- resources/diagrams/servo-safety-pfh-markov-workflow.mmd：SRS、子系统边界、标准路线选择、定量分析、系统组合及验证确认工作流。
- resources/templates/servo-safety-pfh-model-input-template.csv：安全功能/子系统、架构、λD、MTTFd、DCavg、β、测试周期、任务时间、证书和数据来源字段。
- resources/templates/servo-safety-pfh-chain-ledger-template.csv：共享与逐轴子系统的定量结果、组合规则、证据和重复计数检查台账。
- resources/templates/servo-safety-markov-transition-template.csv：CTMC状态、转移率、转移类别、诊断/CCF假设和验证证据。
- resources/tools/servo_safety_markov_ctmc.py及test_servo_safety_markov_ctmc.py：Python标准库CTMC均匀化演示器与7项单元测试。
- resources/datasets/servo-safety-markov-demo-results.json与servo-safety-markov-demo-sensitivity.csv：只包含合成模型的演示结果和β敏感性，不是产品数据。
- resources/term-audits/2026-12-07-servo-safety-pfh-markov-model-review.md：PFH/PFHd/MTTFd/DCavg/CCF等术语复用审查，不新增ID。
- 本轮没有目标设备数据，未完成PL/SIL、PFH/PFHd、SISTEMA、IEC 62061完整安全链计算或HIL/实机验证。
- 对应研究游标：56.139；01.01继续进行中，01.02尚未开始。


## 2026-12-07 多轴共享安全子系统与跨轴共因失效（56.140）

- [56.140专题](01.01_补充研究_56.140_多轴共享安全子系统跨轴共因失效与系统级安全功能组合建模.md)：共享安全逻辑、FSoE端点、黑通道、逐轴驱动安全、机械保持和组级SRS依赖边界。
- resources/webpages/servo-safety-shared-dependency-and-multiaxis-ccf.md：IEC 62061与ETG FSoE沿用SRC-01-0792/0789；新增ETG FAQ SRC-01-0810、DGUV/IFA SRC-01-0811，覆盖黑通道端点边界和CCF按子系统评估。
- resources/diagrams/servo-safety-shared-dependency-architecture.mmd：四轴组级安全功能共享资源/逐轴组件/黑通道/机械保持关系图。
- resources/diagrams/servo-safety-group-stop-fault-tree.mmd：组级停止顶层危险失效概念故障树。
- resources/templates/servo-safety-shared-dependency-ccf-review-template.csv：共享资源、共因类别、影响范围、措施与验证场景审查矩阵。
- resources/templates/servo-safety-shared-subsystem-ledger-template.csv：组级功能共享/逐轴子系统、认证父子边界及计入标识。
- resources/datasets/servo-safety-shared-dependency-fault-scenarios.csv：多轴共享资源、通信、传感器、供电、EMC、制动、软件配置和复位故障验证场景。
- resources/tools/audit_servo_safety_dependencies.py及test_audit_servo_safety_dependencies.py：共享边界与重复计入审计工具和单元测试。
- resources/term-audits/2026-12-07-servo-safety-shared-dependency-review.md：复用已有CCF、依赖失效、系统性失效和FSoE术语，不新增术语ID。
- 本轮没有目标机器人安全证书/完整BOM/风险评估；不作实际PL/SIL/PFH结论。
- 对应研究游标：56.140；01.01继续进行中，01.02尚未开始。


## 2026-12-07 多轴安全功能协调停止与端到端响应时间（56.141）

- [56.141专题](01.01_补充研究_56.141_多轴安全功能协调停止优先级仲裁与端到端响应时间预算.md)：SRS时间终点定义、FSoE/控制器/驱动响应预算、机械停止时间分离、多轴关键路径和停止请求优先级仲裁。
- resources/webpages/servo-safety-stop-timing-and-arbitration.md：沿用IEC 61800-5-2:2016+A1:2026（SRC-01-0790）、IEC 60204-1、ISO 10218-1/-2及ETG.2200；新增Siemens S210 2025安全手册SRC-01-0812和Lenze FSoE响应时间应用说明SRC-01-0813。
- resources/templates/servo-safety-stop-time-budget-template.csv：按安全终点、时间指标、路径、轴、串行顺序和并发组记录最大响应时间、SRS限值、运行角和证据配置。
- resources/templates/servo-safety-stop-priority-policy-template.csv：请求ID、项目优先级、停止配置、作用范围、同级冲突配置、锁存/复位条件及SRS追溯。
- resources/datasets/servo-safety-stop-arbitration-scenarios.csv：多停止请求并发、停止过程中新请求、锁存、复位/重启分离测试场景。
- resources/diagrams/servo-safety-stop-timing-and-arbitration.mmd：安全请求锁存、优先级解析、协调停止、状态确认、复位和独立启动流程。
- resources/tools/audit_servo_safety_timing.py及test_audit_servo_safety_timing.py：串行求和、并行取最大、跨轴最慢必需路径和优先级/锁存审计工具。
- resources/term-audits/2026-12-07-servo-safety-stop-timing-and-arbitration-review.md：复用既有响应时间、停止时间/距离、SS1/STO/FSoE等术语，不新增ID。
- 本轮未取得目标设备证书、SRS、FSoE端点配置、最不利工况停止实测；不输出真实产品停止时间或安全等级结论。
- 对应研究游标：56.141；01.01继续进行中，01.02尚未开始。


### 56.141 CI验证补充
- .github/workflows/servo-safety-timing-audit.yml：Python 3.12 py_compile和单元测试工作流。
- CI成功运行ID 47747573012；18/18项测试全部通过。首轮发现的TBD冲突回退配置检查缺陷已修复，并验证fail-closed行为。
- resources/datasets/servo-safety-stop-time-budget-synthetic-results.json：四轴合成时间预算结果；仅用于验证算法，不是产品数据或实测结果。


## 2026-12-07 机器人多轴安全停止最不利工况与实测统计（56.142）
- [56.142专题](01.01_补充研究_56.142_机器人多轴安全停止最不利工况建模实测方案与统计验证.md)：多轴最不利工况、t0/停止终点、时间/位移定义、时钟同步、测量不确定度和统计接受方法。
- resources/webpages/robot-multiaxis-stop-measurement-standards-and-manufacturer-methods.md：新增SRC-01-0814 ISO 13855:2024、SRC-01-0815 ABB停止距离产品规格、SRC-01-0816 Mitsubishi安全通信功能手册；沿用ISO 10218-2:2025 SRC-01-0797。
- resources/templates/robot-stop-worst-case-test-matrix-template.csv：负载惯量、运动状态、姿态/重力、轴间耦合、制动/热态、供电、通信和EMC角点。
- resources/templates/robot-stop-measurement-record-template.csv：逐轴时间戳、STO、机械静止、保持反馈、TCP/危险方向位移及原始证据。
- resources/templates/robot-stop-instrument-calibration-template.csv：DAQ、外部位移/相机和同步仪器校准/时基/不确定度。
- resources/templates/robot-stop-statistical-analysis-plan-template.csv：固定工况样本单位、覆盖率、置信度、样本量依据和异常值规则。
- resources/datasets/robot-stop-validation-scenario-catalog.csv：多轴、竖直保持、耦合、DC母线再生、FSoE故障和分离距离场景目录。
- resources/diagrams/robot-stop-test-evidence-chain.mmd：从SRS到测量、统计、保护距离和验收的证据链。
- resources/tools/audit_robot_stop_measurements.py、test_audit_robot_stop_measurements.py：检查记录追溯、时间顺序、必需轴覆盖、统计计划和样本量示例；不计算PL/SIL/PFH或认证。
- resources/term-audits/2026-12-07-robot-multiaxis-stop-testing-statistics-review.md：术语复核，不新增RBS-TERM ID。
- 没有目标设备实测数据；所有空白记录仍为TBD。不得声称目标机器人停止性能/分离距离符合标准。
- 对应研究游标：56.142；01.01继续进行中，01.02尚未开始。


### 56.142 验证记录
- GitHub Actions运行ID 47761105517：Python 3.12语法编译成功，时序/仲裁18项与停止测量审计13项单元测试均通过。
- 五份CSV模板/数据集均完成列数复核；停止测量记录模板样例行修复后与67列表头一致。
- 该验证不代表真实机器人停止时间、停止距离或安全等级通过。


## 2026-12-07 机器人保护分离距离与三维空间包络（56.143）
- [56.143专题](01.01_补充研究_56.143_机器人保护分离距离空间包络分析与测量不确定度合成.md)：ISO 10218-2:2025 Annex L分项、一维保护距离预算、三维机器人/工具/工件扫掠体、人员可达区域及GUM不确定度。
- resources/webpages/robot-separation-distance-and-measurement-uncertainty.md：沿用ISO 10218-2:2025 SRC-01-0797、ISO 13855:2024 SRC-01-0814、ABB SRC-01-0815 Revision AG、Mitsubishi SRC-01-0816；新增BIPM/JCGM SRC-01-0817～0819。
- resources/templates/robot-separation-distance-budget-template.csv：Sh/Sr/Ss/C/Zd/Zr、反应/停止时间、可用距离、两侧不确定度和判定边界。
- resources/templates/robot-separation-uncertainty-budget-template.csv：输入量、标准不确定度、灵敏度、相关性、模型类型及覆盖因子。
- resources/templates/robot-spatial-envelope-geometry-template.csv：连杆/工具/工件/外部轴/附件几何、CAD哈希、坐标系和变换证据。
- resources/datasets/robot-separation-spatial-validation-scenarios.csv：多轴、工具工件、外部轴、人员检测边界、网格/采样和坐标相关误差场景。
- resources/diagrams/robot-separation-distance-components.mmd、robot-separation-spatial-evidence-chain.mmd：Annex L距离分项及三维空间验证链。
- resources/tools/audit_robot_separation_distance.py及test_audit_robot_separation_distance.py：距离分项求和、重复计入、guarded-distance筛查和不确定度相关性审计。
- resources/term-audits/2026-12-07-robot-separation-distance-uncertainty-review.md：局部术语精化，不新增RBS-TERM ID。
- CI运行ID 47787166044：44/44单元测试全部通过；该结果仅验证工具逻辑，不证明机器人应用的距离合规或安全认证。
- 本轮无目标机器人CAD/运动轨迹/人员检测配置/位置精度/校准/SRS及风险评估；没有产生目标机器的真实保护分离距离结果。
- 对应研究游标：56.143；01.01继续进行中，01.02尚未开始。

### 56.143 最终验证补充
- 距离预算模板最终为35列，分别记录所需距离/可用距离覆盖因子及Sh、Sr、Ss、C、Zd、Zr六项独立证据ID。
- 最新GitHub Actions运行ID 47787802530成功，45/45项测试通过（18项时序/仲裁、13项停止测量、14项分离距离/不确定度）；Python 3.12语法编译成功。
- 该CI仅验证工具算术、证据追溯和fail-closed逻辑，不证明目标机器人现场保护分离距离符合要求。

## 2026-12-07 机器人安全空间监控动态保护距离和速度切换（56.144）
- [56.144专题](01.01_补充研究_56.144_机器人安全空间监控动态保护距离实时速度约束与安全切换.md)：动态SSM分离距离、传感器数据时龄、多人员/目标跟踪、鲁棒可达集、速度包络、安全监控速度和安全切换。
- resources/webpages/robot-ssm-dynamic-separation-and-safe-speed-monitoring.md：沿用ISO 10218-2:2025 SRC-01-0797、ISO 13855:2024 SRC-01-0814、IEC 61800-5-2 SRC-01-0790；新增IEC 62046:2026 SRC-01-0820、SICK sBot Speed SRC-01-0821、ABB SafeMove OmniCore SRC-01-0822。
- resources/templates/robot-ssm-dynamic-response-budget-template.csv：传感器采样/响应、数据年龄、Safety PLC、FSoE、速度监控和机器人响应时序预算。
- resources/templates/robot-ssm-speed-envelope-template.csv：绑定姿态/载荷/工具/方向/外部轴和经验证速度上限。
- resources/templates/robot-ssm-state-transition-policy-template.csv：降速请求、实际低速确认、保护场切换、故障停止、复位和独立启动。
- resources/datasets/robot-ssm-validation-scenarios.csv：15项多人、遮挡、时龄、通信、超速、切换和配置验证场景。
- resources/diagrams/robot-ssm-evidence-chain.mmd、robot-ssm-transition-state-machine.mmd：动态SSM证据链和安全切换状态机。
- resources/tools/audit_robot_ssm.py、test_audit_robot_ssm.py：响应时序、速度包络单调性、低速确认/保护场切换和故障锁存审计。
- resources/term-audits/2026-12-07-dynamic-ssm-speed-envelope-and-transition-review.md：局部术语审查，不新增RBS-TERM ID。
- GitHub Actions最终运行ID 47795696917：58/58测试通过，并审计状态策略模板，ok=true、errors=[]；实际证据字段仍待项目配置。
- 本轮没有目标机器人/传感器/Safety PLC/驱动器安全参数和SRS，未得到真实动态SSM速度上限或分离距离。
- 对应研究游标：56.144；01.01继续进行中，01.02尚未开始。


## 2026-12-07 SPE安全检测设备资格与保护场覆盖验证（56.145）
- [56.145专题](01.01_补充研究_56.145_SPE安全检测能力与保护场覆盖验证.md)：设备资格、标准适用性、保护场几何/遮挡/盲区、现场测试和变更再验证。
- resources/webpages/spe-detection-capability-and-protective-field-validation.md：SRC-01-0823～0830的IEC标准/技术规范及SICK S3000官方手册摘要；沿用SRC-01-0814、0820～0822。
- resources/templates/spe-device-qualification-register-template.csv：设备型号、HW/FW、标准/证书范围、检测能力、响应时间、环境、配置哈希与审批记录。
- resources/templates/spe-protective-field-validation-matrix-template.csv：10类边界、遮挡、绕行、目标特性、环境、多人、切换、故障与重启场景。
- resources/templates/spe-commissioning-revalidation-checklist-template.csv：初次调试、配置/安装/固件/逻辑/布局变化、周期检查、清洁或撞击后的影响复核。
- resources/diagrams/spe-protective-field-validation-evidence-chain.mmd：设备资格到应用现场覆盖、机器人响应与变更复核的证据链。
- resources/tools/audit_spe_validation.py、test_audit_spe_validation.py：台账结构、覆盖场景完整性、测试结果证据和变更关闭审计。
- resources/term-audits/2026-12-07-spe-detection-capability-and-field-coverage-review.md：复用既有术语，不新增RBS-TERM ID。
- 目标设备/现场尚未提供，所有测试模板仍为TBD/not_run，不代表完成实际保护场验证。
- 对应研究游标：56.145；01.01继续进行中，01.02尚未开始。

- GitHub Actions运行ID 47799594188成功：Python 3.12编译通过，70/70项单元测试通过；SPE三份模板审计errors=[]，未运行及TBD字段仅作为warning输出。


## 2026-12-07 机器人伺服安全接口链路、诊断覆盖与故障反应（56.146）
- [56.146专题](01.01_补充研究_56.146_安全接口链路诊断覆盖与故障反应.md)：SPE/OSSD、Safety I/O/PLC、FSoE、驱动安全输入/反馈、上层普通状态路径、故障锁存和复位。
- resources/webpages/safety-interface-chain-and-diagnostics-sources.md：SRC-01-0831～0835 IEC/ETG/Beckhoff资料摘要；沿用SRC-01-0830 SICK S3000和SRC-01-0804/0805 Delta ASDA-A3。
- resources/templates/safety-interface-contract-register-template.csv：接口端点、安全角色、信号语义、诊断、响应预算、配置和证据合同。
- resources/templates/safety-interface-fault-validation-matrix-template.csv：14类OSSD、Safety PLC、FSoE、驱动器及多轴故障验证场景。
- resources/templates/safety-chain-diagnostic-event-template.csv：跨设备故障事件、时钟/时序、原始诊断、配置校验和及复位追溯。
- resources/diagrams/safety-interface-chain-and-diagnostic-evidence.mmd：安全功能路径与普通状态/维护路径分离。
- resources/tools/audit_safety_interface_chain.py、test_audit_safety_interface_chain.py：接口角色、故障场景、实测证据和诊断事件一致性审计。
- resources/term-audits/2026-12-07-safety-interface-and-diagnostic-semantics-review.md：复用既有术语，不新增RBS-TERM ID。
- 目标系统未提供；接口参数及现场测试仍为TBD/not_run，不代表实际接口安全验证。
- 对应研究游标：56.146；01.01继续进行中，01.02尚未开始。

- GitHub Actions运行ID 47801078599成功：82/82单元测试通过，接口契约/故障矩阵/诊断事件模板审计errors=[]；14类现场故障验证仍为not_run。


## 2026-12-07 多轴机器人安全功能端到端SRS追溯与分层验证验收（56.147）
- [56.147专题](01.01_补充研究_56.147_多轴机器人安全功能端到端SRS追溯与分层验证验收.md)：危险/风险评估/SRS/安全功能/实现配置/测试证据/批准的双向追溯，建立组件、子系统、多轴、应用单元、变更回归五级验证结构。
- resources/webpages/robot-multiaxis-safety-srs-validation-sources.md：SRC-01-0836～0841 IEC/ISO官方目录与生命周期摘要；核对IEC 62061:2021+AMD1:2024+AMD2:2026、IEC 61800-5-2:2016+AMD1:2026、ISO 10218-1/-2:2025、ISO 13849-1:2023和ISO 13849-2新版状态。
- resources/templates/robot-safety-requirement-traceability-template.csv：危险源、风险评估批准、运行模式/触发、安全终态、轴集合、PL/SIL方法、实现、配置、验证和审批追溯。
- resources/templates/robot-multiaxis-safety-validation-matrix-template.csv：20项多轴组件/子系统/系统/单元/变更验证场景；均为not_run规划场景。
- resources/templates/robot-safety-validation-evidence-manifest-template.csv：原始数据URI/哈希、硬件固件、安全程序/驱动参数校验、测试环境、校准、时钟、不确定度、复核和批准。
- resources/diagrams/robot-safety-srs-validation-evidence-chain.mmd：SRS到分层验证、证据、批准和变更回归关系。
- resources/tools/audit_robot_safety_srs_validation.py、test_audit_robot_safety_srs_validation.py：PL/SIL门、跨表ID、证据完整性、时间限值和not_run警告审计。
- resources/term-audits/2026-12-07-multiaxis-safety-srs-validation-review.md：统一SRS、PLr、SIL、PDS(SR)、SRP/CS、verification/validation等口径，不新增RBS-TERM ID。
- 目标系统、批准风险评估和实际测试环境未提供；所有目标等级、参数、证据和结果保持TBD/not_run，不构成产品/整机安全验证。
- 对应研究游标：56.147；01.01继续进行中，01.02尚未开始。


### 56.147 自动化验证结果
- GitHub Actions运行ID **47820183468**成功，Job **146632384056**成功；Python 3.12语法编译通过。
- 测试组18+13+14+13+12+12+19项全部通过，共**101/101**。
- 三份新增模板结构审计均返回`ok=true`，汇总`errors=[]`；SRS审批/适用性、20个验证案例not_run、5条证据planned等按预期输出warnings。模板并未伪造现场测试pass。
- CSV宽度复核：SRS需求追溯35列×5条、验证矩阵32列×20条、证据清单22列×5条，全部列宽一致。
- 首轮运行ID 47820040054发现验证矩阵`result_status`列错位，已按表头重建记录并由后续运行完整通过；此修正已纳入仓库。
- 该CI仅证明离线审计器和CSV模板结构/逻辑通过，不代表实际机器人安全功能测试、HIL、PL/SIL计算或认证完成。


## 2026-12-07 安全相关软件生命周期、配置基线、固件升级与周期性再验证（56.148）
- [56.148专题](01.01_补充研究_56.148_安全相关软件生命周期配置基线固件升级与周期性再验证.md)：安全软件生命周期、工具链、配置基线、固件/程序/参数/映射变更、周期性测试及事件触发再验证。
- resources/webpages/safety-software-lifecycle-configuration-change-sources.md：SRC-01-0842～0846 IEC/Siemens/Beckhoff/ABB官方资料摘要；沿用SRC-01-0836 IEC 62061:2026、SRC-01-0839 IEC 61800-5-2:2026。
- resources/templates/safety-software-change-and-firmware-register-template.csv：影响分析、供应商发布说明、包SHA-256/签名、兼容矩阵、证书范围、恢复方案、测试/复核和发布批准。
- resources/templates/safety-configuration-baseline-manifest-template.csv：Safety PLC/驱动器/机器人控制器HW/FW、工具链、在线/离线程序签名、参数/映射校验、证书范围和批准证据。
- resources/templates/safety-periodic-proof-test-register-template.csv：周期来源、批准间隔、上次/下次日期、基线、测试范围、原始数据、结果、复核和偏差。
- resources/diagrams/safety-software-lifecycle-and-change-gates.mmd：生命周期、变更影响、兼容审查、验证和发布门禁。
- resources/tools/audit_safety_software_lifecycle.py、test_audit_safety_software_lifecycle.py：变更状态/固件包门禁/配置签名一致性/周期测试记录审计。
- resources/term-audits/2026-12-07-safety-software-lifecycle-and-configuration-review.md：术语复核，不新增RBS-TERM ID。
- 未提供目标硬件、安全程序、证书及批准周期；所有样例均为TBD/not_run，不代表实施过固件更新或实际周期证明测试。
- 对应研究游标：56.148；01.01继续进行中，01.02尚未开始。


### 56.148 自动化验证结果
- GitHub Actions运行ID **47838149343**成功，Job **146694422990**成功；Python 3.12语法编译通过。
- 测试组18+13+14+13+12+12+19+16项全部通过，累计**117/117**。
- 变更台账、配置基线和周期测试三个新增模板均返回`ok=true`，CI汇总`errors=[]`；未放行变更、candidate基线、周期测试not_run、周期来源TBD及固件元数据缺项按预期报告为warnings。
- CSV结构核验：变更台账31列×3条、配置基线24列×1条、周期测试24列×2条，数据行列宽一致。
- CI仅验证离线审计工具和模板逻辑；没有运行真实安全设备固件升级、配置下载、证明测试、HIL或现场功能再验证。


## 2026-12-07 安全相关OT网络安全、漏洞响应、远程维护访问控制与功能安全影响分析（56.149）
- [56.149专题](01.01_补充研究_56.149_安全相关OT网络安全漏洞响应远程维护与功能安全影响分析.md)：OT资产/zone/conduit、漏洞分诊和补丁、远程维护访问控制、网络安全变更对SRS/安全通信/时序/安全终态的影响。
- resources/webpages/robot-ot-cybersecurity-remote-access-and-safety-impact-sources.md：SRC-01-0847～0857 IEC 62443、NIST SP800-82 Rev.3/Rev.4草案、CISA和ISA官方资料摘要。
- resources/templates/ot-cybersecurity-asset-zone-conduit-register-template.csv：设备身份、固件、zone/conduit、SL-T、协议端口、外部可达性、身份/日志和安全功能追溯。
- resources/templates/ot-remote-access-authorization-session-register-template.csv：唯一账号、MFA、网关/跳板、工单/审批、授权窗口、会话/命令/文件记录、写入变更、撤销。
- resources/templates/ot-vulnerability-triage-and-patch-response-register-template.csv：CVE/供应商公告、受影响版本、暴露/利用、CVSS语境、物理/功能安全影响、补偿措施、补丁签名/离线测试/风险批准。
- resources/templates/cybersecurity-change-functional-safety-impact-assessment-template.csv：网络分区/安全通信/时序/远程写入对安全要求的影响及验证证据。
- resources/diagrams/robot-ot-cybersecurity-and-functional-safety-boundaries.mmd：远程访问区、OT DMZ、控制区、安全区和漏洞处置/验证链路。
- resources/tools/audit_robot_ot_cyber_safety.py、test_audit_robot_ot_cyber_safety.py：资产/SL-T、远程会话、漏洞补丁、功能安全影响和跨表引用审计。
- resources/term-audits/2026-12-07-ot-cybersecurity-and-functional-safety-boundaries-review.md：区分SUC/zone/conduit/SL-T/SL-C/SL-A/CVSS/远程会话等术语。
- 未提供实际网络拓扑/资产清单和设备版本；样例为TBD/requested/intake/draft，不表示部署或漏洞测试完成。
- 对应研究游标：56.149；01.01继续进行中，01.02尚未开始。


### 56.149 自动化验证结果
- GitHub Actions运行ID **47840068244**成功，Job **146701065831**成功；Python 3.12语法编译通过。
- 测试组18+13+14+13+12+12+19+16+22项全部通过，累计**139/139**。
- 新增资产/zone/conduit、远程会话、漏洞补丁、功能安全影响评估四份模板审计均`ok=true`，汇总`errors=[]`；未批准资产、requested会话、漏洞intake、影响评估draft和TBD字段按预期输出warnings。
- CSV结构核验：资产台账36列×4条、远程会话40列×1条、漏洞响应38列×2条、功能安全影响评估41列×1条；所有数据行列宽一致。
- CI只证明离线审计工具和模板结构/治理逻辑通过；未执行网络扫描、渗透测试、漏洞利用、远程访问、OT补丁部署或功能安全现场验证。


## 56.150 OT网络安全事件响应、备份恢复与安全再资格验证
- [56.150专题](01.01_补充研究_56.150_OT网络安全事件响应备份恢复与安全再资格验证.md)：事件分级、证据保全、备份目录/恢复测试、控制器/安全程序完整性、事件后安全再资格验证。
- resources/webpages/ot-incident-response-backup-recovery-sources.md：SRC-01-0858～0861 NIST/CISA官方资料摘要；NIST SP 800-61 Rev.3及SP 1339均为已发布Final。
- resources/templates/ot-cyber-incident-register-template.csv：事件分类、资产/区域、严重性、遏制、安全影响和审批。
- resources/templates/ot-incident-evidence-chain-of-custody-template.csv：采集授权、时钟偏差、原始/工作副本哈希、保管交接和访问记录。
- resources/templates/ot-backup-catalog-and-restore-test-template.csv：资产/版本/备份位置引用、离线/不可变属性、依赖、恢复测试及功能完整性。
- resources/templates/ot-recovery-safety-requalification-checklist-template.csv：恢复门禁、受影响SRS/安全功能、配置核验、再验证和独立放行。
- resources/diagrams/ot-cyber-incident-recovery-and-safety-requalification.mmd：事件遏制、证据保全、可信恢复点、隔离恢复、SRS再资格和放行流程。
- resources/tools/audit_ot_incident_recovery.py、test_audit_ot_incident_recovery.py：保管链、恢复测试和生产放行门禁审计。
- resources/term-audits/2026-12-07-ot-incident-recovery-and-safety-requalification-review.md：术语边界复核；复用既有词条，不新增RBS-TERM ID。
- 目标现场/备份环境未提供；未执行取证、恢复、设备下载或安全再验证，所有项目状态TBD/not_run/planned。
- 对应研究游标：56.150；01.01继续进行中，01.02尚未开始。


### 56.150 自动化验证结果
- GitHub Actions运行ID **47846097053**成功，Job **146722137383**成功；Python 3.12语法编译通过。
- 本轮新增OT事件恢复审计单元测试**5/5**通过；既有时序/停止测量/分离距离/SSM/SPE/安全接口/SRS/安全软件/OT网络安全测试全部继续通过，累计**144/144**。
- 新增事件登记26列×1条、证据保管链27列×1条、备份/恢复35列×1条、恢复/再资格35列×1条，审计汇总ok=true、errors=[]；占位数据按预期输出warnings。
- 审计门禁验证：已采集证据必须具有采集人/原始哈希/存储引用；restored备份必须关联恢复测试且完整性和功能测试均pass；released恢复必须满足硬件/固件/程序/参数/通信/网络/身份核验、功能安全批准、独立复核和验证pass。
- CI仅证明离线审计器和模板治理逻辑通过；不代表目标系统已备份、可恢复、已取证或安全再资格验证完成。


## 56.151 机器人OT供应链安全、SBOM与固件来源可信性
- [56.151专题](01.01_补充研究_56.151_机器人OT供应链安全SBOM固件来源可信性与供应商生命周期管理.md)：供应商尽调、SBOM、固件来源、CVE/VEX映射、EOL和功能安全变更影响。
- resources/webpages/robot-ot-supply-chain-sbom-and-firmware-provenance-sources.md：SRC-01-0862～0867官方资料及版本状态摘要；特别记录CISA 2026 SBOM最低要素和NIST SSDF v1.2 Draft状态。
- resources/templates/robot-ot-sbom-component-inventory-template.csv：精确版本绑定、组件/传递依赖、Component Hash、License、SBOM工具和生成上下文。
- resources/templates/robot-ot-firmware-provenance-verification-template.csv：授权发布渠道、哈希预期值来源、签名/证书/撤销检查、隔离测试和部署后核验。
- resources/templates/robot-ot-supplier-cybersecurity-due-diligence-template.csv：安全开发、PSIRT、漏洞披露、SBOM/VEX、EOL/EOS、远程服务和供应商风险。
- resources/templates/robot-ot-supply-chain-vulnerability-impact-template.csv：CVE/组件/版本匹配、利用条件、OT暴露及安全功能影响。
- resources/diagrams/robot-ot-supply-chain-assurance-and-change-flow.mmd：供应商尽调、SBOM、发布来源、漏洞适用性、验证和部署流程。
- resources/tools/audit_robot_ot_supply_chain.py、test_audit_robot_ot_supply_chain.py：SBOM数据质量、固件签名证据、供应商审批和漏洞关闭门禁审计。
- resources/term-audits/2026-12-07-ot-supply-chain-sbom-firmware-provenance-review.md：SBOM/VEX/Component Hash/Provenance/PSIRT/EOL/C-SCRM边界审查。
- 未取得真实厂商BOM/SBOM/VEX/固件包和签名证书；未执行供应商审计、漏洞扫描、签名验证、固件升级或现场测试；样例均为TBD/not_assessed/not_run/planned。
- 对应研究游标：56.151；01.01继续进行中，01.02尚未开始。


### 56.151 自动化验证结果
- GitHub Actions运行ID **47847835262**成功，Job **146728253912**成功；Python 3.12语法编译通过。
- 本轮新增供应链审计单元测试**6/6**通过；上一轮累计144项测试继续通过，全部累计**150/150**。
- 四份新增模板结构审计：SBOM组件清单39列×1条、固件来源验证37列×1条、供应商尽调35列×1条、供应链漏洞影响36列×1条；各表审计`ok=true`、`errors=[]`，TBD占位项仅产生预期warnings。
- 审计门禁验证：完整SBOM必须具备组件/版本/哈希/许可证/依赖/生成工具和上下文；verified固件必须通过签名/证书有效性/撤销状态及独立哈希来源核验；approved供应商必须有安全开发、PSIRT、漏洞披露、SBOM、EOL和风险责任人证据；closed漏洞必须有版本适用性结论、验证计划和复核时间。
- CI仅证明离线数据治理检查和模板结构通过；不代表供应商已审查、SBOM真实完整、固件签名已在目标设备验证或漏洞已处置。


## 56.152 机器人OT资产安全基线、网络加固与配置漂移
- [56.152专题](01.01_补充研究_56.152_机器人OT资产安全基线网络加固协议安全配置与配置漂移监测.md)：资产级配置基线、默认/共享账户治理、服务端口最小化、Zone/Conduit ACL、OPC UA/Modbus/EtherCAT协议边界和配置漂移处理。
- resources/webpages/robot-ot-asset-hardening-and-configuration-drift-sources.md：SRC-01-0868～0872官方来源摘要；NIST SP 800-82 Rev.4仍为Draft，Rev.3为已发布Final基线。
- resources/templates/ot-asset-service-port-baseline-template.csv：资产服务/端口、方向、暴露面、业务/安全依赖、审批和例外。
- resources/templates/ot-account-identity-access-review-template.csv：默认/共享/服务/厂商账户、权限、MFA、有效期和密钥库引用；禁止存储密码/私钥/令牌。
- resources/templates/ot-network-zone-conduit-rule-baseline-template.csv：源/目标Zone、端点、协议、端口、方向、目的、审批和规则到期。
- resources/templates/ot-protocol-security-configuration-template.csv：OPC UA、Modbus Security、EtherCAT等协议安全能力、证书/信任、授权和补偿控制。
- resources/templates/ot-configuration-baseline-and-drift-register-template.csv：配置快照哈希、采集来源、批准基线、漂移严重度、处置、证据和安全再验证。
- resources/diagrams/robot-ot-asset-hardening-and-drift-monitoring.mmd：资产识别、网络基线、漂移分诊、回归与基线更新流程。
- resources/tools/audit_robot_ot_security_baseline.py、test_audit_robot_ot_security_baseline.py：CSV数据结构、账户/ACL/协议/漂移审批门禁离线审计。
- resources/term-audits/2026-12-07-robot-ot-asset-hardening-and-drift-review.md：配置基线、身份、ACL、协议安全和哈希证据边界复核。
- 未取得真实资产清单、设备手册、账号、ACL或生产配置；未进行扫描、现场配置、网络改动或漂移检测。对应研究游标56.152；01.01继续进行中，01.02尚未开始。


### 56.152 自动化验证结果
- GitHub Actions运行ID **47849891868**成功，Job **146735468463**成功；Python 3.12语法编译通过。
- 本轮新增OT资产安全基线审计单元测试**15/15**通过；上一轮累计150项测试继续通过，总计**165/165**。
- 五份模板结构审计均返回`ok=true`、`errors=[]`：服务/端口29列×1条，账户审查26列×1条，Zone/Conduit ACL 24列×1条，协议安全配置27列×1条，配置基线/漂移30列×1条。
- 占位字段均以`INCOMPLETE_OR_PLANNED_RECORD`警告保留，不把TBD数据误判为已部署配置；CI输出没有模板错误。
- 新增门禁覆盖：已批准服务的用途/责任人与安全依赖；互联网暴露服务例外；活跃默认/共享账户；管理员/远程账户MFA补偿；ACL范围/期限及禁止any-any allow；FSoE不得替代网络身份认证；弱协议配置的补偿控制；批准基线的采集来源和SHA-256格式；高/关键漂移责任人与安全再验证。
- CI仅证明Python工具编译、离线单元测试和CSV治理逻辑通过；不表示真实设备完成账号清理、端口扫描、网络加固、证书核验、基线采集、漂移监控或功能安全验证。
- 运行链接：https://github.com/rexyll/RobotServoSystem/actions/runs/47849891868。


## 56.153 机器人OT安全监控、集中日志与时间完整性
- [56.153专题](01.01_补充研究_56.153_机器人OT安全监控集中日志时间完整性异常检测与告警关联.md)：事件源覆盖、日志中继/集中存储、时间完整性、OT行为基线、检测用例、告警关联与传感器影响验证。
- resources/webpages/robot-ot-security-monitoring-central-logging-time-integrity-sources.md：SRC-01-0873～0879联合指南、NIST、IETF、MITRE和OPC Foundation官方资料摘要；MITRE ATT&CK当前v20.1，旧Data Sources已弃用。
- resources/templates/ot-security-event-source-register-template.csv：资产安全事件源、采集模式、优先级、时钟域、缓冲和保留策略。
- resources/templates/ot-central-log-pipeline-health-template.csv：日志传输身份/完整性、丢弃率、积压、延迟、解析失败和存储保护。
- resources/templates/ot-time-source-integrity-register-template.csv：NTP/NTS、PTP、厂商DC时钟域、冗余源、认证、偏差/抖动、保持与失效测试。
- resources/templates/ot-detection-use-case-catalog-template.csv：ATT&CK关联、日志字段、基线、检测逻辑、误报、可见性缺口、响应方式和验证证据。
- resources/templates/ot-security-alert-correlation-register-template.csv：事件/工单关联、时钟质量、不确定度、严重性、研判、证据保全和关闭复核。
- resources/templates/ot-monitoring-sensor-safety-impact-validation-template.csv：TAP/SPAN/主机Agent/inline传感器部署、CPU/内存/延迟/抖动/丢包/控制周期和回退验证。
- resources/diagrams/robot-ot-logging-time-detection-correlation.mmd：日志采集、时间质量、检测关联与OT事件响应流程。
- resources/tools/audit_robot_ot_monitoring.py、test_audit_robot_ot_monitoring.py：六类日志/时钟/检测/告警/传感器记录的离线治理门禁。
- resources/term-audits/2026-12-07-robot-ot-logging-time-monitoring-review.md：日志、时源、检测、告警关联和自动响应安全边界审查。
- 未连接生产设备或日志平台；未执行时间校准、真实攻击检测、传感器部署、自动隔离或现场安全验证。研究游标56.153；01.01继续进行中，01.02尚未开始。


### 56.153 自动化验证结果
- GitHub Actions运行ID **47853397172**成功，Job **146747758044**成功；Python 3.12语法编译通过。
- 本轮新增OT安全监控审计单元测试**17/17**通过；上一轮累计165项测试继续通过，总计**182/182**。
- 六份新增模板结构审计均返回`ok=true`、`errors=[]`：事件源33列×1条、日志管道30列×1条、时间源29列×1条、检测用例27列×1条、告警关联27列×1条、传感器影响验证29列×1条。
- 模板中的TBD/not_assessed/not_run字段仅产生预期`INCOMPLETE_OR_PLANNED_RECORD`警告；不把占位项冒充成生产监控已启用。
- 测试覆盖：关键日志源可见性与例外、无限制日志策略、日志传输/静态完整性与丢弃率、时源冗余/认证/偏差、检测规则数据源和验证证据、自动遏制的安全批准、关键告警责任/证据、时间不确定度与关联置信度、inline传感器供应商支持/回退和安全测试。
- 首轮CI **47853121284**发现测试夹具使用了模板/审计模式未列入必需字段的例外控制列；已将例外/补偿控制/风险负责人补齐到日志源、管道与时源的结构模型并复跑通过。语法编译和既有测试在首轮中也已通过。
- CI仅证明离线审计、结构及治理规则通过；不表示已部署SIEM/NDR、接入生产日志、启用NTP/NTS/PTP认证、完成时钟校准、检测真实攻击或验证自动响应安全性。
- 运行链接：https://github.com/rexyll/RobotServoSystem/actions/runs/47853397172。


## 56.154 机器人OT网络安全架构、工业DMZ与零信任接入
- [56.154专题](01.01_补充研究_56.154_机器人OT网络安全架构分区工业DMZ跨区通信与零信任接入.md)：Zone/Conduit、IT/OT隔离、工业DMZ、跨区通信、ZT接入和网络变更实时/安全验证。
- resources/webpages/robot-ot-network-zones-dmz-zero-trust-sources.md：SRC-01-0880～0883 CISA、NSA、NIST官方来源摘要；复用既有IEC 62443和NIST OT指南来源。
- resources/templates/ot-zone-security-architecture-register-template.csv：Zone功能/资产/信任/关键性/边界/责任人登记。
- resources/templates/ot-conduit-cross-zone-communication-rule-template.csv：跨区端点、方向、协议、端口、目的、身份、审批、到期和测试。
- resources/templates/ot-industrial-dmz-service-register-template.csv：DMZ代理、文件交换、补丁暂存、历史数据中继和双网卡风险。
- resources/templates/ot-zero-trust-access-policy-template.csv：主体/设备/资源/工作流、MFA、操作范围、时窗、审计和遗留设备补偿控制。
- resources/templates/ot-network-change-safety-impact-validation-template.csv：网络变更前后控制周期、延迟、抖动、丢包、WKC、DC、安全诊断和回退验证。
- resources/diagrams/robot-ot-zones-dmz-zero-trust-architecture.mmd：机器人OT分区、DMZ和ZT访问架构示意。
- resources/tools/audit_robot_ot_architecture.py、test_audit_robot_ot_architecture.py：离线审计与13项测试。
- resources/term-audits/2026-12-07-robot-ot-zones-dmz-zero-trust-review.md：Zone、Conduit、DMZ、ZT、PEP/PDP及遗留设备术语审查。
- 未执行现场网络扫描、流量抓取、ACL/防火墙变更、ZTNA部署或实时/安全测试。研究游标56.154；01.01继续进行中，01.02尚未开始。


### 56.154 自动化验证结果
- GitHub Actions运行ID **47855261906**成功，Job **146754377113**成功；Python 3.12全量审计脚本语法编译通过。
- 新增Zone/Conduit/DMZ/ZT架构治理单元测试**14/14**通过；本流水线既有196项总测试通过（其中本轮新增14项，前一轮累计182项）。
- 五份模板审计均返回`ok=true`、`errors=[]`：Zone 22列×1条、Conduit 29列×1条、DMZ服务27列×1条、ZT策略28列×1条、网络变更33列×1条；TBD占位行只产生预期警告。
- 新增门禁覆盖：活动Zone默认拒绝和安全边界；Conduit Zone引用、目的/审批、禁止企业IT直连机器人控制区、特权通信身份和安全/实时性验证；DMZ双网卡透明桥接、服务区域和日志；ZT主体/设备/资源/工作流上下文、遗留设备补偿控制；网络变更的功能安全/实时影响通过证据、测试与回退。
- 本次CI运行链接：https://github.com/rexyll/RobotServoSystem/actions/runs/47855261906。
- CI只证明离线模板/治理规则和测试通过；不代表现场已建立网络分区、部署工业DMZ/ZTNA、完成防火墙规则审核或通过伺服实时性/功能安全验证。


## 56.155 机器人OT网络安全架构验证、跨区策略测试与安全降级
- [56.155专题](01.01_补充研究_56.155_机器人OT网络安全架构验证跨区策略测试网络故障注入与安全降级.md)：测试授权、L0-L4验证等级、跨区允许/拒绝测试、故障注入、伺服/安全降级测量、恢复和放行。
- resources/webpages/robot-ot-security-validation-fault-injection-sources.md：SRC-01-0884～0885 NIST SP 800-115与SP 800-160 Vol.2 Rev.1摘要；复用SP 800-82 Rev.3和CISA OT零信任指南。
- resources/templates/ot-security-test-authorization-plan-template.csv：测试范围、授权、窗口、负责人、安全观察员、停止条件、基线和回退。
- resources/templates/ot-firewall-zone-conduit-test-cases-template.csv：跨区规则预期/实际行为、命中日志、流量证据及控制影响。
- resources/templates/ot-network-fault-injection-matrix-template.csv：网络/服务/时间源故障、环境等级、授权、安全分析、降级和恢复测量。
- resources/templates/ot-control-degradation-acceptance-template.csv：伺服周期、延迟/抖动、丢包、WKC、DC、Watchdog、FSoE和恢复阈值的需求来源与验收。
- resources/templates/ot-security-test-recovery-and-release-template.csv：配置回退、资产/固件/程序/网络/伺服/安全核验、独立复核和放行批准。
- resources/diagrams/robot-ot-security-validation-and-degradation-flow.mmd：从授权到环境分级、跨区验证、故障注入、恢复和放行流程。
- resources/tools/audit_robot_ot_security_validation.py、test_audit_robot_ot_security_validation.py：离线数据治理门禁和单元测试。
- resources/term-audits/2026-12-07-robot-ot-security-validation-review.md：测试授权、被动/主动测试、故障注入、安全降级、停止条件和回退术语边界。
- 不设定通用伺服/WKC/DC/FSoE阈值；必须从项目需求、风险评估、厂商规格和批准的安全设计中派生。未经授权禁止现场主动扫描、渗透测试、断链或故障注入。
- 本轮未执行真实网络扫描、ACL/防火墙变更、数据包注入、故障注入、现场HIL或安全验证；模板初始状态为TBD/not_run/not_assessed/planned。研究游标56.155；01.01继续进行中，01.02尚未开始。


### 56.155 自动化验证结果
- GitHub Actions运行ID **47857063990**成功，Job **146760775838**成功；Python 3.12语法编译通过。
- 本轮新增OT网络安全验证治理单元测试**11/11**通过；上一轮累计196项测试继续通过，累计**207/207**。
- 五份新增模板审计均返回ok=true、errors=[]：授权计划28列×1条、跨区防火墙用例28列×1条、故障注入矩阵30列×1条、控制降级验收25列×1条、恢复放行23列×1条；TBD占位行仅产生预期INCOMPLETE_OR_PLANNED_RECORD警告。
- 新增门禁覆盖：活动测试授权与安全观察员/回退角色；现场主动故障注入授权及安全分析；已执行跨区用例的抓包/防火墙日志/工单/复核证据；拒绝规则出现意外放行；控制影响后的回退标记；验收阈值来源与独立复核；回退失败或安全/OT批准缺失不得放行。
- 首轮CI **47856966458**发现一项测试夹具未将result设为已执行状态，导致回退门禁分支未被触发；修正夹具后复跑通过。审计器逻辑未作绕过性修改。
- CI仅证明离线审计、单元测试、CSV模板结构和治理门禁通过；不表示现场已扫描、渗透测试、修改防火墙、注入故障、验证伺服性能或完成安全认证。
- 运行链接：https://github.com/rexyll/RobotServoSystem/actions/runs/47857063990。


## 56.156 机器人OT网络安全控制有效性度量与持续改进
- 专题：01.01_补充研究_56.156_机器人OT网络安全控制有效性度量覆盖率定期复测与持续改进.md。
- 来源摘要：resources/webpages/robot-ot-security-measurement-sources.md（SRC-01-0886～0888）；NIST SP 800-55 Vol.1/Vol.2（2024 Final）及SP 800-137（2011 Final）。
- 五份模板：ot-security-measure-definition-register-template.csv、ot-security-coverage-and-exception-metrics-template.csv、ot-security-control-effectiveness-review-template.csv、ot-security-remediation-and-retest-metrics-template.csv、ot-security-servo-safety-impact-metrics-template.csv。
- 度量流程图：resources/diagrams/robot-ot-security-measurement-improvement-loop.mmd。
- 离线审计器/测试：resources/tools/audit_robot_ot_measurement.py、test_audit_robot_ot_measurement.py。
- 术语审查：resources/term-audits/2026-12-08-robot-ot-security-measurement-review.md。
- 度量必须有决策问题、分子/分母、单位、范围、数据源、责任人、频率、数据质量规则、阈值依据和触发动作；区分活动量、覆盖率、控制实施和有效性。0分母为N/A，数据缺失为unknown，不能把未观测解释为零风险。
- 关键控制失败不得被低风险控制平均值抵消；例外须有审批、补偿控制、到期日和责任人。复测通过必须有证据；伺服安全度量必须关联批准的SRS/设计阈值和独立复核。
- 未接入生产资产/日志/漏洞平台，未计算真实组织覆盖率或有效性分数，未采集现场伺服性能，未执行现场复测或安全认证。样例保持TBD/not_assessed/not_run/planned；研究游标56.156，01.01继续进行中，01.02尚未开始。


### 56.156 CI复核记录
- 首轮运行47861820438和47861887782先后发现测试夹具问题；分别修正owner空字段夹具和控制有效性模板列数（21列数据行对22列标题）。未放宽审计规则。最终运行47861976719成功（Job 146778182317），Python 3.12语法编译通过，累计测试216/216，其中本轮新增9/9；五份度量模板均返回ok=true、errors=[]，TBD占位项仅产生预期警告。CI只证明离线治理工具/模板通过，不代表真实OT资产控制有效性或伺服安全已测量。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/47861976719。


## 56.157 机器人OT网络安全治理、IEC 62443映射与审计证据链
- 专题：01.01_补充研究_56.157_机器人OT网络安全治理体系IEC62443控制映射责任矩阵与审计证据链.md。
- 来源摘要：resources/webpages/robot-ot-iec62443-governance-mapping-sources.md（SRC-01-0889～0893；复用SRC-01-0883）。
- 标准映射：ot-iec62443-control-domain-mapping-template.csv；RACI：ot-security-raci-responsibility-matrix-template.csv；证据索引：ot-security-audit-evidence-index-template.csv；适用性/偏差：ot-security-applicability-deviation-register-template.csv；发现整改：ot-security-audit-finding-remediation-template.csv。
- 流程图：resources/diagrams/robot-ot-iec62443-governance-evidence-chain.mmd；术语审查：resources/term-audits/2026-12-08-robot-ot-iec62443-governance-review.md。
- 离线审计器/测试：resources/tools/audit_robot_ot_governance.py、test_audit_robot_ot_governance.py。
- 映射按资产所有者(2-1)、服务商(2-4)、系统风险/区域通道(3-2)、系统级SR/SL-C(3-3)、产品SDL(4-1)、组件技术能力(4-2)和2-4评价方法(TS 6-1)区分角色与对象；不以高层映射冒充逐条符合性评估。
- SL-T、SL-C、SL-A和PLr/SIL严格区分；不以产品证书代替整机系统证据。未适用/部分适用必须记录理由、风险、补偿控制、审批、期限和复审触发。
- 证据验证必须检查范围、来源、时间、版本、完整性、存储位置和控制目标相关性；已验证证据要求验证者和完整性结果；整改关闭要求复测证据及独立复核。
- 未逐条核对受控标准全文，未进行认证/第三方审核/现场审计，未批准真实组织RACI；本轮只验证模板结构和元数据治理。研究游标56.157；01.01继续进行中，01.02尚未开始。


### 56.157 自动化验证结果
- GitHub Actions运行 **47863356800** / Job **146783047521**成功；Python 3.12语法编译通过；全流水线累计**225/225**测试通过，本轮新增**9/9**。
- 五份新模板的离线审计均返回`ok=true`、`errors=[]`；TBD占位引用被识别为未完成样例并给出警告，不被当成有效证据/符合性。
- 首轮CI发现TBD交叉引用被误当作真实引用而报错；已调整审计器只在实际填写引用时验证关联，不放宽真实引用校验。复跑成功。
- CI仅验证模板治理与证据关联门禁，不代表标准逐条符合、组织RACI已批准、第三方审核或现场审计已完成。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/47863356800。


## 56.158 机器人 OT 网络安全成熟度模型与路线图
- 专题：01.01_补充研究_56.158_机器人OT网络安全成熟度模型分阶段路线图与能力建设.md。
- 来源摘要：resources/webpages/robot-ot-maturity-roadmap-sources.md（SRC-01-0895～0897；复用SRC-01-0889及SRC-01-0883）。
- 成熟度维度：robot-ot-maturity-dimension-catalog-template.csv；现状评估：robot-ot-maturity-assessment-template.csv；路线图：robot-ot-security-roadmap-backlog-template.csv；阶段里程碑：robot-ot-maturity-milestone-template.csv；人员能力：robot-ot-cybersecurity-competency-matrix-template.csv。
- 流程图：resources/diagrams/robot-ot-maturity-roadmap-loop.mmd；术语审查：resources/term-audits/2026-12-08-robot-ot-maturity-review.md。
- 离线审计器/测试：resources/tools/audit_robot_ot_maturity.py、test_audit_robot_ot_maturity.py。
- 内部L0-L4是本项目原创评估刻度，不复制IEC 62443-2-1受控成熟度定义；NIST CSF 2.0成果分类、CISA CPG 2.0基础实践与成熟度等级不作机械换算。
- 证据不足为unknown，N/A需理由和批准；关键安全缺口不得被其他维度平均值抵消。路线图阶段仅为建议窗口，必须由组织按风险和资源批准。
- 成熟度不等于SL-T/SL-C/SL-A或PLr/SIL；未进行真实组织评估、现场测试或认证。研究游标56.158；01.01继续进行中，01.02尚未开始。


### 56.158 CI复核记录
- GitHub Actions运行47864516262 / Job 146787106659成功；Python 3.12语法编译通过；累计234/234测试通过，本轮新增9/9。
- 五份成熟度模板审计均ok=true、errors=[]。首轮YAML换行问题已修复，未放宽审计门禁。
- CI仅证明离线工具/模板治理通过，不代表真实组织评估或现场验证。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/47864516262。


## 56.159 机器人 OT 网络安全成熟度评估实操
- 专题：01.01_补充研究_56.159_机器人OT网络安全成熟度评估实操案例与结果分析.md。
- 来源：resources/webpages/robot-ot-assessment-practical-sources.md（SRC-01-0894、0898、0899；复用SRC-01-0883）。NIST SP 1301当前/目标Profile用于差距识别；CSF Tiers不与内部L0-L4换算；SP 800-82 Rev.4目前仍是IPD。
- 模板：robot-ot-assessment-evidence-register-template.csv、robot-ot-assessment-interview-observation-template.csv、robot-ot-assessment-scenario-cases-template.csv、robot-ot-assessment-finding-and-action-template.csv。
- 工具：resources/tools/audit_robot_ot_assessment.py、test_audit_robot_ot_assessment.py；流程图：resources/diagrams/robot-ot-maturity-assessment-practical-flow.mmd；术语审查：resources/term-audits/2026-12-08-robot-ot-assessment-practical-review.md。
- 案例A远程维护、B固件漏洞补丁、C备份恢复全部为虚构SIM数据；证据充分性E0-E3是本项目内部标记。未执行真实组织评估或现场验证。
- 评估必须留存来源、时间、样本、覆盖限制和复核信息；访谈不能独立作为执行证据；发现关闭必须复测并记录残余风险批准。
- 研究游标56.159；01.01继续进行中，01.02尚未开始。


### 56.159 CI复核记录
- GitHub Actions运行47865572173 / Job 146790855896成功；Python 3.12编译通过；19个测试套件累计242/242通过，本轮新增8/8。
- 四份新模板审计ok=true、errors=[]；三条SIM案例明确为虚构数据。首轮访谈证据字段schema缺失已修复并复跑成功。
- CI只验证离线审计工具/模板，不代表现场评估或功能安全验证。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/47865572173。


## 56.160 机器人OT成熟度指标量化、评分校准与管理层报告
- 专题：01.01_补充研究_56.160_机器人OT成熟度量化评分校准跨项目对标与管理层报告.md。
- 来源摘要：resources/webpages/robot-ot-maturity-metrics-management-report-sources.md；复用SRC-01-0886/0887（NIST SP 800-55 Vol.1/2）、SRC-01-0894/0898（NIST CSF Profiles/Tiers）、SRC-01-0883（NIST SP 800-82 Rev.3）；新增SRC-01-0900（NIST SP 800-53A Rev.5）。
- 五份模板：robot-ot-maturity-metric-definition-template.csv、robot-ot-maturity-metric-observation-template.csv、robot-ot-rating-calibration-sample-template.csv、robot-ot-cross-project-benchmark-profile-template.csv、robot-ot-management-dashboard-snapshot-template.csv。
- 流程图：resources/diagrams/robot-ot-maturity-metrics-calibration-reporting-flow.mmd；术语审查：resources/term-audits/2026-12-08-robot-ot-maturity-metrics-review.md。
- 离线审计器/测试：resources/tools/audit_robot_ot_maturity_metrics.py、test_audit_robot_ot_maturity_metrics.py。
- 评价分为成熟度、证据置信度/覆盖、风险/关键缺口三层；unknown不等于0或L0，分母为0时为N/A，硬门槛不可由平均分抵消。
- 指标保留完整分子/分母/范围/窗口/来源/排除规则；校准保留独立评分与裁决；跨项目共享需可比性审查、匿名化和授权；仪表盘报告unknown与关键缺口。
- 未开展真实组织指标采集、项目对标、生产伺服性能测量或合规审计；样例均为TBD/not_assessed/planned。

### 56.160 自动化验证结果
- 最终实现验证GitHub Actions运行 **47967408921** / Job **147144565204**成功；Python 3.12语法编译通过。
- 20个测试套件累计**254/254**测试通过，本轮新增指标/评分校准审计测试**12/12**通过。
- 五份新模板审计均`ok=true`、`errors=[]`；TBD占位数据没有被当作真实测量或对标记录。
- 校准审计同时单列双方unknown和单方unknown/N/A配对数，避免未评级样本被误纳入等级一致率。首轮运行 **47967171830** 暴露一个测试夹具问题：`TBD`为合法占位符，不能用来模拟真实未知指标引用；已将夹具改为`UNKNOWN-METRIC`并加强真实重复ID测试，最终复跑通过，未放宽审计规则。
- CI仅验证离线工具、模板结构和治理门禁，不代表生产环境已开展指标采集、组织成熟度评估、项目排名或功能安全验证。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/47967408921。


## 56.161 机器人OT成熟度指标自动采集、持续监测与风险闭环
- 专题：01.01_补充研究_56.161_机器人OT成熟度指标自动采集持续监测趋势分析与风险处置闭环.md。
- 来源摘要：resources/webpages/robot-ot-continuous-metrics-monitoring-sources.md；新增SRC-01-0901（NIST SP 800-137A）和SRC-01-0902（CISA等多国机构Foundations for OT Cybersecurity: Asset Inventory Guidance）；复用SRC-01-0888（NIST SP 800-137）、SRC-01-0883（NIST SP 800-82 Rev.3）和56.153的日志/检测/时间源。
- 六份模板：robot-ot-metric-telemetry-source-template.csv、robot-ot-metric-collection-run-template.csv、robot-ot-metric-data-quality-template.csv、robot-ot-maturity-trend-observation-template.csv、robot-ot-metric-anomaly-risk-triage-template.csv、robot-ot-monitoring-action-retest-template.csv。
- 流程图：resources/diagrams/robot-ot-continuous-metrics-monitoring-loop.mmd；术语审查：resources/term-audits/2026-12-08-robot-ot-continuous-monitoring-review.md。
- 离线审计器/测试：resources/tools/audit_robot_ot_continuous_monitoring.py、test_audit_robot_ot_continuous_monitoring.py。
- 原则：采集频率/数据质量阈值按系统和指标批准，不设行业默认值；只读/被动采集也评估负载和实时性；数据缺失/过期不能写成0或正常；趋势阈值必须有来源；自动控制动作不得仅因指标异常触发。
- 边界：未接入真实生产资产、SIEM/NDR/漏洞平台或日志，未部署Agent/探针、未执行现场采集/网络测试/伺服实时性测量/功能安全验证；所有模板为TBD/planned。

### 56.161 自动化验证结果
- GitHub Actions运行 **47980942203** / Job **147189823978**成功；Python 3.12语法编译通过。
- 21个测试套件累计**269/269**测试通过，本轮新增持续监测审计测试**15/15**通过。
- 六份新模板审计全部`ok=true`、`errors=[]`；均为待填规划示例，不代表真实监测运行。
- 首轮运行 **47980817502** 暴露趋势模板缺少action_reference列，以及部分测试断言与审计函数结果结构不一致；补齐schema/template并修正断言后复跑通过，未降低安全门禁。
- CI仅证明离线模板和审计逻辑通过，不代表已部署采集器、SIEM/NDR/Agent或已获得生产数据；没有执行网络扫描、伺服性能测试、故障注入或功能安全验证。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/47980942203。


## 56.162 机器人OT持续监测平台架构选型、数据管道与部署
- 专题：01.01_补充研究_56.162_机器人OT持续监测平台架构选型数据管道系统集成与部署实施方案.md。
- 来源摘要：resources/webpages/robot-ot-platform-architecture-selection-sources.md；新增SRC-01-0903（OpenTelemetry Collector Architecture）、0904（Agent-to-Gateway）、0905（OASIS MQTT 5.0）、0906（OPC UA Part 2 Security Model）、0907（Apache Kafka 4.4 Security）、0908（OpenSearch Security Analytics）、0909（InfluxDB 3 Core Retention/Downsampling）；复用SRC-01-0883、0901/0902。
- 七份模板：robot-ot-platform-component-selection-matrix-template.csv、robot-ot-platform-interface-zone-flow-template.csv、robot-ot-platform-integration-endpoint-template.csv、robot-ot-platform-capacity-sizing-template.csv、robot-ot-platform-deployment-readiness-template.csv、robot-ot-platform-integration-acceptance-test-template.csv、robot-ot-platform-architecture-decision-record-template.csv。
- ADR说明：resources/templates/robot-ot-platform-architecture-decision-record-template-notes.md；架构图：resources/diagrams/robot-ot-platform-reference-architecture.mmd；术语审查：resources/term-audits/2026-12-08-robot-ot-platform-architecture-review.md。
- 离线审计器/测试：resources/tools/audit_robot_ot_platform.py、test_audit_robot_ot_platform.py。
- 选型采用三种模式：轻量直连、DMZ消息缓冲、多站点事件流；是否引入Kafka/Kubernetes等由工作负载、跨区约束和团队运维能力决定。
- 容量公式显式使用EPS、有效载荷、实测存储放大因子、副本、保留、磁盘利用率、离线时间和缓存余量；上线门禁覆盖网络/身份/证书/备份恢复/去重重放/时钟/容量/漏洞/安全实时性/回退。
- 边界：未确定具体厂商产品/版本，未采购/部署/接入真实数据或生产网络，也未执行性能/HA/恢复/安全/伺服现场测试。

### 56.162 自动化验证结果
- GitHub Actions运行 **47999465563** / Job **147250769824**成功；Python 3.12语法编译通过。
- 22个测试套件累计**282/282**测试通过，本轮平台选型/部署审计测试**13/13**通过。
- 七份新模板审计均为`ok=true`、`errors=[]`；TBD行仅为模板占位符。
- 审计覆盖：选型必须项/证据、企业区至控制区直连、活动接口授权/证书/厂商支持、容量公式与输入约束、通过用例证据、生产准入就绪门禁、关键验收测试和ADR决策依据。
- 本轮容量公式按实测存储放大系数、复制系数与磁盘使用目标计算，不能以默认压缩率或产品宣传吞吐作为容量结论。
- CI只验证离线规则和模板，不代表已选定或采购平台、真实集成、生产部署、HA/断网恢复验证或伺服实时性/功能安全测试。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/47999465563。

## 56.163 机器人OT监测平台PoC验证与端到端集成测试体系

- 专题：01.01_补充研究_56.163_机器人OT监测平台PoC验证方案模拟数据源接口适配器与端到端集成测试体系.md。
- 来源摘要：resources/webpages/robot-ot-poc-validation-sources.md；新增SRC-01-0910～0914；复用SRC-01-0905、SRC-01-0883及56.162平台架构来源。
- 事件Schema：resources/schemas/robot-ot-canonical-event-v1.schema.json；合成样本：resources/datasets/robot-ot-poc-synthetic-fixture.jsonl。
- 数据流图：resources/diagrams/robot-ot-poc-validation-dataflow.mmd；术语审查：resources/term-audits/2026-12-08-robot-ot-poc-validation-review.md。
- 工具：resources/tools/generate_robot_ot_synthetic_telemetry.py、simulate_robot_ot_poc_pipeline.py、audit_robot_ot_poc.py；测试：test_generate_robot_ot_synthetic_telemetry.py、test_simulate_robot_ot_poc_pipeline.py、test_audit_robot_ot_poc.py。
- 八份CSV模板：robot-ot-poc-environment-register-template.csv、robot-ot-poc-synthetic-source-profile-template.csv、robot-ot-canonical-event-schema-register-template.csv、robot-ot-adapter-contract-test-template.csv、robot-ot-ingestion-e2e-test-case-template.csv、robot-ot-poc-failure-injection-matrix-template.csv、robot-ot-poc-acceptance-evidence-template.csv、robot-ot-poc-test-result-summary-template.csv。
- 设计重点：确定性注入正常/重复/乱序/时钟偏差/丢包/错误Schema；管道模拟去重、partial质量隔离、拒收、sequence_gaps统计、队列上限、断网缓存重放和三路逻辑分发。
- 安全门禁：所有数据明确标记SYNTHETIC/synthetic；适配器只读/被动/导出；拒绝控制写入/运动命令/方法调用；故障注入仅对本地文件和模拟状态。
- 边界：没有真实协议客户端、网络Broker、数据库或设备连接；进程内模拟不证明持久缓存、跨进程恢复、真实吞吐、伺服实时性或功能安全。


### 56.163 自动化验证结果
- GitHub Actions最终代码验证运行 **48007065922** / Job **147275725853**成功，验证代码提交b52a7d49c9809e478453558336520fa071ea7664；Python 3.12语法编译通过。
- 25个测试套件累计**308/308**通过；本轮新增合成数据生成器7/7、管道模拟器10/10、PoC审计器9/9，共**26/26**通过。
- 8份CSV模板和3条合成JSONL事件审计均ok=true、errors=[]；事件审计无重复告警；PoC审计结果明确control_write_count=0、network_calls=0。
- 最终代码验证运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48007065922。
- CI只证明离线模拟、Schema核心字段与治理门禁通过，不代表真实协议互操作、生产网络、Broker/数据库持久化、现场负载、伺服实时性或功能安全验证。

## 56.164 机器人OT监测平台PoC负载、性能与容量验收

- 专题：01.01_补充研究_56.164_机器人OT监测平台PoC负载模型性能基准时延吞吐资源测量与容量验收体系.md。
- 来源摘要：resources/webpages/robot-ot-poc-performance-benchmark-sources.md；新增SRC-01-0915～0919，复用SRC-01-0883和SRC-01-0910。
- 工具：resources/tools/benchmark_robot_ot_poc.py、test_benchmark_robot_ot_poc.py、audit_robot_ot_benchmark.py、test_audit_robot_ot_benchmark.py。
- 图与术语审查：resources/diagrams/robot-ot-poc-performance-measurement.mmd、resources/term-audits/2026-12-08-robot-ot-poc-performance-benchmark-review.md。
- 八份CSV模板：robot-ot-poc-workload-profile-template.csv、robot-ot-poc-benchmark-run-template.csv、robot-ot-poc-performance-metric-definition-template.csv、robot-ot-poc-resource-observation-template.csv、robot-ot-poc-capacity-model-input-template.csv、robot-ot-poc-performance-acceptance-gate-template.csv、robot-ot-poc-benchmark-evidence-manifest-template.csv、robot-ot-poc-performance-regression-template.csv。
- 口径：offered/received/accepted EPS分别报告；管道批处理墙钟时间、函数级校验延迟、CPU时间和tracemalloc内存分开；队列溢出、拒绝、重复、缺口不能隐去。
- 容量公式：日数据GB、保留存储、断网缓存、峰值带宽、断网积压和恢复排空时间；存储放大、协议开销、服务率、利用率等必须由目标环境实测/批准。
- 档位：ci_smoke/smoke/baseline/typical/burst/saturation/long_soak；CI仅跑ci_smoke。所有结果均SYNTHETIC/synthetic，不是平台产品或现场性能证据。
- 限制：无真实OTLP/MQTT/OPC UA通信、无Collector/Broker/数据库部署、无真实RSS/磁盘持久缓存/HA/重启恢复/现场吞吐、伺服实时性或功能安全测试。

### 56.164 自动化验证结果
- 最终GitHub Actions运行 **48013293184** / Job **147296176711**成功；验证代码提交 **b85a5f95eb8af99615c8db59ee8d6d982ba44326**；Python 3.12全部脚本编译通过。
- 全流水线 **27个测试套件、325/325测试通过**；本轮微基准/容量单测7/7，性能证据审计单测10/10。
- 八份性能/负载/容量CSV模板审计均为ok=true、errors=[]；CI自动生成100条合成输入的本机微基准JSON报告，报告审计ok=true。
- 审计报告声明classification=SYNTHETIC、evidence_class=synthetic、measurement_scope=local_process_microbenchmark、production_performance_claim=false、network_calls=0、control_write_count=0。
- 容量恢复排空时间测试的预期值由错误的14,400秒修正为正确的28,800秒（积压量1,440,000事件/(服务率150EPS−持续输入100EPS)）；没有修改容量公式。
- CI只验证本机合成数据和Python进程内模拟，不代表Collector/Broker/数据库真实吞吐、网络/协议时延、进程RSS、持久化队列、WAL、跨进程恢复、HA、现场伺服实时性或功能安全验证。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48013293184。


## 56.165 机器人OT监测PoC基准可复现性、环境指纹与性能回归比较

- 专题：01.01_补充研究_56.165_机器人OT监测PoC基准可复现性环境指纹与性能回归比较.md。
- 来源摘要：resources/webpages/robot-ot-poc-benchmark-reproducibility-sources.md；新增SRC-01-0920～0921，复用56.164的OpenTelemetry/Prometheus方法来源。
- 工具：resources/tools/compare_robot_ot_benchmarks.py；测试：resources/tools/test_compare_robot_ot_benchmarks.py。
- 基准增强：benchmark_robot_ot_poc.py现记录工作负载SHA-256指纹、环境SHA-256指纹、执行代码revision/CI运行ID；环境清单包含Python实现/版本、OS平台/内核、机器/处理器、逻辑CPU和进程CPU affinity。
- 比较器：校验SYNTHETIC来源、local_process_microbenchmark作用域、无网络/控制写入、重复数/样本量和指纹；比较批次墙钟、received/accepted EPS、CPU、tracemalloc和单事件校验p50/p95/p99。
- 可比性：基准版本、工作负载与环境指纹一致才执行描述性对比；代码revision允许不同并披露。对比结果仅REVIEW_REQUIRED；指纹不一致则INCOMPARABLE。
- 决策门禁：相对变化不是统计显著性；不计算t检验/置信区间，不定义行业通用SLO。只有批准阈值来源和人工责任审查后才可作验收决定；审计器禁止无阈值来源的pass/accepted。
- 新增模板：resources/templates/robot-ot-poc-benchmark-comparison-template.csv；56.164回归模板增加报告哈希/指纹/比较方法/阈值来源字段。
- 图与术语审查：resources/diagrams/robot-ot-poc-benchmark-comparison-flow.mmd；resources/term-audits/2026-12-08-robot-ot-poc-benchmark-comparability-review.md。
- CI：同一runner、相同seed/profile生成两份基准报告并运行比较器；编译和新增单测纳入servo-safety-timing-audit.yml。
- 边界：只比较本机Python合成微基准；环境指纹仅覆盖已采集字段，不证明物理环境完全等价；未执行真实OT协议、网络、Broker/数据库、真实硬件、伺服实时性、生产SLO或功能安全验证。


### 56.165 自动化验证结果

- GitHub Actions运行 **48018929623** / Job **147314840786**成功；Python 语法编译步骤通过。
- 全流水线 **28个测试套件、336/336测试通过**；本专题新增基准/审计/比较测试均通过。
- 同一CI runner生成两份100条SYNTHETIC基准报告，比较器输出comparable=true、8项指标和REVIEW_REQUIRED；未输出自动验收通过。
- 八份既有性能模板及回归模板审计均ok=true、errors=[]；本轮新增比较模板保持待填表头，不伪造真实运行记录。
- CI只证明本机Python合成微基准、报告指纹和比较治理逻辑通过；不代表真实平台/网络/协议/现场设备性能或伺服安全验证。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48018929623。


## 56.166 机器人OT监测PoC基准噪声、重复性与长期稳定性

- 专题：01.01_补充研究_56.166_机器人OT监测PoC基准噪声重复性运行稳定性与长期统计分析.md。
- 来源摘要：resources/webpages/robot-ot-poc-benchmark-noise-stability-sources.md；新增SRC-01-0922（NIST/SEMATECH Measurement Process Characterization）、SRC-01-0923（Google Benchmark User Guide）；复用SRC-01-0920（pyperf 2.11.0）。
- 基准升级到v1.2：每次重复运行保留wall_seconds、cpu_seconds、tracemalloc峰值、received/accepted EPS和质量计数；记录started_at_utc。
- 噪声观察：尽力记录Linux load average、runnable_threads、进程voluntary/nonvoluntary context-switch deltas；快照位于计时区间之外，不可用字段为null。load average是主机级调度线索，不是CPU利用率。
- 新工具：resources/tools/analyze_robot_ot_benchmark_stability.py；测试：resources/tools/test_analyze_robot_ot_benchmark_stability.py。
- 统计：会话内mean/median/sample SD/CV/MAD/normalized MAD/robust CV/nearest-rank p50/p90/p95/p99、趋势斜率和modified-z-score潜在异常值候选；跨会话先保留每次会话中位数再分析长期趋势。
- 异常值不自动删除；样本不足标记INSUFFICIENT_SAMPLE；达到筛查量后仍为REVIEW_REQUIRED。默认每会话10次重复、跨日期5个会话，仅为可配置的项目内筛查默认值，不是行业标准或统计保证。
- 历史分析要求benchmark version、workload fingerprint、environment fingerprint、code revision相同；代码变更使用56.165对照流程或另建历史组。
- 新增CSV模板resources/templates/robot-ot-poc-benchmark-stability-template.csv；扩展benchmark审计器和单测；新增稳定性流程图和术语审查。
- CI使用两份短时ci_smoke报告验证原始数据、比较和分析器流程；该测试样本会被明确标记为INSUFFICIENT_SAMPLE，不能宣称长期稳定性。
- 边界：仅SYNTHETIC本机Python进程基准；未执行真实长稳、Collector/Broker/数据库、网络、物理设备、真实RSS、热节流、CPU频率、伺服实时性或功能安全测试。


### 56.166 自动化验证结果

- GitHub Actions运行 **48030984501** / Job **147355607733**成功；Python语法编译步骤通过。
- 全流水线 **29个测试套件、352/352测试通过**。
- 双报告性能比较结果：comparable=true、decision=REVIEW_REQUIRED；稳定性分析结果：session_count=2、analysis_status=INSUFFICIENT_SAMPLE。
- 新增稳定性模板与既有性能/回归模板审计全部ok=true、errors=[]。
- CI短时ci_smoke只验证统计工具/证据门禁，不代表完成10次重复/5个会话长期稳定性试验或真实平台测量。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48030984501。


## 56.167 机器人OT监测PoC基准环境控制、Soak测试与资源退化分析

- 专题：01.01_补充研究_56.167_机器人OT监测PoC基准测试环境控制Soak测试与资源退化分析.md。
- 来源摘要：resources/webpages/robot-ot-poc-soak-resource-sources.md；新增SRC-01-0924～0926（Linux Kernel PSI、cgroup v2、/proc官方文档），复用pyperf/NIST/OTel方法资料。
- 新增只读资源采集：resources/tools/robot_ot_resource_observation.py；采集进程VmRSS/VmHWM、进程I/O、系统与cgroup PSI、cgroup v2 cpu.stat/cpu.stat.local节流、内存/OOM/I/O计数及部分CPU/内存/PID限制；平台/权限/内核不支持时保持null。cpu.stat.local用于补充祖先cgroup限额继承的节流时间。
- 基准逐次测量新增资源观测前后快照；观测在计时窗口外。tracemalloc、RSS、cgroup memory.current/peak、进程I/O分别保留，不混为单一资源数。
- 新增Soak执行器resources/tools/run_robot_ot_benchmark_soak.py：固定seed/配置，在一个进程中循环进行合成基准批次，支持目标时长/轮数上限/轮间隔，记录每轮吞吐、质量计数和资源快照。
- 新增退化分析器resources/tools/analyze_robot_ot_benchmark_soak.py：分周期计算EPS、RSS、cgroup memory、PSI趋势，统计进程I/O差值、CPU throttled_usec与OOM事件增量；可选阈值仅添加review flag。
- 状态门禁：周期数不足输出INSUFFICIENT_SAMPLE；足够仍为REVIEW_REQUIRED；没有自动PASS/STABLE。默认10周期为本项目内部可配置筛查值，不是行业标准或统计保证。
- 新增resources/tools/audit_robot_ot_soak.py、Soak run CSV模板、资源采集/Soak/分析/审计四类测试、资源流转图和术语/证据边界审查。
- 环境控制指导覆盖CPU亲和性/隔离、频率/温度、NUMA、内存与cgroup配额、存储I/O、后台任务和虚拟机宿主争用。工具本身不写sysfs/cgroup、不改调度策略/频率、不向设备或网络发送流量。
- CI新增最多2轮短时SYNTHETIC Soak smoke，最低分析周期数10，应输出INSUFFICIENT_SAMPLE；CI只验证逻辑和证据门禁，不代表小时/天级Soak或现场测量。
- 边界：无真实OTLP/MQTT/OPC UA、Collector/Broker/数据库、网络、WAL/HA、物理伺服、实时控制或功能安全测试。


### 56.167 自动化验证结果

- GitHub Actions运行 **48046458267** / Job **147408775314**成功；Python语法编译通过；全流水线 **33个测试套件、374/374测试通过**。
- Soak smoke最多2轮，实际运行2轮/约0.01447秒，pipeline结果passed，工作负载/环境指纹未漂移；分析器按10轮最低样本数输出INSUFFICIENT_SAMPLE，decision=REVIEW_REQUIRED，review_flag_count=0。
- Soak模板、报告和分析审计均通过；基准比较器comparable=true/REVIEW_REQUIRED，原稳定性分析仍为INSUFFICIENT_SAMPLE。
- CI仅证明合成短时Soak工具链和证据门禁通过；不是小时/天级长稳运行、真实平台/网络/设备性能、伺服实时性或功能安全验证。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48046445092。


## 56.168 机器人OT监测PoC故障注入、进程重启恢复与队列持久化验证

- 专题：01.01_补充研究_56.168_机器人OT监测PoC故障注入进程重启恢复与队列持久化验证.md。
- 来源摘要：resources/webpages/robot-ot-durable-queue-recovery-sources.md；新增SRC-01-0927～0930（SQLite WAL/synchronous、OpenTelemetry Collector Resiliency/File Storage Extension）。
- 新增本机持久化队列原型：resources/tools/robot_ot_durable_queue.py；SQLite WAL + synchronous FULL，pending/leased/acked状态、attempt计数、lease token/expiry和ACK状态。
- 新增故障注入演示器：resources/tools/simulate_robot_ot_durable_queue_recovery.py；覆盖未提交enqueue、提交后领取、sink副作用后ACK前、ACK提交后四个子进程异常退出窗口。
- 恢复语义：lease过期回收、attempt增加、ACK token fencing、稳定event_id幂等sink。明确at-least-once重投；sink副作用与ACK存在独立事务窗口，不宣称端到端exactly-once。
- 新增审计工具resources/tools/audit_robot_ot_durable_queue.py；模板robot-ot-durable-queue-recovery-evidence-template.csv、robot-ot-durable-queue-fault-injection-matrix-template.csv；队列和审计测试、恢复流程图和术语审查。
- 边界：本机SQLite同机模型，不是分布式Broker；os._exit仅为进程级突然终止，不是内核/OS崩溃、断电或存储设备故障；没有真实OT协议、Collector、file_storage、网络、数据库、HA、物理设备或功能安全测试。


### 56.168 自动化验证结果

- GitHub Actions运行 **48052488310** / Job **147429487717**成功；Python语法编译通过；全流水线 **35个测试套件、386/386测试通过**。
- 故障演示确认SQLite WAL与synchronous FULL（PRAGMA值2）；覆盖未提交enqueue事务退出、领取后进程退出、sink副作用后ACK前退出、ACK提交后退出四类场景。
- 演示器5项断言全部为true：未提交事务回滚、已领取消息lease回收并成功重投、sink幂等重投、ACK提交后保持acked、完整性检查全部通过；故障报告及证据模板审计ok=true。
- 本地演示的重复投递窗口保留at-least-once语义；幂等sink仅证明同一event_id下模拟副作用不重复，不构成跨系统端到端exactly-once。
- CI只证明本机SQLite WAL模型与用户态进程异常退出逻辑通过；不是断电/文件系统/存储硬件、真实Collector/Broker/HA、生产数据库、机器人伺服或功能安全验证。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48052488310。


## 56.169 机器人OT持久化队列存储韧性

- 专题：01.01_补充研究_56.169_机器人OT持久化队列磁盘容量WAL检查点完整性检测与备份恢复验证.md。
- 来源摘要：resources/webpages/robot-ot-storage-resilience-sources.md；新增SRC-01-0931～0935，复用SRC-01-0927及SRC-01-0929/0930。
- 工具：resources/tools/robot_ot_storage_resilience.py、run_robot_ot_storage_resilience.py、audit_robot_ot_storage_resilience.py；测试：test_robot_ot_storage_resilience.py、test_audit_robot_ot_storage_resilience.py。
- 故障矩阵与证据模板：resources/templates/robot-ot-storage-resilience-fault-matrix-template.csv、robot-ot-storage-resilience-evidence-template.csv；流程图和术语审查已归档。
- 验证点：SQLite max_page_count触发有界SQLITE_FULL；reader pinning下PASSIVE checkpoint；读事务释放后TRUNCATE；Online Backup API、SHA-256、损坏副本识别和独立恢复。
- 安全边界：只使用一次性临时数据库，未填充宿主机磁盘；网络调用/控制写入均为0。max_page_count不是实际文件系统ENOSPC；损坏只注入副本文件头；本地备份不代表异地灾备或RPO/RTO达标。
- 本CI只验证SYNTHETIC本地SQLite软件行为，不代表真实Collector/bbolt、磁盘/文件系统、掉电、HA、网络、机器人伺服或功能安全测试。
- 最终CI：run **48058314322** / Job **147449502160** success；37个测试套件 **398/398** 通过；新增两组测试7/7、5/5通过，11项演示断言及模板审计均通过。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48058314322。


## 56.170 机器人OT持久化队列容量规划与运维控制

- 专题：01.01_补充研究_56.170_机器人OT持久化队列容量规划数据保留磁盘告警背压降级与运维验收闭环.md。
- 来源摘要：resources/webpages/robot-ot-storage-operations-sources.md；新增SRC-01-0936～0943，复用SQLite WAL与OTel resiliency/file_storage资料。
- 工具：resources/tools/robot_ot_storage_operations.py、run_robot_ot_storage_operations.py、audit_robot_ot_storage_operations.py；测试：test_robot_ot_storage_operations.py、test_audit_robot_ot_storage_operations.py。
- 新增Prometheus告警示例：resources/prometheus/robot-ot-storage-capacity-alerts.example.yaml；5份CSV容量、保留、运维证据、Runbook、阈值模板。
- 模型覆盖容量公式、文件系统bytes/inodes、queue/WAL/backup指标、保留/归档、压力状态、非阻塞采样与拒收、priority reserve耗尽升级、队列恢复排空和Prometheus告警规则。
- 安全边界：所有逻辑为SYNTHETIC；无实际statvfs/volume读写、文件清理/VACUUM/轮转、Prometheus/Collector/网络部署或控制写入；priority reserve仅为逻辑预算，不能当作物理独立空间或功能安全保证。
- 最终CI：run **48064280065** / Job **147470087029** success；39个测试套件 **415/415** 通过；本专题新增单测12/12、审计单测5/5通过，13项审计检查与4份CSV模板schema通过。Prometheus规则样例仅做文本检查，未运行promtool。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48064280065。


## 56.171 机器人OT持久化队列生产准入与恢复演练

- 专题：01.01_补充研究_56.171_机器人OT持久化队列生产准入RPO_RTO恢复演练与运维交付验收.md。
- 来源摘要：resources/webpages/robot-ot-production-recovery-sources.md；新增SRC-01-0944～0948，复用SRC-01-0929。
- 工具：resources/tools/robot_ot_production_readiness.py、run_robot_ot_production_readiness.py、audit_robot_ot_production_readiness.py；两组时间计算/门禁/审计测试。
- 6份模板：生产准入门禁矩阵、恢复演练计划、RPO/RTO证据、运维交接、风险接受、发布决策。
- 核心口径：RPO/RTO/backlog drain分别计量；恢复证据分别报告丢失事件、序号缺口、重复投递、重复下游副作用。时间戳需时区和可靠时钟证据。
- 生产门禁：16项required gates；缺项或关键项失败为NO_GO；critical不得豁免；non-critical waiver需要risk owner/approver/expiry；脚本永不签发生产发布授权。
- 边界：本轮所有数据与证据均为SYNTHETIC；没有真实生产OT/机器人恢复演练，不代表任何生产RPO/RTO达标。
- 最终CI：run **48066592043** / Job **147478096081** success；41个测试套件 **432/432** 通过；新增12/12核心测试、5/5审计测试及5份模板schema通过。RPO/RTO/drain规则与GO/NO_GO/CONDITIONAL_GO策略演示通过，但不授权生产发布。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48066592043。

## 56.172 机器人 OT OpenTelemetry Collector file_storage/bbolt 集成与恢复演练

- 专题：01.01_补充研究_56.172_机器人OT_OpenTelemetry_Collector_file_storage_bbolt集成与隔离预生产恢复演练.md。
- 来源摘要：resources/webpages/robot-ot-file-storage-integration-sources.md；新增SRC-01-0949～0952；复用SRC-01-0946。
- 配置：resources/collector/robot-ot-file-storage-smoke.yaml，固定Contrib v0.166.0；file_storage/bbolt、fsync=true、单DB max_size 64MiB、queue_size 64 requests，均是CI smoke参数。
- 工具：resources/tools/run_otelcol_filestorage_restart_smoke.py、audit_robot_ot_filestorage_integration.py、test_audit_robot_ot_filestorage_integration.py。
- 验证思路：官方发行物SHA-256校验、Collector validate、8条合成OTLP日志在sink离线时入队、SIGKILL、同目录重启、本机sink重新送达并检查重复/缺失；不能等同断电/存储故障或端到端exactly-once。
- 5份模板：版本兼容、集成证据、恢复演练、备份恢复、运维验收；配套Mermaid恢复时序与术语审查。
- 关键边界：file_storage上游状态为Beta；max_size是每个bbolt DB上限，不是volume总额；recreate可能以空库替换损坏数据库；compaction需单独评估；持久卷不等于备份。
- 隔离预生产及生产验收仍待执行：真实卷、fsync/快照、ENOSPC/inode/quota、损坏副本、独立备份恢复、compaction、长断网、目标RPO/RTO、OT/功能安全审批。
- 本轮没有实体机器人、现场OT网络或生产控制路径接入；所有CI输入为SYNTHETIC。
- CI验证：run **48086870596** success；42个测试套件439/439通过；真实Contrib v0.166.0软件级SIGKILL/restart smoke 8/8 unique delivery、0重复、0缺失；模板和报告审计通过。隔离预生产仍未执行。运行：https://github.com/rexyll/RobotServoSystem/actions/runs/48086870596。


## 56.173 机器人 OT Collector file_storage 停机备份与独立目录恢复验证

- 专题：01.01_补充研究_56.173_机器人OT_Collector_file_storage停机备份与独立目录恢复验证.md。
- 执行器：resources/tools/run_otelcol_filestorage_backup_restore_smoke.py；复用56.172固定Collector配置和Contrib v0.166.0真实发行二进制。
- 关键流程：向sink离线的Collector提交8条SYNTHETIC日志；SIGTERM并确认exit 0；停机后复制源bbolt目录；逐文件比较源/备份/恢复副本SHA-256；启动仅使用恢复副本的Collector；打开测试sink并核对8条唯一导出请求。
- 审计：resources/tools/audit_robot_ot_filestorage_backup_restore.py、test_audit_robot_ot_filestorage_backup_restore.py；模板robot-ot-file-storage-backup-restore-software-smoke-template.csv。
- 边界：源/备份/恢复目录位于同一CI主机临时目录，独立故障域=false；只证明停机目录复制副本可由同版Collector恢复，不证明在线快照、断电耐久性、物理磁盘/文件系统故障、异地备份、HA或生产RPO/RTO。
- 来源复用SRC-01-0949、0945、0948、0946和0952，不重复登记。
- CI验证：run **48097321137**（#213）整体success；43个unittest套件 **449/449** 通过；真实Contrib v0.166.0停机备份/恢复 smoke 成功，SIGTERM exit 0、源/备份/恢复manifest一致、8/8唯一payload送达、0重复/0缺失，源及备份副本保持不变。Artifact **16184881516**；独立故障域及生产发布授权均为false。CI：https://github.com/rexyll/RobotServoSystem/actions/runs/48097321137。


## 56.174 机器人 OT Collector file_storage 隔离预生产卷与快照准入矩阵
- 专题：01.01_补充研究_56.174_机器人OT_Collector_file_storage隔离预生产卷与快照准入矩阵.md。
- 工具与测试：resources/tools/audit_robot_ot_filestorage_staging_readiness.py、test_audit_robot_ot_filestorage_staging_readiness.py。
- 四份CSV：robot-ot-filestorage-staging-volume-profile-template.csv、robot-ot-filestorage-snapshot-test-plan-template.csv、robot-ot-filestorage-failure-domain-template.csv、robot-ot-filestorage-restore-evidence-template.csv。
- 设计重点：目标卷/PV/PVC/CSI volume映射、OS/内核/文件系统/mount options/fsync/容量/inode/quota/权限盘点；crash-consistent与application-consistent分类；quiesce窗口与多卷组快照；恢复到独立卷后验证bbolt、事件ID、序列缺口、重复投递/副作用和队列排空；故障域身份/删除管理/不可变备份审查。
- 来源：新增SRC-01-0953～0955（NIST SP 1339 OT备份指南、Kubernetes CSI Snapshot/Group Snapshot、bbolt一致性备份API）；复用SRC-01-0946、0949。
- 边界：CI仅做模板与策略审计，输出DESIGN_ONLY/PREPARATION_ONLY；不访问真实存储、Kubernetes/CSI API、Collector或OT网络，不创建快照、不修改卷、不授权生产。


### 56.174 自动化验证结果
- 最终GitHub Actions run **48100370671**（#217）整体success；44个测试套件 **471/471** 通过；本专题22/22审计与准入测试通过，ResourceWarning=0。
- CLI输出 PREPARATION_ONLY，12项计划场景全部NOT_EXECUTED、preproduction_execution_count=0、errors=[]，production_release_authorized=false；已填写的volume profile、failure-domain和restore-evidence记录也纳入逐行审计。
- 既有固定Contrib v0.166.0发行版软件级Collector集成/备份恢复smoke重验通过；每条链路8/8 unique delivery、duplicates=0、missing=0。Artifact **16186935400**。CI：https://github.com/rexyll/RobotServoSystem/actions/runs/48100370671。
- 仅为CI软件级/合成数据/审计规则验证；未连接目标卷、CSI/存储平台、生产OT或实体机器人，不代表快照一致性、独立故障域、隔离预生产或生产恢复已通过。


## 56.175 Linux目标卷文件系统与挂载点只读盘点
- 专题：01.01_补充研究_56.175_Linux目标卷文件系统与挂载点只读盘点工具.md。
- 工具：resources/tools/inspect_robot_ot_storage_mount_readonly.py；测试：resources/tools/test_inspect_robot_ot_storage_mount_readonly.py（11项）。
- JSON Schema：resources/schemas/robot-ot-readonly-storage-host-inventory-v1.schema.json。
- 采集：OS/kernel/architecture、目标目录realpath和设备major:minor、当前process mount namespace最长匹配mountinfo、filesystem/mount options、statvfs bytes/inodes、目录owner/mode及当前进程权限检查。
- 输出约束：报告目录必须在目标目录外且位于不同st_dev设备，0600权限、独占新建、不覆盖旧证据；这不代表独立故障域。
- 限制：不做写探针/改权限/挂载更改/网络访问；quota、CSI/provider、Collector service identity、fsync durability与快照语义显式保持UNKNOWN。
- 来源：SRC-01-0956 Python os.statvfs、SRC-01-0957 Linux mountinfo；复用SRC-01-0953/0954/0949。

### 56.175 自动化验证结果
- 最终CI run **48102456801**（#221）整体success；45个测试套件 **482/482** 通过；本专题 **11/11**，ResourceWarning=0。
- 同设备报告目录被拒绝；不同设备报告目录通过O_EXCL新建测试。Collector软件级两条smoke链路均8/8 unique delivery、duplicates=0、missing=0；Artifact **16185962436**。CI：https://github.com/rexyll/RobotServoSystem/actions/runs/48102456801。
- 仅为CI临时环境/合成mountinfo的软件级测试；没有实际目标主机盘点、真实卷/CSI/快照/fsync或OT生产验证。


## 56.176 Kubernetes CSI持久卷与VolumeSnapshot离线只读盘点
- 专题：01.01_补充研究_56.176_Kubernetes_CSI持久卷与VolumeSnapshot离线只读盘点适配器.md。
- 工具：resources/tools/audit_robot_ot_csi_inventory.py；测试：resources/tools/test_audit_robot_ot_csi_inventory.py（17项）。
- JSON Schema：resources/schemas/robot-ot-csi-inventory-report-v1.schema.json；证据模板：resources/templates/robot-ot-csi-inventory-evidence-template.csv。
- 输入：PVC/PV/StorageClass/CSIDriver/CSINode为必需离线JSON；Pod、VolumeSnapshot/Content/Class、GroupSnapshot对象与CRD为可选。
- 关联：PVC/PV claimRef、StorageClass provisioner、CSI driver与CSINode注册、Pod mountPath、VolumeSnapshot/Content/Class。
- 脱敏：backend handles SHA256、class参数值省略、敏感参数键名脱敏、CSINode nodeID与Pod env/command/私有registry路径不导出；不读取Secret。
- 边界：不运行kubectl、不连接Kubernetes/CSI、不修改集群；readyToUse非application consistency，CRD/CSIDriver非完整driver RPC能力证明；输出INVENTORY_ONLY_NO_READINESS_VERDICT。

### 56.176 自动化验证结果
- 最终代码CI run **48105403757**（#224）整体success；46个测试套件 **499/499** 通过；本专题 **17/17**，ResourceWarning=0。
- 两条既有Collector软件级smoke各自8/8送达、0重复、0缺失；Artifact **16187188474**。CI：https://github.com/rexyll/RobotServoSystem/actions/runs/48105403757。
- CI使用fixture JSON与合成对象；没有真实Kubernetes API、CSI RPC、volume/snapshot或OT网络验证。


## 56.177 Linux主机与Kubernetes CSI跨层证据关联审计
- tools/audit_robot_ot_host_csi_correlation.py、tools/test_audit_robot_ot_host_csi_correlation.py：离线关联56.175主机报告、56.176 CSI报告与显式CSV映射。
- schemas/robot-ot-host-csi-correlation-report-v1.schema.json：跨层关联报告结构。
- templates/robot-ot-host-csi-mount-mapping-template.csv：PVC/PV、Pod/节点/容器挂载与主机目标卷之间的人工证据映射。
- webpages/robot-ot-host-csi-correlation-sources.md、diagrams/robot-ot-host-csi-correlation-flow.mmd、term-audits/2026-12-09-robot-ot-host-csi-correlation-review.md。
- 严禁将容器volumeMount.mountPath等同宿主机路径；必须提供独立节点身份、CRI/CSI/host mount mapping证据引用。工具不验证引用内容，不给出生产准入判定。


### 56.177 自动化验证结果
- 最终CI run **48107960665**（#226）整体success；47个测试模块 **527/527** 通过，本专题 **28/28**，ResourceWarning=0。
- Collector Contrib v0.166.0发行版SHA-256校验成功；SIGKILL/restart与SIGTERM备份恢复软件级smoke各自8/8 unique delivery、0重复、0缺失；Artifact **16189056550**。
- 仅为GitHub runner软件级验证；未执行目标节点/CRI/CSI/存储或OT现场验证。


## 56.178 Linux 节点容器进程与挂载命名空间只读证据采集
- tools/capture_robot_ot_node_mount_evidence.py、tools/test_capture_robot_ot_node_mount_evidence.py：只读采集 PID 1 及目标容器 PID 的 mountinfo、root 路径 stat、namespace 身份 hash、process starttime 和 cgroup 候选 ID hash。
- schemas/robot-ot-node-mount-observation-v1.schema.json：采集报告结构。
- templates/robot-ot-node-mount-capture-evidence-template.csv：采集记录、进程身份、节点身份与证据引用登记。
- webpages/robot-ot-node-mount-capture-sources.md、diagrams/robot-ot-node-mount-capture-flow.mmd、term-audits/2026-12-09-robot-ot-node-mount-capture-review.md。
- 必须由授权运维提供 CRI PID 与 Pod UID 证据、PID1 host 身份、host/container mount 映射证据；采集器不连接 CRI socket、不执行 kubectl/crictl、不进入 namespace。


### 56.178 自动化验证结果
- CI #229（run 48112816093）整体成功；48 个测试模块 558/558 通过，本专题 31/31，ResourceWarning=0。
- Collector Contrib v0.166.0 SHA-256 校验通过；SIGKILL/restart 与 SIGTERM 停机备份/restore 两条软件 smoke 均 8/8 唯一送达、0 重复、0 丢失；Artifact 16191945871。
- #228 的 procfs UID/GID fixture 分隔符问题已修复并由 #229 复验。无真实节点/CRI/CSI现场访问。


## 56.179 Linux节点采集结果与跨层关联统一证据接口
- 工具仍使用 tools/audit_robot_ot_host_csi_correlation.py，现要求56.175 host report、56.176 CSI report、56.178 node report与扩展mapping CSV四层输入。
- CSI离线适配器新增Pod UID及volumeMount.mountPropagation字段；mapping模板新增Pod/进程/namespace/mount ID/device/机器hash及node report SHA-256。
- 新增JSON Schema：resources/schemas/robot-ot-host-csi-node-correlation-report-v1.schema.json。
- 专题：01.01_补充研究_56.179_Linux节点采集结果与跨层关联统一证据接口.md。
- 不匹配/缺失节点采集报告、Pod UID、container ID hash、PID starttime、namespace、mount/device、证据引用或报告digest时，不得判定为MATCHED_RECORDED_EVIDENCE。
- 不授予生产准入，不验证证据引用内容或真实runtime/CSI行为。


- CI #231（run 48115010485）已暴露新接口初始迭代的两项问题：缺少re导入，以及mapping CSV字段清单漏列container_mount_read_only。已补齐，并将CSV观察时间也纳入host/CSI/node三份报告的最大时间偏差计算；Collector smoke job在#231已成功。
- 56.179 新增验证用例覆盖readOnly和CSI mountPropagation不一致；待后续CI完整复验后记录最终测试总数与Artifact。


### 56.179 自动化验证结果
- GitHub Actions #232（run 48115335134）整体成功；48个测试模块 **570/570**，56.179四层关联器40/40、56.176 CSI盘点17/17、56.178节点采集31/31，ResourceWarning=0。
- Collector Contrib v0.166.0 SHA-256校验通过；两条软件级smoke各8/8唯一送达、0重复、0丢失；Artifact **16190814476**。
- #231中发现的re导入、CSV readOnly列缺失及三报告时间窗遗漏已修复并由#232复验。无真实Node/CRI/CSI或OT现场验证。

- 2026-12-09推进56.182：新增离线证据保管链账本、密钥状态机、RFC 3161/Rekor/WORM外部证据关联；新增25项专题单测，`--require-complete`对未外部验证的时间戳/WORM记录执行阻断，未调用TSA/Rekor/云API，生产发布仍禁止。


- 56.182单一任务游标已合并；最终CI #249通过，保管链审计专项25/25，`--require-complete`对未外部验证的时间戳和WORM记录执行阻断。

- 56.182文档一致性提交经CI #250（48220874712）整体复核成功；专题测试25/25，未增加现场验证。

- 56.182来源去重、25项测试数字和章节游标修订由GitHub Actions CI #251（run **48222259459**，commit `e4f98cbf3c3471944522704cc53f567ea02d910e`）整体复核成功；test与collector-integration-smoke两个job成功，52次unittest运行累计652次测试执行记录，56.182专项25/25（重复执行两次）；Collector两条软件级smoke均8/8送达、0重复、0丢失。Artifact **16246825621**（SHA-256 `64f2dec73305737e0dec0de4973644fbe64c2c603394cc261c2147117c3a938d`）；CI：https://github.com/rexyll/RobotServoSystem/actions/runs/48222259459。


- 2026-12-09 完成56.183核心术语跨批次深度一致性复核：48项核心词条、全局1,407项词库；33个来源ID全部可解析，关联ID无悬空；修复符号/别名/来源重复及调节时间层级碰撞。审查报告位于`resources/term-audits/2026-12-09-core-terms-deep-consistency-audit.md`，专题文档为`01.01_补充研究_56.183_核心术语定义范围别名与来源质量跨批次深度一致性复核.md`。01.01仍进行中；01.02未开始。


- 2026-12-09完成56.184机器人伺服生命周期、分层就绪与受控停机术语治理：复核RBS-TERM-1146～1164共19项；区分systemd服务就绪、ROS 2节点/硬件组件生命周期、EtherCAT状态、CiA 402驱动状态、反馈/轴/运动任务就绪；修订19项E0定义、来源、备注和关联关系，清除abbreviation误填，为14条空source_id记录补齐来源。全局source_id空缺由34降为20；详见`resources/term-audits/2026-12-09-servo-lifecycle-readiness-shutdown-semantic-review.md`及56.184专题文档。01.01仍进行中，01.02未开始。


- **56.185 编码器、回零与机械参考点术语治理**：交叉审查RBS-TERM-1167、1172、1174、1175、1180、1182、1183；处理1181/1189 Joint Zero Offset重复记录。新增SRC-01-0985～0990；专题文档为`01.01_补充研究_56.185_编码器回零与机械参考点术语治理.md`，审查报告与来源摘要位于resources对应目录。01.01继续进行中，01.02未启动。


## 56.186 校准参数估计与标定验证术语（2026-12-09）
- 01.01_补充研究_56.186_校准参数估计与标定验证术语治理.md：参数辨识、状态可观测性、构型、残差、WLS/鲁棒估计、协方差、TCP/Base/Hand-Eye和独立验证。
- resources/term-audits/2026-12-09-calibration-parameter-estimation-semantic-review.md：0929、0888及1191～1205语义/数学/来源/ID审查。
- resources/webpages/robot-calibration-parameter-estimation-sources.md：SRC-01-0991～0997来源摘要。
- resources/diagrams/robot-calibration-parameter-estimation-workflow.mmd：构型设计至估计、协方差和独立验证。
- 更新术语CSV及历史映射；1191保留ID并映射至0929。未运行CI或实机标定。
- 游标56.186；01.01进行中，01.02未开始。


## 56.187 机器人伺服功能安全停止子功能与机器停止类别（2026-12-09）
- 01.01_补充研究_56.187_机器人伺服功能安全停止子功能与机器停止类别术语治理.md：STO、SS1/SS2变体、SOS、SLS、黑通道、急停复位、响应时间与Stop Category边界。
- resources/term-audits/2026-12-09-functional-safety-stop-terms-semantic-review.md：RBS-TERM-1398～1407语义、字段、来源和时序边界审查。
- resources/webpages/servo-functional-safety-stop-terminology-sources.md：新增SRC-01-0998产品资料及IEC/ISO/FSoE版次边界。
- resources/diagrams/servo-functional-safety-stop-functions.mmd：STO/SS1/SS2/SOS/SLS与机器停止类别关系图。
- 更新全局术语CSV；本轮不新增、删除或重编号term_id。未执行实机/HIL或安全功能验证。
- 游标56.187；01.01继续进行中，01.02未开始。

## 56.188 功能安全等级、架构类别与危险失效度量术语治理
- [专题文档](./01.01_补充研究_56.188_功能安全等级架构与危险失效度量术语治理.md)
- [语义审查报告](./resources/term-audits/2026-12-09-safety-integrity-and-metrics-semantic-review.md)
- [标准与产品来源摘要](./resources/webpages/functional-safety-integrity-levels-and-metrics-sources.md)
- [指标与模式关系图](./resources/diagrams/functional-safety-integrity-metrics-map.mmd)
- 术语治理覆盖PL/PLr/SIL、PFH/PFHd/PFDavg、DC/DCavg、MTTFd、SRP/CS架构类别、功能安全运行模式及CCF历史映射；未声明目标设备已通过PL/SIL或安全功能验证。

## 56.189 功能安全停止子功能术语碰撞与历史ID治理（2026-12-09）
- [专题文档](./01.01_补充研究_56.189_功能安全停止子功能术语碰撞与历史ID治理.md)
- [语义审查报告](./resources/term-audits/2026-12-09-functional-safety-stop-collision-resolution.md)
- 将0097、1399～1403映射至0206～0210规范主条目；补登记此前遗漏于台账的1181→1189。保留所有旧term_id，不删除或重编号。01.01进行中，01.02未开始。

## 56.190 状态监测术语统一与电机振动诊断标准边界（2026-12-09）
- [专题文档](./01.01_补充研究_56.190_状态监测术语统一与电机振动诊断标准边界.md)
- [语义审查报告](./resources/term-audits/2026-12-09-condition-monitoring-term-collision-review.md)
- 将0417映射至0168规范主条目，补充ISO 17359和ISO 13373-9:2026的来源范围边界；01.01继续进行中，01.02未开始。

## 56.191 陷波滤波器定义、伺服共振应用与历史ID归一（2026-12-09）
- [专题文档](./01.01_补充研究_56.191_陷波滤波器定义伺服共振应用与历史ID归一.md)
- [语义审查报告](./resources/term-audits/2026-12-09-notch-filter-term-collision-review.md)
- 将0941映射至0157规范主条目；新增MathWorks直接定义来源，合并Mitsubishi MR-J5产品实现示例，校正原来源角色。01.01继续进行中，01.02未开始。


## 56.192 故障残差定义与电流反馈诊断应用
- [专题文档](01.01_补充研究_56.192_故障残差定义与电流反馈诊断应用及历史ID归一.md)
- [语义审查报告](resources/term-audits/2026-12-09-fault-residual-term-collision-review.md)
- 将RBS-TERM-1308映射至0169；保留1308原始行，迁移10条入向引用，合并其1302/1307/1309出向关系。SRC-01-0702/0703作为PMSM电流反馈/观察器残差方法来源加入0169。
- 术语表1,411条/14列；历史映射状态61条、活动词条1,350条；活动精确碰撞候选中文44组、英文58组。未执行目标硬件故障注入或HIL/实机验证。


## 56.193 健康指标与状态特征指标分层
- [专题文档](./01.01_补充研究_56.193_健康指标与状态特征指标分层命名差异及历史ID治理.md)
- [语义审查报告](./resources/term-audits/2026-12-09-health-indicator-condition-indicator-semantic-review.md)
- 将重复HI记录0418映射至0170；另建1412 Condition indicator，避免将CI误作为HI的普遍同义别名。新增来源SRC-01-1004～1006，说明厂商工具、航空器CBM手册与PHM论文的不同命名约定。
- 术语表1,412条/14列；历史映射状态62条、活动词条1,350条；活动精确碰撞候选中文43组、英文57组。未执行目标部件CI/HI算法和性能验证。

## 56.194 危险率与可修复系统失效发生率边界
- [专题文档](./01.01_补充研究_56.194_危险率与可修复系统失效发生率边界及历史ID治理.md)
- [语义审查报告](./resources/term-audits/2026-12-09-hazard-rate-repairable-failure-intensity-semantic-review.md)
- [来源摘要](./resources/webpages/hazard-rate-vs-failure-intensity-sources-2026.md)
- 0357→0190，新增1413 ROCOF；0189调整为指标族对照项。


## 56.195 维修时间、修复时间与恢复时间术语治理
- [专题文档](./01.01_补充研究_56.195_维修时间修复时间与恢复时间术语边界及跨标准缩写治理.md)
- [语义审查报告](./resources/term-audits/2026-12-09-maintenance-time-terminology-review.md)
- [来源摘要](./resources/webpages/mean-repair-restoration-times-sources-2026.md)
- [时间线图源](./resources/diagrams/servo-maintenance-time-taxonomy.mmd)
- IEC默认口径：0185 MTTR=Mean Time To Restoration；新增1414 IEC MRT。ISO/TR 12489 / ISO 14224行业profile新增1415 MART、1416 MRT、1417 MTTR、1418 MTTRes；相同缩写按来源体系区分。
- 修订0182、0185、0186、0325～0328、0330等词条；无历史ID需要合并，terminology-id-mapping.csv保持63条。
- 术语表1,418条/14列；历史映射63条、活动词条1,355条。未取得目标机器人伺服维修事件数据，未计算实测维修/恢复/可用性指标。


## 56.196 机器人伺服FRACAS与可靠性/维护事件数据模型
- 规范：resources/specifications/servo-fracas-data-model-v1.md
- JSON Schema：resources/schemas/servo-fracas-event-v1.schema.json
- 合成示例：resources/examples/servo-fracas-synthetic-example-v1.json（仅SYNTHETIC）
- Python标准库校验器：resources/tools/validate_servo_fracas_v1.py
- 六张规范化表：resources/templates/servo-fracas-*-v1.csv（事件、失效项、暴露量、维修活动、纠正措施、证据）
- 来源摘要：resources/webpages/servo-fracas-data-model-sources-2026.md；FRACAS术语审查：resources/term-audits/2026-12-09-fracas-term-collision-review.md
- 旧53列servo-reliability-maintenance-event-template.csv保留为兼容入口；不自动转换旧数据。
- FRACAS首选术语保留0195，0364已映射为历史ID；历史映射台账现为64条。


## 56.197 机器人伺服失效分类体系与厂商故障代码映射（进行中）
- [分类规范初稿](./resources/specifications/servo-failure-taxonomy-v1.md)
- [分类词表模板](./resources/templates/servo-failure-taxonomy-v1.csv)
- [厂商告警码映射模板](./resources/templates/servo-vendor-alarm-mapping-v1.csv)
- [来源摘要](./resources/webpages/servo-failure-taxonomy-sources-2026.md)
- 分类维度拆分为症状、厂商告警、功能失效模式、失效机理、失效原因、影响和处置；告警码不得直接视为根因。
- 首批厂商范围为Delta ASDA-A3、Yaskawa Sigma-7、Mitsubishi MR-J5、Siemens SINAMICS V90；精确适用范围及手册版本仍需逐条录入。

- 首批样例：Delta AL08A、Yaskawa A.100（仅FT/EX tracking手册型号）、Mitsubishi AL.020、Siemens F7801/F31110；代码映射保留手册版本/适用范围，F31110标记为候选关联而非编码器故障定论。
- 首批静态核对：4个症状分类节点、5条厂商映射；CSV结构与来源登记引用检查通过。尚未完成全系列故障码覆盖和现场根因关联。

- 分类词表扩展：新增RBS-SERVO-FAILURE v1.0.0，覆盖功能失效模式、机理、原因和影响四个维度；原症状分类独立保留。
- Failure Item已增加分类scheme/version/code引用字段，便于将症状、失效模式、原因、机理分别关联到FRACAS事件；字段可空，等待证据确认。

 
## 56.198 FMEA/FMECA与伺服失效分类体系关联
- [关联规范](./resources/specifications/servo-fmea-taxonomy-link-v1.md)
- [关联CSV模板](./resources/templates/servo-fmea-taxonomy-link-v1.csv)
- [IEC 60812来源摘要](./resources/webpages/servo-fmea-taxonomy-link-sources-2026.md)
- 建立外部FMEA/FMECA分析项与版本化taxonomy节点的独立关联层；CSV保持空模板，等待权威分析项ID、版本和适用范围。FMEA/FMECA不等同FRACAS实际事件记录，告警码不直接推断根因。

 
## 56.199 FRACAS与失效分类交叉引用自动校验
- [校验器](./resources/tools/validate_servo_fracas_v1.py)
- [GitHub Actions工作流](../.github/workflows/servo-fracas-taxonomy-validation.yml)
- 自动检查taxonomy节点/父引用/来源、厂商告警映射适用范围与分类目标、FMEA/FMECA关联、FRACAS Failure Item分类三元组及CSV/Schema一致性。
- GitHub Actions run 48330834135通过；仅为结构与引用校验，不代表实机、现场根因、FMEA风险或安全功能验证。

 
## 56.200 电机、驱动器与反馈系统失效分类细化
- [分类细化专题规范](./resources/specifications/servo-failure-taxonomy-motor-drive-feedback-2026.md)
- [官方来源摘要](./resources/webpages/servo-failure-taxonomy-motor-drive-feedback-sources-2026.md)
- Taxonomy采用完整快照版本治理：v1.0.0保留28个原节点，v1.1.0为65节点完整快照，新增37个节点全部标记proposed。
- 新增电机绕组/绝缘/永磁体、驱动器DC Link/功率变换/电流调节、反馈编码器/Resolver/电缆等失效模式、机理、原因及影响。
- 新增Rockwell Kinetix 6000 E07/E20/E09/E10四条手册级映射，映射到v1.1.0症状节点；不据此推断实际根因。


## 56.201 机器人伺服失效分类层次化建模与跨厂商语义映射
- [对象层级与跨厂商映射规范](./resources/specifications/servo-asset-hierarchy-and-cross-vendor-mapping-v1.md)
- [对象层级CSV](./resources/templates/servo-asset-object-hierarchy-v1.csv)（RBS-SERVO-OBJECT v1.0.0）
- [跨厂商语义关系CSV](./resources/templates/servo-cross-vendor-semantic-relations-v1.csv)
- [专题报告](./01.01_补充研究_56.201_机器人伺服失效分类层次化建模与跨厂商语义映射.md)
- 资产对象父子树与失效taxonomy父子关系分离；Siemens V90 F31110与Mitsubishi MR-J5 AL.020仅登记低置信度候选关系，未认定为等价告警。

## 56.203 产品型号、订货号与BOM关联模型

新增通用资产对象类型与厂商产品系列、精确型号、订货配置、BOM/部件项及安装资产实例的分层关联规范和模板。初始样本仅包含Delta ASDA-A3、Siemens SINAMICS V90两条系列级候选引用；精确订货号、BOM项与现场资产身份均未确认。详见《01.01_补充研究_56.203_伺服资产对象与产品型号BOM关联模型.md》。

## 56.204 精确型号、订货号与产品参数证据

新增产品参数证据CSV与Schema，区分型号编码候选和精确订货号参数。Delta ASDA-A3型号编码解释仅作为候选；Siemens V90 PN 200 V的14条参数记录绑定到官方手册列出的精确订货号。所有参数保留来源、文档修订、页码及适用条件。详见《01.01_补充研究_56.204_精确型号订货号与产品参数证据关联.md》。


## 56.205 电机与驱动器官方配套关系及兼容性矩阵
- [专题报告](./01.01_补充研究_56.205_电机与驱动器官方配套关系及兼容性矩阵.md)
- [配套关系数据](./resources/templates/servo-motor-drive-compatibility-v1.csv)与[JSON Schema](./resources/schemas/servo-motor-drive-compatibility-v1.schema.json)
- [数据规范](./resources/specifications/servo-motor-drive-compatibility-v1.md)及[官方来源摘要](./resources/webpages/servo-motor-drive-compatibility-sources.md)
- 初始4条：Delta ASDA-A3 200 W三种电机模式与ASD-A3-0221系列条件配套3条；Siemens V90 PN 200 V与S-1FL6 0.2 kW型号模式配套1条。所有记录保持proposed，型号占位符未展开。
- 未进行实机、负载、编码器、抱闸、线缆、温升、网络或功能安全验证；01.01继续进行中，01.02未开始。


## 56.206 反馈编码器、抱闸、线缆连接器与固件兼容性矩阵
- [专题报告](./01.01_补充研究_56.206_反馈编码器抱闸线缆连接器与固件兼容性矩阵.md)
- [接口矩阵CSV](./resources/templates/servo-feedback-brake-cable-interface-v1.csv)与[JSON Schema](./resources/schemas/servo-feedback-brake-cable-interface-v1.schema.json)
- [数据规范](./resources/specifications/servo-feedback-brake-cable-interface-v1.md)及[官方来源摘要](./resources/webpages/servo-feedback-brake-cable-interface-sources.md)
- 初始7条：Delta A3/B3增量编码器、绝对编码器/电池、抱闸3条；Siemens V90 PN/S-1FL6编码器类型与Motor ID、低惯量动力线、抱闸及固件Motor ID支持4条。所有记录保持proposed。
- Delta抱闸为24 VDC，需与控制信号电源隔离；Siemens A/M/L编码器类型、线缆族和Motor ID固件依赖均保留产品配置范围。没有给出手册未提供的固件最低版本。
- 未进行接线、通电、编码器信号、抱闸时序、EMC、固件升级或安全功能实测；01.01继续进行中，01.02未启动。


## 56.207 伺服电机与机械负载选型及动态匹配模型
- 专题报告：01.01_补充研究_56.207_伺服电机与机械负载选型及动态匹配模型.md
- 规范：resources/specifications/servo-load-matching-v1.md
- 案例模板/Schema：resources/templates/servo-load-matching-case-v1.csv、resources/schemas/servo-load-matching-case-v1.schema.json
- 官方来源摘要：resources/webpages/servo-load-matching-sources.md；登记SRC-01-1027（Siemens V90/S-1FL6选型附录）与SRC-01-1028（Delta ASDA-A3再生能量算例）。
- 3条案例均为合成数据，low/proposed；尚无真实机器人轴的质量分布、完整运动轨迹、传动效率、热边界和抱闸额定数据，不得据此批准选型。


### 56.207 计算内核补充
- 新增受限计算工具 `resources/tools/servo_load_matching_calculator.py`，支持单案例JSON输入，计算惯量比、惯性加/减速转矩、转动动能及垂直丝杠提升方向重力转矩幅值。
- 新增5项标准库单元测试及合成CLI输入示例；CI同时执行单元测试和CLI smoke test。
- 工具不提供电机选型通过/失败结论，不替代完整运动学/动力学、热模型、过载曲线、制动电阻、抱闸安全或实机验证。


## 56.208 轨迹同步惯性转矩剖面与周期RMS计算
- [专题报告](./01.01_补充研究_56.208_轨迹同步惯性转矩剖面与周期RMS计算.md)
- 更新受限计算内核，增加正向rest-to-rest梯形轨迹的带符号惯性转矩分段剖面与完整周期惯性RMS；反向运动需反转符号。
- 惯性RMS不等于热等效转矩；未纳入重力保持、摩擦、工艺外力、热时间常数、转矩—转速/过载曲线或制动安全。所有输入仍为合成数据。
- 新增2项单元测试；CI结果以本轮提交对应的workflow为准。01.01仍进行中，01.02未启动。


## 56.209 方向相关负载转矩与完整轨迹总转矩模型
- [专题报告](./01.01_补充研究_56.209_方向相关负载转矩与完整轨迹总转矩模型.md)
- 计算内核增加带符号负载轴需求转矩、方向相关摩擦、垂直轴重力方向、正/负行程效率映射和逐段电机总需求转矩。
- 新增总需求转矩峰值与周期RMS输出；周期RMS仍不是热模型校正后的电机热等效转矩。
- 方向效率为调用方输入，静态保持采用保守近似，零速段不将动摩擦当作静摩擦；未验证具体传动产品效率、静摩擦、反驱、自锁、驱动器过载或抱闸安全。合成输入不得作为产品选型批准。


## 56.210 伺服电机周期负载热模型与连续运行能力评估
- [专题报告](./01.01_补充研究_56.210_伺服电机周期负载热模型与连续运行能力评估.md)
- [模型规范](./resources/specifications/servo-motor-thermal-model-v1.md)
- [单节点热模型工具](./resources/tools/servo_motor_thermal_model.py)与[8项单元测试](./resources/tools/test_servo_motor_thermal_model.py)
- [输入Schema](./resources/schemas/servo-motor-thermal-case-v1.schema.json)及[合成示例](./resources/examples/servo-motor-thermal-synthetic-input-v1.json)
- [资料摘要](./resources/webpages/servo-motor-thermal-modeling-sources-2026.md)，新增SRC-01-1029～1032。
- 首版仅计算单节点绕组等效温度；每段铜耗与其他损耗由调用方提供，Rth/Cth须按具体电机、安装和冷却条件实测/辨识。转矩RMS不自动转换为铜耗；不代表额定工作制或连续运行选型通过。


## 56.211 电机损耗分离与多节点热网络参数辨识
- [专题报告](./01.01_补充研究_56.211_电机损耗分离与多节点热网络参数辨识.md)
- [技术规范](./resources/specifications/servo-motor-loss-separation-and-lptn-identification-v1.md)和[资料摘要](./resources/webpages/servo-motor-loss-separation-and-lptn-identification-sources-2026.md)
- 多节点LPTN仿真：resources/tools/servo_motor_lptn.py；热导辨识：resources/tools/servo_motor_lptn_identification.py；分别配套单元测试。
- 输入Schema/合成数据：servo-motor-lptn-case-v1、servo-motor-lptn-identification-v1；CSV模板覆盖损耗分离、温度测量和热边参数。
- 热容和拓扑固定，只辨识热导；秩亏/病态数据拒绝参数拟合。损耗必须逐项记录来源和热节点；驱动器/未分配损耗不自动注入电机热网络。
- 本轮所有样本为合成数据，无目标电机损耗分离、温升台架或实测参数辨识。


## 56.212 伺服电机热试验设计、测温系统与损耗数据采集
- [专题报告](./01.01_补充研究_56.212_伺服电机热试验设计测温系统与损耗数据采集.md)
- [试验规范](./resources/specifications/servo-motor-thermal-test-design-and-acquisition-v1.md)及[资料摘要](./resources/webpages/servo-motor-thermal-test-design-sources-2026.md)
- [试验数据完整性校验器](./resources/tools/servo_motor_thermal_test_validator.py)及[不确定度预算计算器](./resources/tools/servo_measurement_uncertainty.py)，均配套标准库单元测试。
- [试验数据Schema](./resources/schemas/servo-motor-thermal-test-dataset-v1.schema.json)与[合成数据](./resources/examples/servo-motor-thermal-test-synthetic-dataset-v1.json)；不确定度Schema和合成预算另行提供。
- 新增CSV模板：试验计划、传感器登记、采集通道、不确定度预算、试验矩阵及原始文件清单。
- 规范强调绕组电阻法/ETD/表面测温的代表性区别、完整测量链校准、共同时间基准、多速率采样、功率边界及周期稳态判据。
- 所有案例为合成数据；未对真实电机进行热试验、校准、损耗测量或参数辨识。


## 56.213 伺服电机热模型独立验证、参数不确定度传播与预测误差评价
- [专题报告](./01.01_补充研究_56.213_伺服电机热模型独立验证参数不确定度传播与预测误差评价.md)
- [模型验证与不确定度规范](./resources/specifications/servo-motor-thermal-model-validation-and-uncertainty-v1.md)；[公开来源摘要](./resources/webpages/servo-thermal-model-validation-and-uq-sources-2026.md)，新增SRC-01-1047～1050。
- [独立验证指标工具](./resources/tools/servo_motor_thermal_validation.py)与[8项测试](./resources/tools/test_servo_motor_thermal_validation.py)；[Monte Carlo输入不确定度传播工具](./resources/tools/servo_motor_thermal_uncertainty.py)与[7项测试](./resources/tools/test_servo_motor_thermal_uncertainty.py)。
- 新增两个Schema、两个合成JSON案例；CSV模板覆盖run隔离、观测与预测、输入不确定度预算、验证报告。
- 以完整run和完整负载剖面隔离calibration/validation；指标包含Bias、MAE、RMSE、P95/Max、峰值温度/时间、首末/周期漂移和lag-1残差相关。
- Monte Carlo对56.210/56.211现有模型代码重新采样计算，当前仅支持独立边缘分布；经验分位数不代表置信保证，Pearson系数不是完整全局敏感性分析。
- 所有案例为synthetic_calculation；尚无真实目标电机的独立温升验证、热参数实测辨识、仪器/测点校准审查、HIL或实机验证。CI通过也仅代表程序和合成数学测试。


## 56.214 伺服电机热模型残差结构诊断、参数可辨识性与验证工况覆盖度分析
- [专题报告](./01.01_补充研究_56.214_伺服电机热模型残差结构诊断参数可辨识性与试验覆盖度分析.md)
- [技术规范](./resources/specifications/servo-motor-thermal-residual-and-identifiability-v1.md)；[资料摘要](./resources/webpages/servo-thermal-residual-and-identifiability-sources-2026.md)，新增SRC-01-1051～1055。
- [残差诊断工具](./resources/tools/servo_motor_thermal_residual_diagnostics.py)及[7项测试](./resources/tools/test_servo_motor_thermal_residual_diagnostics.py)：按run/node计算趋势、自相关、Durbin-Watson、符号runs和工况因子分箱统计。
- [局部可辨识与试验设计工具](./resources/tools/servo_motor_thermal_experiment_design.py)及[9项测试](./resources/tools/test_servo_motor_thermal_experiment_design.py)：直接调用56.210/56.211模型，建立有限差分灵敏度矩阵/FIM，报告奇异值、秩、条件数、参数效应相关和离散工况空间覆盖。
- 新增两个Schema、两个合成案例、四张CSV模板，覆盖残差观测、实验矩阵、参数尺度和设计空间。
- 关键边界：本项目残差采用predicted-minus-measured；DW/自相关/runs test为描述性筛查；有限差分满秩仅为给定模型与实验点附近的局部数值条件，不是结构可辨识/全局唯一证明；网格覆盖不是连续运行域覆盖。
- 所有算例均为synthetic_calculation；没有真实电机的残差实测、热参数实际可辨识性试验、HIL或实机验证。


## 56.215 伺服电机热模型联合参数不确定度与 Profile Likelihood
- [专题报告](./01.01_补充研究_56.215_伺服电机热模型参数联合不确定度和ProfileLikelihood分析.md)
- [技术规范](./resources/specifications/servo-motor-thermal-joint-uncertainty-and-profile-likelihood-v1.md)；[来源摘要](./resources/webpages/servo-thermal-joint-inference-sources-2026.md)，新增SRC-01-1056～1059。
- [联合不确定度与Profile Likelihood工具](./resources/tools/servo_motor_thermal_joint_inference.py)及[8项测试](./resources/tools/test_servo_motor_thermal_joint_inference.py)，同时支持56.210单节点和56.211多节点LPTN模型。
- 新增Schema、两个synthetic案例和两张CSV模板：Gaussian Copula参数相关输入、校准观测Profile输入。
- 联合UQ保留独立边缘抽样兼容，Gaussian Copula矩阵进行半正定检查；Profile只使用calibration_runs，固定目标参数并重估干扰参数。
- 限制：潜在正态相关不等于非正态边缘样本Pearson相关；程序不自动推断相关；Profile采用独立高斯观测误差及已知标准不确定度，优化器非全局保证。所有案例为synthetic_calculation，无真实电机热台架验证。


## 56.216 伺服电机热模型 Profile-Wise 预测置信集合与独立验证覆盖
- [专题报告](./01.01_补充研究_56.216_伺服电机热模型ProfileWise预测不确定度参数联合置信域与验证覆盖.md)
- [技术规范](./resources/specifications/servo-motor-thermal-profile-wise-prediction-v1.md)；[来源摘要](./resources/webpages/servo-thermal-profile-prediction-sources-2026.md)，新增SRC-01-1060～1062。
- [Profile-Wise预测工具](./resources/tools/servo_motor_thermal_profile_prediction.py)及[7项测试](./resources/tools/test_servo_motor_thermal_profile_prediction.py)，支持56.210单节点及56.211多节点LPTN。
- 新增Schema、合成输入和三张CSV模板：预测工况、validation观测、二维联合profile区域。
- 输出包括每个参数的一维profile预测范围、合并profile-wise预测置信集合、指定参数对二维联合置信域预测范围、独立validation coverage。
- 边界：区间是确定性模型响应的点态置信集合，不含新观测噪声/模型形式误差；二维网格是近似；验证覆盖率是描述统计，不证明真实95%覆盖。全量案例为synthetic_calculation。

- CI：FRACAS/Taxonomy Run [48486475564](https://github.com/rexyll/RobotServoSystem/actions/runs/48486475564) success；93/93单元测试、13/13合成CLI全部通过；并行安全时序审计Run [48486475382](https://github.com/rexyll/RobotServoSystem/actions/runs/48486475382) success。仅证明程序及合成数据流程。

## 56.217 伺服电机热模型预测与验证 Profile Likelihood
- [专题报告](./01.01_补充研究_56.217_伺服电机热模型预测与验证ProfileLikelihood.md)
- [技术规范](./resources/specifications/servo-motor-thermal-prediction-profile-v1.md)；[来源摘要](./resources/webpages/servo-thermal-prediction-profile-sources-2026.md)，复用SRC-01-1061，新增SRC-01-1063。
- [PPL/VPL工具](./resources/tools/servo_motor_thermal_prediction_profile.py)及[6项测试](./resources/tools/test_servo_motor_thermal_prediction_profile.py)，支持56.210单节点及56.211多节点LPTN。
- 新增Schema、合成输入和CSV模板；CI工作流增加独立测试和CLI smoke test。
- PPL输出确定性模型响应的95%预测置信集合；VPL把已知未来测量标准不确定度纳入似然，输出带噪单次验证观测的95%验证置信集合。两者区别与统计假设见技术规范。
- PPL从VPL最优点按论文恒等关系恢复；输出profile点、连通分量、温度映射单调性、搜索边界限制、优化器收敛和恒等式误差。
- 边界：PPL是有限VPL网格的映射近似，有限多起点不能保证全局最优；独立高斯已知SD假设及渐近χ²阈值可能不适用于相关/非高斯误差、小样本和模型错设。未包含模型形式误差/过程噪声。
- 所有数据均为synthetic_calculation；无真实电机PPL/VPL实测覆盖率、热台架/HIL/实机验证。
- CI：FRACAS/Taxonomy Run [48488791383](https://github.com/rexyll/RobotServoSystem/actions/runs/48488791383) success；13套单元测试99/99、14条合成CLI smoke test全部通过；FRACAS/taxonomy/FMEA交叉引用校验通过。

## 56.218 伺服电机热模型 Profile Likelihood 有限样本 Bootstrap 阈值校准
- [专题报告](./01.01_补充研究_56.218_伺服电机热模型参数ProfileLikelihood有限样本Bootstrap阈值校准.md)
- [技术规范](./resources/specifications/servo-motor-thermal-profile-bootstrap-v1.md)；[来源摘要](./resources/webpages/servo-thermal-profile-bootstrap-sources-2026.md)，新增SRC-01-1064。
- [Bootstrap阈值校准工具](./resources/tools/servo_motor_thermal_profile_bootstrap.py)及[8项测试](./resources/tools/test_servo_motor_thermal_profile_bootstrap.py)，单节点与多节点LPTN共用现有热模型内核。
- 对每个零假设参数值独立进行参数化Bootstrap；逐复制拟合完整模型和约束模型，计算经验Profile LR分布/临界值，与渐近卡方阈值对照。
- 可选已知测量协方差矩阵支持相关高斯测量误差，Cholesky白化计算GLS并用于模拟相关误差；矩阵需正定且对角与各观测标准不确定度一致。
- 数值边界：有限确定性起点不保证全局最优；无效复制/非收敛计数必须审查；Bootstrap阈值条件于模型、试验设计和已知误差分布。20次复制仅作CI冒烟，不作为报告级尾分位数；未知协方差/漂移/过程噪声未估计。
- 全部案例为synthetic_calculation；没有真实目标电机Bootstrap覆盖率、热台架/HIL/实机验证。
- CI：Run [48491348552](https://github.com/rexyll/RobotServoSystem/actions/runs/48491348552) success；14套单元测试107/107通过，Bootstrap专项8/8，15/15条合成CLI smoke test通过；FRACAS/taxonomy/FMEA交叉引用校验通过。

 
## 56.219 伺服电机热模型Bootstrap区间端点自适应搜索与覆盖率评估
- 专题报告：01.01_补充研究_56.219_伺服电机热模型Bootstrap区间端点自适应搜索与覆盖率评估.md。
- 工具及专项测试：resources/tools/servo_motor_thermal_profile_bootstrap_validation.py、test_servo_motor_thermal_profile_bootstrap_validation.py。
- 新增Schema、两个合成示例、规范、流程图、Profile/coverage CSV模板与SRC-01-1065～1067来源摘要。
- 对每个参数点重新校准Bootstrap阈值；二分定位状态转换，报告多连通分量、端点括区、边界截断和MC敏感性；外层覆盖率只代表指定参数点的合成点态估计。

 
### 56.219 CI验证
- FRACAS/Taxonomy Run [48493243780](https://github.com/rexyll/RobotServoSystem/actions/runs/48493243780) success；14个测试模块112/112通过，56.219专项5/5通过，17/17合成CLI smoke test通过，FRACAS/taxonomy/FMEA校验通过。
- 并行安全时序审计Run [48493243806](https://github.com/rexyll/RobotServoSystem/actions/runs/48493243806) success。
- 以上仅为synthetic_calculation和软件行为验证，不代表真实电机Profile覆盖或硬件验证。

 
## 56.220 伺服电机热模型Bootstrap置信集合网格密度与随机种子稳定性评估
- 专题报告：01.01_补充研究_56.220_伺服电机热模型Bootstrap置信集合网格密度与随机种子稳定性评估.md。
- 工具与专项测试：resources/tools/servo_motor_thermal_profile_bootstrap_stability.py、test_servo_motor_thermal_profile_bootstrap_stability.py。
- 新增Schema、合成示例、规范、流程图、两张CSV模板、来源摘要及SRC-01-1068～1069。
- 采用网格点数×随机种子全因子矩阵，分离网格效应与seed效应；对同一基准配置另做完整JSON重复运行。稳定性检查分量拓扑、搜索边界标志、端点偏移、端点MC歧义与搜索预算。

 
### 56.220 CI验证
- FRACAS/Taxonomy Run [48495266456](https://github.com/rexyll/RobotServoSystem/actions/runs/48495266456) success；16个测试模块119/119通过，新增稳定性测试7/7通过，18/18条合成CLI smoke test通过；FRACAS/taxonomy/FMEA校验通过。
- 安全时序审计Run [48495080957](https://github.com/rexyll/RobotServoSystem/actions/runs/48495080957) success。
- 首轮专项测试矩阵用例将25组误作为超限，已改为30组输入复验通过；工具本身未变。
- 以上只代表代码与synthetic_calculation验证，不代表真实电机实验或端点稳定性结论。


## 56.221 伺服电机热模型Bootstrap复制数敏感性、端点精度与自适应停止
- 专题报告：01.01_补充研究_56.221_伺服电机热模型Bootstrap复制数敏感性、端点精度与自适应停止准则.md。
- 工具与专项测试：resources/tools/servo_motor_thermal_profile_bootstrap_precision.py、test_servo_motor_thermal_profile_bootstrap_precision.py。
- 新增输入Schema、合成B阶梯示例、技术规范、两张CSV模板、流程图和SRC-01-1070～1071来源摘要。
- 通过相邻B/同B多seed配对比较端点；停止需同时满足端点参数偏移、二分括区宽度和LR临界值Monte Carlo区间宽度门限，并排除歧义、拟合失败、边界截断和预算耗尽。
- 同seed复用嵌套随机样本前缀，但各B检查点重新计算旧复制；停止判断为数值精度启发式，不是B→∞端点的严格误差界。


### 56.221 CI验证
- FRACAS/Taxonomy Run [48499096933](https://github.com/rexyll/RobotServoSystem/actions/runs/48499096933) success；17个测试模块128/128通过，新增专项9/9通过，19/19条合成CLI smoke test通过；FRACAS/taxonomy/FMEA交叉引用校验通过。
- 首轮专项测试发现运行结果缓存漏附run_id/B/seed字段，已修正并完整复验通过。
- 并行安全时序审计Run [48498962933](https://github.com/rexyll/RobotServoSystem/actions/runs/48498962933) success；该审计运行对应前一代码提交，当前修复仅补充分析结果标识元数据。
- CI只验证软件及合成数据流程，不代表真实电机热模型/统计覆盖率或硬件验证。


## 56.222 伺服电机热模型Bootstrap复制拟合缓存与断点续跑
- 专题报告：01.01_补充研究_56.222_伺服电机热模型Bootstrap复制拟合缓存与断点续跑机制.md。
- 工具：resources/tools/servo_motor_thermal_profile_bootstrap.py新增单null参数点增量Bootstrap校准；resources/tools/servo_motor_thermal_profile_bootstrap_validation.py接入逐点cache；resources/tools/servo_motor_thermal_profile_bootstrap_precision.py接入内存cache与持久checkpoint。
- 新增8项checkpoint专项测试；新增checkpoint Schema、技术规范、来源摘要、状态流转图和CSV运行模板；登记SRC-01-1072～1073。
- 对精确相同Profile坐标和seed复用已完成replicate LR/失败记录与PRNG state；B增加时只补算缺少的复制。Profile网格和二分搜索仍重新执行。
- CLI可用--checkpoint保存/恢复状态、--checkpoint-every-replicates设置持久化间隔；恢复前校验数据、源码、Python环境、B阶梯前缀和完整性摘要。多进程不得共享同一checkpoint。
- 不更改56.221端点稳定判据；所有新增测试均为synthetic_calculation，不代表真实电机热模型覆盖率或硬件验证。

### 56.222 CI验证与最终复验
- GitHub Actions FRACAS/Taxonomy Validation Run [48501680773](https://github.com/rexyll/RobotServoSystem/actions/runs/48501680773) success；代码提交head SHA **0dfb7df7401be85e14f8ae8b32c3642881600b03**。
- 18个测试模块合计**136/136**单元测试通过；56.221既有复制数精度专项**9/9**继续通过；新增增量缓存/断点续跑专项**8/8**通过；**21/21**条合成CLI smoke test通过，FRACAS/taxonomy/FMEA交叉引用校验通过。
- 新增端到端CLI检查先创建checkpoint、再用相同输入重新启动并从已完成checkpoint恢复；B20→B40 JSON状态恢复测试确认只执行20个新增Bootstrap模拟/拟合，结果与全量B40相同。
- 所有CI输入均为synthetic_calculation；该结果验证代码和断点一致性，不构成真实伺服电机统计覆盖率、热台架、HIL、实机或产品资格结论。


## 56.223 伺服电机热模型Bootstrap缓存效率与断点恢复可靠性
- 专题报告：01.01_补充研究_56.223_伺服电机热模型Bootstrap缓存效率与断点恢复可靠性评估.md。
- 技术规范：resources/specifications/servo-motor-thermal-profile-bootstrap-cache-efficiency-and-recovery-v1.md。
- 新增checkpoint v2 Schema、故障注入流程图、缓存效率CSV、故障注入CSV；56.222的v1 Schema保留。
- 增加Profile cache miss/partial hit/full hit、Bootstrap replicate复用率、实际优化器函数调用复用率和优化器sweep复用率。
- 故障注入覆盖持久化间隔后的进程中断、临时文件fsync失败、os.replace失败；恢复后核对LR序列和旧checkpoint完整性。
- state_version/checkpoint format_version升级至2；旧v1 checkpoint不自动迁移。

### 56.223 CI验证与最终复验
- FRACAS/Taxonomy Run [48503977954](https://github.com/rexyll/RobotServoSystem/actions/runs/48503977954) success：18个测试模块142/142通过，checkpoint专项14/14通过，21/21合成CLI smoke test通过；v2 Schema和缓存指标断言通过。
- 中断注入恢复重算2条（持久化间隔5的理论上界4），LR序列与不中断基线一致；fsync/replace故障注入均保留旧checkpoint并清理临时文件。
- 合成案例cache hit 50.00%、复制reuse 47.62%、优化器调用reuse 47.73%、sweep reuse 47.73%；不代表wall-clock加速比。
- 并行安全时序审计Run [48503977811](https://github.com/rexyll/RobotServoSystem/actions/runs/48503977811) success；两个作业均成功。
- 所有输入均为synthetic_calculation，不代表真实电机热模型或硬件验证。


## 56.224 Bootstrap checkpoint单写者锁
- 新增`resources/tools/servo_motor_thermal_profile_bootstrap_precision.py`的sidecar进程锁：POSIX `flock(LOCK_EX | LOCK_NB)`覆盖从checkpoint读取到最终输出的完整生命周期。
- 锁元数据Schema、技术规范、流程图和来源摘要见`resources/schemas/servo-motor-thermal-profile-bootstrap-lock-v1.schema.json`、`resources/specifications/servo-motor-thermal-profile-bootstrap-lock-v1.md`、`resources/diagrams/servo-thermal-bootstrap-process-lock.mmd`及`resources/webpages/servo-thermal-bootstrap-process-lock-sources-2026.md`。
- 新增4项锁并发/恢复专项测试；advisory语义与NFS/SMB边界明确保留，尚未开展跨主机共享卷验证。当前内部研究游标56.224，01.01仍进行中。


### 56.224 CI验证与最终复验
- FRACAS/Taxonomy Run [48506963604](https://github.com/rexyll/RobotServoSystem/actions/runs/48506963604) success：18个测试模块146/146通过，checkpoint锁专项18/18通过，21/21合成CLI smoke test通过，49/49步骤成功。
- 真实父进程与持锁子进程竞争断言、子进程终止后重新获取锁均通过；首轮测试夹具KeyError已修正，管道资源警告已清理。
- Servo safety timing and arbitration audit Run [48506561510](https://github.com/rexyll/RobotServoSystem/actions/runs/48506561510) success。所有结果为软件/合成数据验证，不构成真实电机或多主机文件系统验证。


## 56.225 双CLI checkpoint竞争
- 新增测试resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py中的真实双CLI端到端竞争测试。
- 测试暂停持锁owner，启动竞争CLI，验证失败方不改checkpoint、不覆盖输出；恢复owner后完成运行。
- 使用合成输入和Linux SIGSTOP/SIGCONT，仅证明单机POSIX协作行为；NFS/SMB及多主机验证未开展。当前内部研究游标56.225。


### 56.225 CI验证与最终复验
- FRACAS/Taxonomy Run [48508329370](https://github.com/rexyll/RobotServoSystem/actions/runs/48508329370) success：18个测试模块147/147通过，checkpoint专项19/19通过，21/21合成CLI smoke test通过，49/49工作流步骤成功。
- 双CLI真实竞争测试通过：失败方未改checkpoint、不覆盖输出；owner恢复后完成并保存COMPLETED状态。
- Servo safety timing audit Run [48508329372](https://github.com/rexyll/RobotServoSystem/actions/runs/48508329372) success。所有案例均为synthetic_calculation，不代表硬件或多主机验证。


## 56.226 Bootstrap checkpoint路径规范化与别名竞争
- 新增 _canonical_checkpoint_path，统一CLI参数、sidecar锁、checkpoint读取/写入及结果报告中的路径身份。
- 验证相对/绝对路径、..段、文件符号链接、父目录符号链接以及临界区异常后的锁释放。
- 双CLI测试中owner使用符号链接路径、competitor使用真实目标路径，验证二者不能取得不同锁。
- checkpoint v2与lock metadata v1 schema不变；硬链接、bind mount、网络文件系统和多主机共享卷不在验证范围。内部研究游标56.226。

### 56.226 CI验证与最终复验
- FRACAS/Taxonomy Run [48510962460](https://github.com/rexyll/RobotServoSystem/actions/runs/48510962460) success：18个测试模块151/151通过，checkpoint专项23/23通过，21/21合成CLI smoke test通过，49/49步骤成功。
- 相对/绝对路径、..、文件/父目录符号链接和异常释放测试通过；不同路径表达的双CLI竞争通过。
- Servo safety timing audit Run [48510758593](https://github.com/rexyll/RobotServoSystem/actions/runs/48510758593) success，两个作业均成功。软件验证不代表硬链接、bind mount、网络文件系统或硬件验证。

## 56.227 Bootstrap checkpoint sidecar故障与文件系统身份
- 增强sidecar普通文件、权限和inode核验；平台支持时使用O_NOFOLLOW，读取和写入checkpoint前完成sidecar身份核对。
- 故障注入覆盖open权限拒绝、flock EIO、fchmod/write/fsync失败、sidecar符号链接与inode替换。
- 验证失败后没有进入checkpoint业务逻辑、没有改变既有checkpoint，锁资源可重新获取；确认checkpoint原子替换不更换sidecar inode。
- 仅覆盖持锁获取阶段和本机POSIX；context持有期间外部unlink/替换sidecar属于协议违例。内部研究游标56.227。

### 56.227 CI验证与最终复验
- FRACAS/Taxonomy Run [48516831456](https://github.com/rexyll/RobotServoSystem/actions/runs/48516831456) success：18个测试模块158/158通过；checkpoint专项30/30通过；21/21 CLI smoke test通过；49/49工作流步骤成功。
- sidecar失败关闭、权限0600、符号链接拒绝、inode替换和checkpoint/sidecar inode关系测试均通过。
- Servo safety timing audit Run [48516831367](https://github.com/rexyll/RobotServoSystem/actions/runs/48516831367) success，两个作业均通过。仅为本机POSIX软件及合成输入验证。

## 56.228 Bootstrap checkpoint CLI输出失败与异常退出恢复
- CLI结果输出改为原子替换，避免普通write_text直接截断既有结果；增加文件fsync/replace/目录fsync故障注入。
- 验证输出失败时flock释放、已完成checkpoint保留，修复输出路径后可重试生成结果。
- Linux真实CLI在attempt持久化后接受SIGKILL，验证内核自动释放锁、下一进程恢复checkpoint并与独立基线结果一致。
- 区分替换前输出失败与替换后目录fsync失败；不宣称断电持久性或跨主机验证。内部研究游标56.228。

### 56.228 CI验证与最终复验
- FRACAS/Taxonomy Run [48522017756](https://github.com/rexyll/RobotServoSystem/actions/runs/48522017756) success：18个测试模块164/164通过，checkpoint/CLI专项36/36、21/21 CLI smoke test、49/49工作流步骤成功。
- SIGKILL强杀后恢复结果与独立基线关键配置结果一致；输出失败后flock释放、完成checkpoint可重试。
- Servo safety timing audit Run [48521901161](https://github.com/rexyll/RobotServoSystem/actions/runs/48521901161) success，test和collector-integration-smoke均通过。

## 56.229 Bootstrap checkpoint输出路径冲突与结果发布恢复
- CLI输出路径不得与checkpoint文件或`<checkpoint>.lock` sidecar重合；新增规范路径、符号链接及硬链接身份检查。
- 验证完成checkpoint与输出文件发布之间的SIGKILL恢复窗口，重启CLI可利用已持久cache重新发布结果。
- 专项报告：`01.01_补充研究_56.229_伺服电机热模型Bootstrap_checkpoint与CLI输出路径冲突及结果发布恢复.md`。内部研究游标56.229。

### 56.229 CI验证与复验
- FRACAS/Taxonomy Run [48531827545](https://github.com/rexyll/RobotServoSystem/actions/runs/48531827545) success：168/168测试、checkpoint/CLI专项40/40、21/21 CLI smoke test、49/49工作流步骤通过。
- Servo safety timing and arbitration audit Run [48531827600](https://github.com/rexyll/RobotServoSystem/actions/runs/48531827600) success，test与collector-integration-smoke两个作业通过。
- 补充覆盖stdout BrokenPipeError：CLI失败后释放锁并保留COMPLETED checkpoint，重启后可通过文件输出恢复。

### 56.229 最终扩展CI复验（41/41）
- FRACAS/Taxonomy Run [48532646861](https://github.com/rexyll/RobotServoSystem/actions/runs/48532646861) success：18模块169/169、checkpoint专项41/41、21/21 CLI smoke test、49/49工作流步骤通过。
- Servo safety timing audit Run [48532647273](https://github.com/rexyll/RobotServoSystem/actions/runs/48532647273) success，test与collector-integration-smoke均通过。

## 56.230 Bootstrap checkpoint硬链接别名拒绝
- 新增checkpoint单硬链接约束：已存在文件需为普通文件且`st_nlink == 1`，否则在sidecar创建前拒绝。
- 锁获取后、load与atomic save关键路径再次检查；新增4项静态/故障注入/CLI测试。
- 专题报告：`01.01_补充研究_56.230_伺服电机热模型Bootstrap_checkpoint硬链接别名拒绝.md`。
- 依据SRC-01-1076～1077；代码提交09dce787c8b274e0da13b056060bd508a4d5e23a。
- FRACAS/Taxonomy Run [48548942908](https://github.com/rexyll/RobotServoSystem/actions/runs/48548942908) success：18模块173/173；checkpoint/CLI专项45/45；21/21 CLI smoke test；49/49工作流步骤全部通过。
- 新增4项硬链接测试均通过；验证仅覆盖GitHub Linux runner本机POSIX和synthetic_calculation，不代表掉电、NFS/SMB/多主机、bind mount/reflink或真实伺服硬件。
- 独立Servo safety timing audit未由本轮文件路径触发，不将其历史运行结果计入本轮验收。

## 56.231 Bootstrap checkpoint父目录fsync失败恢复
- 通过真实CLI子进程，在checkpoint COMPLETED且os.replace已完成后对父目录fsync注入EIO。
- 验收当前文件可见、输出未发布、flock释放；关闭注入后正式CLI恢复缓存并重新发布。
- FRACAS/Taxonomy Run [48553098767](https://github.com/rexyll/RobotServoSystem/actions/runs/48553098767)：18模块174/174、checkpoint 46/46、21/21 CLI smoke、49/49步骤通过。
- 该测试不是掉电模拟；父目录fsync失败时持久性仍未确认。



### 56.232 Bootstrap checkpoint跨平台目录fsync回退
- `resources/tools/servo_motor_thermal_profile_bootstrap_precision.py`：新增目录描述符打开、类型核验和无条件fsync helper，避免缺少O_DIRECTORY时静默跳过。
- `resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`：新增无O_DIRECTORY标志回退与非目录描述符拒绝测试；56.231 EIO端到端测试不再要求O_DIRECTORY属性存在。
- 研究报告：`01.01_补充研究_56.232_伺服电机热模型Bootstrap_checkpoint跨平台目录fsync回退与能力边界.md`。
- 来源登记：SRC-01-1080～1081；具体平台与文件系统目录fsync支持情况仍待实测。

- FRACAS/Taxonomy Run [48554320893](https://github.com/rexyll/RobotServoSystem/actions/runs/48554320893) success：176/176测试、checkpoint48/48、21/21 CLI smoke、49/49 workflow steps；文档索引复验Run [48554710240](https://github.com/rexyll/RobotServoSystem/actions/runs/48554710240)同样成功。


### 56.233 Bootstrap checkpoint真实macOS目录fsync验证
- 新增CI作业`checkpoint-directory-fsync-macos`，真实macOS 26 arm64 runner执行目录fd打开/类型核验/fsync探测及checkpoint专项测试。
- macOS 26.7.2、arm64、Python 3.15.2；目录fsync探测成功；48项checkpoint测试45通过、3项Linux专用进程控制测试跳过。
- Run [48555741897](https://github.com/rexyll/RobotServoSystem/actions/runs/48555741897) overall success；Linux job 176/176测试、48/48 checkpoint、21/21 CLI smoke、49/49 steps。


### 56.234 Bootstrap checkpoint macOS F_FULLFSYNC持久性等级
- 新增可选checkpoint强刷新模式`--checkpoint-durability macos-fullfsync`，默认`os-fsync`不变；强刷新需Darwin及运行时`fcntl.F_FULLFSYNC`支持。
- 实际在macOS 26.7.2 arm64 / Python3.15.2 runner验证文件fd、目录fd和replace后父目录fd的F_FULLFSYNC均成功。
- checkpoint v2以optional、完整性保护的`durability_policy` metadata记录同步API；旧v2兼容。
- Run [48558731218](https://github.com/rexyll/RobotServoSystem/actions/runs/48558731218) success：Linux180/180、checkpoint52/52、21/21CLI smoke、49/49；macOS52项中49通过/3项Linux专用skip。


## 56.235 Bootstrap checkpoint F_FULLFSYNC失败恢复与延迟观测
- 测试替换前文件F_FULLFSYNC EIO：旧checkpoint字节保持不变、临时文件清理、锁释放；移除故障后重新保存成功。
- 测试替换后父目录F_FULLFSYNC EIO：新checkpoint可见且完整性有效，但目录持久性未确认；锁释放后可重新读取并重试。
- macOS benchmark（100个样本/策略/操作、8轮预热、4 KiB payload）：文件fd p50为os.fsync 173.833 µs、F_FULLFSYNC 1,011.458 µs；父目录fd p50为os.fsync 2.875 µs、F_FULLFSYNC 880.938 µs。完整p95/p99与范围见专题报告。
- 报告：`01.01_补充研究_56.235_伺服电机热模型Bootstrap_checkpoint的macOS_F_FULLFSYNC失败恢复与延迟观测.md`；原始数据：`resources/datasets/servo-checkpoint-durability-benchmark-run-227.json`。
- Run [48563582885](https://github.com/rexyll/RobotServoSystem/actions/runs/48563582885) success：Linux182/182、checkpoint54/54、21/21 CLI smoke；macOS checkpoint54项51通过/3项Linux专用skip，强刷新CLI smoke和benchmark artifact均成功。
- 01.01仍进行中；V1.0冻结基线未改变。结果只代表一次GitHub-hosted macOS临时卷，不是硬件掉电保证。


### 56.236 Bootstrap checkpoint F_FULLFSYNC不支持错误处理
- 新增文件描述符EINVAL/ENOTSUP与父目录描述符ENOTSUP失败关闭测试；显式强刷新请求失败不回退普通fsync。FRACAS/Taxonomy Run [#232](https://github.com/rexyll/RobotServoSystem/actions/runs/48570873604) 重跑后Linux与macOS job均success。

### 56.237 Bootstrap checkpoint F_FULLFSYNC目录ENOTSUP后的锁释放与重试
- 新增锁临界区组合故障测试；在父目录ENOTSUP时验证flock释放、同一sidecar重新加锁和故障解除后重试。测试提交ff2c36ea0ebf1c236586f794da2e62728cb7fbca，断言修正提交b2b0b600f7ba480170852d7a547da46dc56c922e。
- FRACAS/Taxonomy Run [#238](https://github.com/rexyll/RobotServoSystem/actions/runs/48575618632)最终成功（run_attempt=3）：macOS job `149289994733`与Linux validate job `149290115662`均success；macOS原生探测、checkpoint锁释放/重试、F_FULLFSYNC CLI smoke、benchmark及artifact上传步骤全部通过。此前两次macOS调度取消，第三次重跑完成双平台验收。生产代码和checkpoint/lock schema不变。


## 56.238 Bootstrap checkpoint F_FULLFSYNC目录ENOTSUP后的CLI进程恢复
- 新增正式CLI子进程故障注入：checkpoint达到COMPLETED并完成os.replace后，模拟父目录F_FULLFSYNC返回ENOTSUP；验收CLI失败退出、checkpoint可见、结果未发布、锁释放。
- 解除注入后，以相同输入、checkpoint路径及macos-fullfsync策略重启CLI，预期复用COMPLETED checkpoint并发布结果；保留真实硬件持久性声明边界。
- 初版测试提交7cac3a8747a418a4d3204b358e4dbf415e4290a5；修正内存恢复状态断言提交2890cf93ab73db6aa3a11b67dfdfa5981085e0d5。Run [#241](https://github.com/rexyll/RobotServoSystem/actions/runs/48587787122)最终success（attempt=2）：Linux job 149311455957 success，checkpoint专项58/58；macOS job 149311452997 success，macOS 26.7.2 arm64/Python3.15.2，58项中55通过/3项Linux专用进程控制skip；新CLI恢复测试、F_FULLFSYNC smoke、benchmark及artifact上传成功。Artifact 16425869302，SHA-256 `6cfb5512fe84eb87d1b31ae86b1be1224dc9d3d821ce0279a12a70a46d1ec41e`。


## 56.239 Bootstrap checkpoint恢复时的持久化同步策略继承
- 发现恢复CLI省略 `--checkpoint-durability` 时，旧默认值 `os-fsync` 会覆盖 checkpoint metadata 中保存的 `macos-fullfsync`，存在静默策略降级窗口。
- parser default 改为 `None`；增加策略解析函数，显式CLI值优先，省略时继承policy v1，无metadata旧v2继续 `os-fsync`，未知/损坏metadata fail closed。
- 新增策略解析测试与CLI子进程恢复测试，第二次启动省略参数后验证文件/目录F_FULLFSYNC trace及 `resume_count=1`。
- FRACAS/Taxonomy Run [#243](https://github.com/rexyll/RobotServoSystem/actions/runs/48594898439)最终成功（attempt=2）：Linux job 149656749550 checkpoint 60/60；macOS job 149656745905 checkpoint 60项57通过/3项Linux专用skip。macOS 26.7.3 arm64 / Python3.15.2，原生目录fsync、文件与目录F_FULLFSYNC、replace后目录F_FULLFSYNC、CLI smoke、benchmark和artifact步骤成功。
- 报告：`01.01_补充研究_56.239_伺服电机热模型Bootstrap_checkpoint恢复时的持久化同步策略继承与显式降级边界.md`；矩阵和流程图位于 `resources/datasets`、`resources/diagrams`。复用SRC-01-1084～1085，无新来源编号。
- 01.01仍进行中，01.02未启动；V1.0冻结的23个一级章节/269个二级任务保持不变。



## 56.240 Bootstrap checkpoint跨平台恢复策略失败关闭与显式覆盖
- 当 checkpoint 记录 `macos-fullfsync` 而恢复运行时不是 Darwin 或缺少 `F_FULLFSYNC` 时，省略参数应失败关闭；不允许静默降级。
- 失败时 checkpoint 字节不变、结果文件不存在，CLI 退出后同一 flock 可重新获取。显式传入 `os-fsync` 后，恢复成功并将 metadata 更新为 `os-fsync`。
- 新增 resolver 测试覆盖非 Darwin、Darwin 缺少强刷新接口、未知策略；CLI 子进程测试覆盖拒绝与显式覆盖完整闭环。
- FRACAS/Taxonomy Run [#245](https://github.com/rexyll/RobotServoSystem/actions/runs/48689234553) success：Linux job 149660014128 checkpoint 62/62；macOS job 149660013577 checkpoint 62项59通过/3项Linux专用skip。macOS 26.7.3 arm64 / Python3.15.2 原生 F_FULLFSYNC 探测成功。
- 报告：`01.01_补充研究_56.240_伺服电机热模型Bootstrap_checkpoint跨平台恢复策略失败关闭与显式覆盖验证.md`；矩阵和流程图位于 `resources/datasets`、`resources/diagrams`。01.01整体仍进行中，V1.0 23/269冻结基线不变。



## 56.241 Bootstrap checkpoint持久化策略metadata字段一致性与恢复失败关闭
- policy v1五字段严格校验：字段精确集合、版本、策略名、平台记录及文件/目录API之间的一致性。
- macos-fullfsync要求创建平台为darwin且两个API均为fcntl.F_FULLFSYNC；os-fsync要求两个API均为os.fsync，创建平台记录不与当前恢复平台绑定。
- checkpoint v2 JSON Schema新增if/then条件；CLI通过完整性哈希有效但语义矛盾的metadata时失败关闭，文件字节不变、结果不发布、flock释放，修复字段后重试成功。
- Run [#251](https://github.com/rexyll/RobotServoSystem/actions/runs/48695316851) success：Linux checkpoint64/64；macOS checkpoint64项61通过/3项Linux专用skip；新增解析器/CLI/schema测试均通过。
- 专题报告：`01.01_补充研究_56.241_伺服电机热模型Bootstrap_checkpoint持久化策略metadata字段一致性与恢复失败关闭.md`；矩阵和流程图在 `resources/datasets` 与 `resources/diagrams`。01.01整体仍进行中，V1.0基线23/269不变。

## 2026-12-11 Bootstrap checkpoint v2 metadata兼容边界（56.242）
- 只有缺少`durability_policy`字段的历史v2 checkpoint才兼容回退到`os-fsync`；字段显式存在但为null或其他非对象值时失败关闭。
- 已完成解析器矩阵与正式CLI恢复测试，Run [#253](https://github.com/rexyll/RobotServoSystem/actions/runs/48697505534)双平台成功。专题报告：`01_基础知识与术语/01.01_补充研究_56.242_Bootstrap_checkpoint_durability_policy缺失与显式null兼容语义.md`；CSV与流程图位于resources/datasets和resources/diagrams。


## 2026-12-11 Bootstrap checkpoint policy_version数值语义（56.243）
- 按JSON Schema 2020-12整数语义，数值1和1.0等价；运行时允许二者，同时排除Python bool。1.25、true/false、字符串、null均拒绝。
- Schema增加policy_version整数类型约束，并显式标注checkpoint format_version及replicate state_version的整数类型。
- 解析器和CLI测试通过：有效的1.0 checkpoint可恢复，下次保存规范化为整数1。Run [#255](https://github.com/rexyll/RobotServoSystem/actions/runs/48702318634)双平台成功，Linux 68/68、macOS 65通过/3项Linux专用skip。
- 专题报告：`01.01_补充研究_56.243_Bootstrap_checkpoint_policy_version的JSON_Schema整数语义与运行时一致性.md`；数值矩阵、流程图和官方规范摘要位于resources相应子目录。


## 2026-12-11 Bootstrap checkpoint resume_count验证（56.244）
- 发现原运行时用`int(checkpoint.get("resume_count", 0))`兼容了Schema不接受的输入：字段缺失、bool、数字字符串、小数截断和负数。
- 现在严格要求字段存在、非负、有限且为JSON整数值；允许0.0等零小数部分数值，但不接受bool/字符串/null/小数/负数。成功恢复后计数规范化为整数。
- Run [#258](https://github.com/rexyll/RobotServoSystem/actions/runs/48703821189)双平台成功：Linux 70/70；macOS 70项中67通过/3项Linux专用skip。专题报告、CSV、Mermaid和官方Python文档摘要已归档。


## 2026-12-11 Bootstrap checkpoint status枚举一致性（56.245）
- 恢复入口此前未校验必需字段status，直接将其覆盖为IN_PROGRESS；现严格接受字符串IN_PROGRESS或COMPLETED，缺失、错误类型和未知枚举值失败关闭。
- 新增Schema枚举矩阵及正式CLI故障恢复测试，证明非法状态不会发布结果或改写checkpoint，失败退出释放flock；修复为COMPLETED后重试成功。
- FRACAS/Taxonomy Run [#262](https://github.com/rexyll/RobotServoSystem/actions/runs/48706099722) success：Linux/macOS checkpoint专项均72项通过，macOS 3项Linux专用进程控制测试按设计跳过。
- 专题报告：`01.01_补充研究_56.245_Bootstrap_checkpoint_status枚举与恢复失败关闭.md`；CSV、流程图和JSON Schema规范摘要位于resources/datasets、resources/diagrams和resources/webpages。


## 2026-12-11 内部研究 56.246

- checkpoint v2 顶层random_seeds与当前输入案例的随机种子数组进行有序一致性校验；缺失、非法、重复、数值或顺序不匹配时失败关闭。
- JSON整数值表示的integral float兼容并规范化为int；Schema补充数组长度、唯一性和有符号32位范围。
- 研究报告：`01.01_补充研究_56.246_Bootstrap_checkpoint随机种子与当前运行定义一致性.md`；验收矩阵和流程图位于resources/datasets、resources/diagrams。


### 56.246 最终CI验收

- FRACAS/Taxonomy Run [#264](https://github.com/rexyll/RobotServoSystem/actions/runs/48724118762)：Linux checkpoint专项74/74；macOS 74项中71通过、3项Linux专用测试按设计skip；Schema、CLI smoke及恢复smoke全部成功。
- Servo safety timing audit Run [#493](https://github.com/rexyll/RobotServoSystem/actions/runs/48724118750)：test和collector-integration-smoke成功。
- 不代表物理掉电、HIL或伺服实机验证。


## 2026-12-11 内部研究 56.247

- checkpoint历史计划数组必须符合Schema长度2～8、整数值20～500、唯一和严格递增约束；随后才允许与当前计划执行精确前缀比较。
- integral float按JSON整数语义接受并规范化为int；缺失、空/短/过长、非整数、越界、重复、乱序和非前缀数据拒绝。
- 当前输入计划在checkpoint创建/恢复入口先验证，防止无效输入先持久化。
- 报告：`01.01_补充研究_56.247_Bootstrap_checkpoint计划数组Schema约束与恢复前缀校验.md`；矩阵和流程图位于resources。FRACAS/Taxonomy Run #266 双平台验收通过。


### 56.247 最终CI验收

- FRACAS/Taxonomy Run [#266](https://github.com/rexyll/RobotServoSystem/actions/runs/48724660556)：Linux checkpoint专项76/76；macOS 76项中73通过、3项Linux专用进程控制测试按设计skip；Schema、CLI smoke和完成态恢复smoke成功。
- Servo safety timing audit Run [#495](https://github.com/rexyll/RobotServoSystem/actions/runs/48724660522)：test与collector-integration-smoke成功。
- macOS原生目录/文件F_FULLFSYNC probe及4 KiB benchmark artifact上传成功。未进行实物掉电、HIL或伺服实机测试。


## 2026-12-11 内部研究 56.248
- checkpoint v2恢复入口对replicate_cache全部缓存项进行Schema形状和运行时语义验证，不因条目未被本轮计算访问而跳过校验。
- cache key与case_fingerprint分别要求64位小写SHA-256；外层key在参数规范化前计算，内部指纹在参数规范化后计算，不要求相等。state/attempt字段、数值计数、LR失败语义、RNG状态和observed数据均进行验证。
- integral float按JSON整数数值语义规范化；无效条目在checkpoint状态变更与结果发布前拒绝。
- 报告：`01.01_补充研究_56.248_Bootstrap_checkpoint缓存条目全量Schema与运行时语义校验.md`；矩阵、流程图和来源摘要位于resources。
- FRACAS/Taxonomy Run [#286](https://github.com/rexyll/RobotServoSystem/actions/runs/48727069047)：Linux checkpoint专项78/78；macOS 75通过/3项Linux进程控制测试按设计skip；Schema与CLI恢复smoke成功。
- Servo safety audit Run [#504](https://github.com/rexyll/RobotServoSystem/actions/runs/48727147168)：test与collector-integration-smoke成功。
- 01.01整体仍进行中。


## 2026-12-11 内部研究 56.249
- checkpoint status=COMPLETED必须有completed_overall_status；字段存在时始终必须是string。
- IN_PROGRESS阶段仍允许该字段缺失，也允许保留上次完成态的string结果。Schema条件约束与运行时失败关闭一致。
- 报告：`01.01_补充研究_56.249_Bootstrap_checkpoint完成态结果元数据与状态一致性.md`；CSV矩阵、Mermaid流程图位于resources。
- FRACAS/Taxonomy Run [#290](https://github.com/rexyll/RobotServoSystem/actions/runs/48728371685)：Linux checkpoint专项80/80；macOS 77通过、3项Linux专用进程控制测试按设计skip。
- Servo safety audit Run [#510](https://github.com/rexyll/RobotServoSystem/actions/runs/48728465570)：test与collector-integration-smoke成功。


## 56.250 Bootstrap checkpoint锁sidecar Schema实例验证
- 扩展真实.lock sidecar测试，核验必需字段、额外字段禁用、字段类型/常量、PID、hostname、UTC-Z时间戳和SHA-256格式；保留内核flock排他性断言。
- FRACAS/Taxonomy Run [#48730113047](https://github.com/rexyll/RobotServoSystem/actions/runs/48730113047) 与 Servo safety audit Run [#48730113108](https://github.com/rexyll/RobotServoSystem/actions/runs/48730113108)成功。

## 56.251 CLI结果原子发布POSIX目录同步回退
- POSIX结果发布统一复用_fsync_directory，缺少O_DIRECTORY时回退到O_RDONLY + fstat/S_ISDIR；非POSIX行为保持不变。
- 新增正常回退、非目录拒绝和replace后可见提交测试。FRACAS/Taxonomy Run [#48733096956](https://github.com/rexyll/RobotServoSystem/actions/runs/48733096956) Linux 82/82；macOS 79通过/3项Linux专用skip。

## 56.252 CLI结果父目录fsync失败后的checkpoint恢复闭环
- 新增正式CLI子进程故障注入：在结果路径已可见且目录描述符同步时注入EIO，验证结果可见、checkpoint保持COMPLETED、锁释放和无临时文件。
- 关闭注入并重启CLI，复用完成态checkpoint成功发布结果，resume_count递增到1。仅修改测试，不改变生产运行时或checkpoint格式。
- 报告：01.01_补充研究_56.252_CLI结果父目录fsync失败后的checkpoint恢复闭环.md；CSV和Mermaid位于resources。
- FRACAS/Taxonomy Run [#48734773007](https://github.com/rexyll/RobotServoSystem/actions/runs/48734773007) success：Linux 83/83；macOS 80通过/3项Linux专用skip，两个job均success。


## 56.253 CLI结果父目录打开失败后的checkpoint恢复闭环
- 新增正式CLI子进程故障注入：结果os.replace已完成且输出文件可见时，使父目录os.open返回EACCES。
- 验证checkpoint仍为COMPLETED、resume_count=0、锁释放且没有临时文件；关闭注入重启CLI，复用checkpoint并发布成功，resume_count=1。
- 报告：01.01_补充研究_56.253_CLI结果父目录打开失败后的checkpoint恢复闭环.md；CSV与Mermaid流程图位于resources。
- FRACAS/Taxonomy Run [#48735871940](https://github.com/rexyll/RobotServoSystem/actions/runs/48735871940) success：Linux 84/84；macOS 81通过/3项Linux专用skip。新增测试两平台均通过。
- 本轮只修改测试及知识库文档，不改生产运行时、checkpoint schema或锁实现；不代表实物存储/掉电/HIL验证。


## 56.254 CLI结果父目录fstat失败后的checkpoint恢复闭环
- 在结果os.replace完成、父目录已打开后，对目标目录fd的os.fstat注入EIO，覆盖不同于open失败与fsync失败的系统调用边界。
- 验证finally关闭目录fd（关闭后fstat返回EBADF）、结果仍可见、checkpoint保持COMPLETED、flock释放及重试恢复；恢复后resume_count=1。
- 报告：01.01_补充研究_56.254_CLI结果父目录fstat失败后的checkpoint恢复闭环.md；CSV和Mermaid位于resources。
- FRACAS/Taxonomy Run [#48739854297](https://github.com/rexyll/RobotServoSystem/actions/runs/48739854297) success：Linux 85/85；macOS 82通过/3项Linux专用skip。新增测试两平台均通过。
- 本轮只修改测试与知识库文档，不改生产运行时、checkpoint schema或锁实现；不代表真实文件系统故障/掉电/HIL验证。


## 56.255 CLI结果父目录close边界错误后的checkpoint恢复闭环
- 覆盖目录同步的finally阶段：先确认结果父目录os.fsync成功，再调用真实os.close释放fd，并在close边界注入EIO。
- 验证fd释放（raw fstat返回EBADF）、结果仍可见、checkpoint保持COMPLETED、flock释放及重试恢复；恢复后resume_count=1。
- 报告：01.01_补充研究_56.255_CLI结果父目录close失败后的checkpoint恢复闭环.md；CSV和Mermaid位于resources。
- FRACAS/Taxonomy Run [#48741403277](https://github.com/rexyll/RobotServoSystem/actions/runs/48741403277) success：Linux 86/86；macOS 83通过/3项Linux专用skip。新增测试两平台均通过。
- 仅模拟真实close成功后包装器报告错误；不代表实际OS close syscall失败语义，不代表真实文件系统/掉电/HIL验证。


## 56.256 完成态checkpoint父目录close失败后的CLI恢复闭环
- 将checkpoint目录与result输出目录分开；对最终COMPLETED checkpoint完成os.replace和父目录fsync后，执行真实目录fd close，再于关闭边界注入EIO。
- 验证CLI在result发布前失败，完成态checkpoint及缓存可读、resume_count=0、fd关闭且flock释放；关闭故障重启后复用checkpoint完成result发布，resume_count=1。
- 报告：01.01_补充研究_56.256_完成态checkpoint父目录close失败后的CLI恢复闭环.md；CSV和Mermaid位于resources。
- FRACAS/Taxonomy Run [#48742413701](https://github.com/rexyll/RobotServoSystem/actions/runs/48742413701) success：Linux 87/87；macOS 84通过/3项Linux专用skip。新增测试两平台均通过。
- 仅模拟真实close成功后包装器报告错误；不代表真实OS close syscall失败语义，不代表真实文件系统/掉电/HIL验证。


## 56.257 IN_PROGRESS checkpoint进度记录目录close错误后的恢复与attempt复用
- 在至少一条attempt_record已进入IN_PROGRESS checkpoint后，父目录fsync成功，真实close释放fd，再于关闭边界注入EIO。
- 验证CLI异常处理器可再次保存当前cache；首次失败后checkpoint仍为IN_PROGRESS、attempt保留、result未发布、flock释放。重启后复用进度attempt，bootstrap_replicates_reused大于0并完成。
- 报告：01.01_补充研究_56.257_IN_PROGRESS_checkpoint进度记录目录close错误后的恢复与attempt复用.md；CSV和Mermaid位于resources。
- FRACAS/Taxonomy Run [#48744545304](https://github.com/rexyll/RobotServoSystem/actions/runs/48744545304) success：Linux 88/88；macOS 85通过/3项Linux专用skip。新增测试两平台均通过。
- 仅模拟真实close成功后包装器报告错误；不代表真实close syscall失败语义，不代表真实文件系统/掉电/HIL验证。


## 56.258 IN_PROGRESS checkpoint临时文件fsync失败后的attempt保留与恢复闭环
- 对包含至少一条attempt_records的IN_PROGRESS checkpoint临时文件，在os.replace前注入文件fd fsync EIO；验证失败快照未替换、临时文件清理、CLI异常处理器补写checkpoint并保留attempt。
- 关闭注入后重启，复用进度checkpoint，bootstrap_replicates_reused>0、resume_count=1，最终结果成功发布。
- 报告：01.01_补充研究_56.258_IN_PROGRESS_checkpoint临时文件fsync失败后的attempt保留与恢复闭环.md；CSV和Mermaid位于resources。
- FRACAS/Taxonomy Run [#48756897583](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583)：Linux validate job [149886548704](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583/job/149886548704) success，checkpoint/CLI专项89/89通过；macOS portability job [149886549085](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583/job/149886549085) success，专项89项中86项通过、3项Linux专用进程控制测试按设计skip。新增临时文件fsync故障测试两平台均为ok；macOS原生目录同步探测、F_FULLFSYNC smoke和4 KiB benchmark成功，artifact [16508161745](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583/artifacts/16508161745)已上传。
- 本轮为os.replace前文件fsync故障的软件注入测试，不代表真实文件系统/掉电/HIL验证。


## 56.259 IN_PROGRESS checkpoint临时文件close边界错误后的attempt保留与恢复闭环
- 研究报告：01.01_补充研究_56.259_IN_PROGRESS_checkpoint临时文件close边界错误后的attempt保留与恢复闭环.md
- CSV和Mermaid：resources/datasets/servo-cli-in-progress-checkpoint-file-close-recovery-56-259.csv；resources/diagrams/servo-cli-in-progress-checkpoint-file-close-recovery-56-259.mmd
- Linux CI checkpoint/CLI专项90/90通过；macOS portability专项90项中87项通过、3项Linux专用进程控制测试按设计skip；双平台CI最终success。首轮失败源于测试夹具没有在恢复子进程关闭一次性故障开关，已修复。
- 测试仅模拟真实close成功后报告错误的上下文管理器边界，不代表真实close syscall失败或物理持久性验证。


## 56.260 IN_PROGRESS checkpoint临时文件os.replace失败后的attempt保留与恢复闭环
- 研究报告：01.01_补充研究_56.260_IN_PROGRESS_checkpoint临时文件os.replace失败后的attempt保留与恢复闭环.md
- CSV和Mermaid：resources/datasets/servo-cli-in-progress-checkpoint-replace-recovery-56-260.csv；resources/diagrams/servo-cli-in-progress-checkpoint-replace-recovery-56-260.mmd
- Linux专项91/91通过；macOS专项91项中88项通过、3项Linux专用进程控制测试按设计skip；双平台CI通过。
- 首轮macOS注入未命中源于/var与/private/var路径别名；测试夹具已改用realpath规范化，不涉及生产代码。


## 56.261 checkpoint临时文件清理失败时的原始同步异常保留与残留可观测性
- 新增组合故障测试：候选checkpoint文件同步EIO后，finally unlink再失败EACCES；检查异常上下文保留、旧checkpoint字节不变及残留临时文件可观测。
- 报告：01.01_补充研究_56.261_checkpoint临时文件清理失败时的原始同步异常保留与残留可观测性.md；CSV和Mermaid位于resources。
- 仅新增测试和证据材料，未修改生产运行时、checkpoint v2 Schema、durability policy、flock或算法；CI待确认。


## 56.262 checkpoint临时文件写入期间硬链接别名竞态防护
- 在候选临时文件同步期间注入原checkpoint硬链接别名，验证os.replace前的二次单链接检查拒绝保存、原文件不变、临时文件清理及旧checkpoint恢复。
- 报告：01.01_补充研究_56.262_checkpoint临时文件写入期间出现硬链接别名时的原子保存拒绝与清理.md；CSV和Mermaid位于resources。
- 仅新增测试和证据材料；CI待确认。


## 56.263 checkpoint目标inode替换检测
- 在checkpoint原子保存期间记录并复核目标路径的设备号/inode，检测初始检查后、os.replace前已发生的目标替换，失败关闭并清理临时文件。
- 测试验证旧目标与外部替换内容均保留，不会覆盖替换文件。
- 报告、CSV和Mermaid位于章节目录及resources；生产代码/测试提交分别为 ff97822 / 75294c9。
- CI待确认；该检查不消除身份比较与os.replace之间的剩余TOCTOU窗口。


## 56.276 CLI输出原子发布dirfd迁移与Windows句柄设计
- POSIX CLI输出写入改为固定父目录FD：临时文件O_EXCL创建、write/fsync、父目录与目标inode预检、dirfd相对replace、目录FD dup+fsync、异常时dirfd相对unlink。
- 新增父目录rename/recreate前后、target检查前后basename替换竞态测试；明确最终target stat不是CAS，最后检查后仍可发生basename竞争；父目录最终检查后rename可能已在displaced原目录对象提交，随后post-check抛错。
- 保持新文件0600、既有permission bits保留；replace后目录fsync失败表示结果可能可见但崩溃持久性未确认。Windows仍走旧路径式兼容writer。
- Windows API研究确认FILE_RENAME_INFO.RootDirectory可以用目录HANDLE解析相对target basename；结合SetFileInformationByHandle(FileRenameInfo)形成未来原生发布候选。研究还覆盖CreateFileW reparse/share mode、FileId/link count、LockFileEx和按HANDLE读取DACL。候选设计未实现、未在Windows runner验证。
- 报告：01.01_补充研究_56.276_CLI输出原子发布dirfd迁移与Windows句柄设计.md；CSV：resources/datasets/servo-cli-output-dirfd-and-win32-56-276.csv；Mermaid：resources/diagrams/servo-cli-output-dirfd-migration-56-276.mmd；Windows API摘要：resources/webpages/windows-native-handle-file-operations-56-276.md；SRC-01-1115至1125登记于resources/sources.md。
- 最终代码/测试验收Run #48942195483成功；Linux/macOS测试通过，Windows job仅为标准库dir_fd能力探针，不代表原生Win32 HANDLE锁/rename已实现。
- 本轮不改变V1.0冻结基线23/269、checkpoint v2、lock metadata v1、flock协议、durability policy、算法或CLI参数；仍只改main，没有新建分支。
- 本轮仅为POSIX本地文件系统软件测试与Windows API方案研究；不代表真实断电、HIL、实机伺服或用户生产文件系统验证。
- 当前研究游标56.276；01.01进行中，01.02未启动。下一步56.277：Windows原生HANDLE/LockFileEx/FILE_RENAME_INFO相对目录rename原型与Windows CI矩阵验证，并补全POSIX路径祖先reparse/symlink威胁模型。

- 最终CI Run [48942195483](https://github.com/rexyll/RobotServoSystem/actions/runs/48942195483) success：Linux validate 51/51 workflow steps、checkpoint/CLI专项106/106；macOS portability 12/12 steps、专项106项中103通过/3项Linux专属skip，F_FULLFSYNC smoke和4 KiB benchmark artifact成功；Windows 7/7 steps仅验证Python标准库dir_fd能力，不代表Win32原生HANDLE锁实现。


## 56.277 Win32 HANDLE原型与POSIX祖先路径符号链接边界
- POSIX安全边界实测：56.276的最终parent目录O_NOFOLLOW并不约束全部祖先组件。确定性测试在Path.resolve后、最终parent os.open前将祖先目录替换为symlink，当前生产writer随后把输出发布到被重定向目录；FD/path身份复核同时观察到重定向目录，因此无法发现最初目标目录已被替换。
- 新增逐级目录FD原型：从绝对根目录FD开始，对每个路径组件相对父FD执行O_DIRECTORY|O_NOFOLLOW open；Linux/macOS均拒绝静态symlink与“解析后替换祖先组件”的竞态。56.277未修改生产writer；正式修复候选是从可信root/anchor逐级固定parent目录FD，之后输出操作全部使用最终pinned FD。Linux可评估openat2(RESOLVE_NO_SYMLINKS)，macOS采用逐级openat组件遍历候选。
- Windows独立ctypes原型通过CreateFileW、GetFileInformationByHandleEx(FileIdInfo/FileStandardInfo/FileAttributeTagInfo)、GetSecurityInfo/GetAclInformation、LockFileEx及share-mode/reparse探针。FileId/link count/owner+DACL、跨进程独占锁、FILE_SHARE_DELETE禁用后的rename阻断、最终symlink tag均通过。
- Win32 FileRenameInfo对照实验：RootDirectory=NULL+全限定目标路径控制组成功；相同source HANDLE和FILE_RENAME_INFO缓冲区改为非空目录HANDLE+相对basename时，GitHub windows-latest返回ERROR_INVALID_PARAMETER(87)。Microsoft Win32 FILE_RENAME_INFO文档明确允许该形式；Microsoft Q&A工作人员答复指出87不能识别具体参数或证明违反Win32契约。该probe记录的是runner观察，不是“Win32不支持RootDirectory”的结论。
- 父目录HANDLE rename/reuse测试因runner对移动仍打开目录返回ERROR_ACCESS_DENIED(5)而按环境限制skip；因此未能验证移动父目录后继续用原HANDLE相对rename子文件。没有采用NtSetInformationFile等未文档化API作为生产方案。
- 最终CI Run [48951137724](https://github.com/rexyll/RobotServoSystem/actions/runs/48951137724) success：Linux POSIX 27项既有原型/2项平台skip，祖先symlink 4/4；macOS POSIX 27项/1项平台skip，祖先symlink 4/4；Windows HANDLE专项5项/4通过/1项父目录移动环境skip；Windows relative RootDirectory probe观察到ERROR_INVALID_PARAMETER(87)。三个job全部success。
- 报告：`01.01_补充研究_56.277_Win32_HANDLE原型与POSIX祖先路径符号链接边界.md`；CSV：`resources/datasets/servo-win32-handle-and-posix-ancestor-56-277.csv`；Mermaid：`resources/diagrams/servo-win32-handle-and-posix-ancestor-56-277.mmd`；Windows/ POSIX摘要见对应resources/webpages；SRC-01-1126至1130登记在resources/sources.md。
- 本轮未修改生产代码、checkpoint v2、lock metadata v1、flock、durability policy、算法或CLI参数；V1.0 23/269冻结基线保持；仅main分支，无新分支；未迁移MotionControlAlgorithms。
- 本轮验证仅为GitHub-hosted runner本地文件系统/API软件实验，不代表NFS/SMB、复杂ACL、多机、真实掉电、HIL或实机伺服。
- 研究游标56.277；01.01继续进行中，01.02未启动。下一步56.278：对Win32 relative RootDirectory错误87做一变量诊断（内存转储、结构/访问/文件系统/path类型、Process Monitor/WinDbg）并评估是否需要单独Native API diagnostic PoC；同时设计逐级parent dirfd打开的最小生产补丁与正式CLI竞态回归。



## 56.278 POSIX逐组件dirfd生产加固与Win32 RootDirectory错误87诊断
- POSIX CLI输出的父目录打开从一次完整路径`O_NOFOLLOW`调整为从`/`起步、逐组件相对已固定parent FD执行`O_DIRECTORY | O_NOFOLLOW`。正式竞态测试在`Path.resolve()`之后注入祖先目录rename+symlink替换，要求writer fail closed、旧输出字节不变、redirected目录没有结果文件或临时文件。
- 保留原有pinned parent FD原子发布序列：temp O_EXCL/no-follow创建、write/fsync、target/parent身份检查、dirfd相对replace、目录fsync和相对unlink；不改变checkpoint v2、lock metadata v1、flock、durability policy、算法与CLI参数。
- 限制：当前`Path.resolve(strict=False)`仍先于组件遍历；本轮证明的是resolve之后的祖先替换被拒绝，不证明resolve执行本身不存在竞态，也不代表应用路径根目录授权/全路径CAS。
- Windows诊断矩阵：Windows Server 2025 build 26100、Python 3.15.2 64-bit、NTFS。RootDirectory=NULL全限定路径和NULL-root当前目录相对basename成功；非空目录HANDLE+相对basename在跨目录、同目录、去除OPEN_REPARSE_POINT和增加FILE_LIST_DIRECTORY四个变体均返回87。结构大小24、字段偏移0/8/16/20、UTF-16字节长度和buffer hex均写入runner日志。Win32公开文档仍允许RootDirectory相对名称，不能将87推断为API不支持或确认根因。
- 最终专项CI Run [48962004152](https://github.com/rexyll/RobotServoSystem/actions/runs/48962004152)三个job全部success：Linux正式checkpoint/CLI 107/107、macOS 107项中104通过/3项Linux专属skip；两平台祖先symlink测试4/4。Windows HANDLE 5项/4通过/1项移动打开目录测试因ERROR_ACCESS_DENIED环境skip。
- 报告：`01.01_补充研究_56.278_POSIX逐组件dirfd生产加固与Win32RootDirectory错误87诊断.md`；CSV：`resources/datasets/servo-posix-parent-dirfd-and-win32-rename-diagnostics-56-278.csv`；Mermaid：`resources/diagrams/servo-posix-parent-dirfd-and-win32-rename-diagnostics-56-278.mmd`；POSIX/Windows研究摘要在`resources/webpages`；SRC-01-1131至1132已登记于`resources/sources.md`。
- 不变项：V1.0 23/269冻结基线、checkpoint v2、lock metadata v1/Schema、flock、durability、算法和CLI参数保持；只用main，无新分支；未迁移MotionControlAlgorithms。
- 下一步56.279：用Windows SDK原生C/C++最小程序对照SetFileInformationByHandle(FileRenameInfo)，定位87是否源自ctypes结构/调用层；继续分析POSIX `Path.resolve()`自身竞态和可信路径根目录策略。


## 56.279 Win32原生FILE_RENAME_INFO对照（进行中）
- 新增Windows SDK原生C++探针`resources/tools/win32_file_rename_rootdirectory_native_probe.cpp`，由MSVC编译并在Windows Server 2025 runner执行；跨目录相对basename + 非空目标目录HANDLE仍返回ERROR_INVALID_PARAMETER(87)，因此问题不只是Python ctypes独有。
- 原生探针绝对路径NULL-root控制组成功；跨目录RootDirectory HANDLE即使追加UTF-16 NUL仍返回87。同目录NULL-root no-NUL结果尚不稳定，NUL variant返回TRUE，需进一步复核。
- 运行环境通过RtlGetVersion确认10.0 build26100，NTFS；GetVersionEx无manifest时曾误报6.2，已改为RtlGetVersion。
- POSIX方面明确Path.resolve(strict=False)仍在component walk前执行；当前修复没有证明resolve本身的竞态安全，也未定义可信应用根目录策略。本轮未改生产POSIX实现。
- CI Run [48967921163](https://github.com/rexyll/RobotServoSystem/actions/runs/48967921163)三个job全部success：Linux/macOS各27项dirfd原型、4项祖先symlink回归和107项正式checkpoint/CLI；Windows原生SDK探针编译运行成功。Linux正式测试107/107；macOS 104通过、3项Linux专属skip。
- 研究报告`01.01_补充研究_56.279_Win32原生FILE_RENAME_INFO对照与POSIX路径解析边界.md`、CSV、Mermaid、Windows网页摘要和SRC-01-1133至1135已归档。
- 下一步：稳定同目录NULL-root no-NUL/NUL对照，使用ProcMon/WinDbg定位跨目录RootDirectory调用底层拒绝点；制定POSIX可信root FD输入策略及resolve阶段威胁模型。

## 56.279 Win32 FILE_RENAME_INFO严格对照补充
- 原生C++探针增加source HANDLE最终路径、File ID交叉验证、同目录非空RootDirectory对照；同目录NULL-root A/B使用相同basename与FileNameLength，仅缓冲区是否包含UTF-16 NUL不同。
- Win32 FILE_RENAME_INFO文档对NUL存在两处表述：FileNameLength明确说不要求终止NUL，FileName[1]又描述为NUL-terminated；no-NUL和NUL变体均保留为实测对照，不预先判定no-NUL无效。
- 有效NUL输入：同目录NULL-root和绝对路径NULL-root成功；同目录、跨目录非空RootDirectory HANDLE均观察到ERROR_INVALID_PARAMETER(87)，根因未定位。
- Run [48969369830](https://github.com/rexyll/RobotServoSystem/actions/runs/48969369830) Linux/macOS/Windows三个专项job全部success；正式checkpoint/CLI Linux107/107，macOS104通过/3项Linux专属skip；Windows原生SDK C++探针编译和执行成功。
- 资源：datasets/win32-file-rename-rootdirectory-probe-followup-56-279.csv；diagrams/win32-file-rename-rootdirectory-probe-sequence-56-279.mmd；webpages/windows-native-file-rename-rootdirectory-probe-followup-56-279.md；来源SRC-01-1138。
- 仍需本地ProcMon/WinDbg确定错误87底层状态；POSIX可信root FD语义未决，未修改生产writer。


## 56.279 WDK RootDirectory access-mask矩阵
- WDK规定同目录简单改名使用RootDirectory=NULL；跨目录相对basename使用非空目标目录HANDLE，并建议HANDLE只申请FILE_TRAVERSE | FILE_READ_ATTRIBUTES。
- 同一跨目录basename、FileNameLength 88 bytes、NUL终止、buffer 110 bytes、source/share flags一致条件下，0xA0、0x200A0、0xA2、0x200A2四档目标目录访问权限均返回ERROR_INVALID_PARAMETER(87)。目标未出现，source HANDLE身份不变。
- Run [48979796885](https://github.com/rexyll/RobotServoSystem/actions/runs/48979796885)专项Linux/macOS/Windows job全部success；总体验证Run [48979796894](https://github.com/rexyll/RobotServoSystem/actions/runs/48979796894) success。
- 资源：datasets/win32-rootdirectory-access-mask-matrix-56-279.csv；webpages/windows-rootdirectory-access-mask-matrix-56-279.md；来源SRC-01-1140。
- 当前未定位错误87底层原因；尚需本地ProcMon/WinDbg证据；未修改生产writer或采用Native API workaround。

## 56.279 Win32 FileRenameInfoEx 信息类A/B诊断
- 原生C++探针新增扩展信息类FileRenameInfoEx，对照此前FileRenameInfo跨目录RootDirectory失败。两个case固定同一basename、同一source/target HANDLE访问与share、WDK最小目标目录权限0xA0、FileNameLength=88 bytes、dwBufferSize=110 bytes且追加UTF-16 NUL；扩展信息类Flags=0，legacy ReplaceIfExists=FALSE。
- 本次只变更SetFileInformationByHandle信息类及其首DWORD解释，不使用replace/POSIX扩展标志；结果以Windows runner实际日志为准。
- 代码提交02529883c7ce76cf7b4e11ca7ea2428726ed16d6；专项Run 48980896735和验证Run 48980896788均success，Windows原生C++ job通过。
- 官方来源SRC-01-1141/1142，项目实测结果随后登记SRC-01-1143。当前无ProcMon/WinDbg原始trace或底层NTSTATUS；不修改生产writer或采用Native API替代。

- 实测结果：Windows Server 2025 build26100 / NTFS，legacy FileRenameInfo(3)与FileRenameInfoEx(22, Flags=0)跨目录相对basename + 非空RootDirectory HANDLE均返回ERROR_INVALID_PARAMETER(87)；目标文件不存在，source File ID稳定且HANDLE最终路径不变，cleanup成功。此处仅排除“只换成扩展类就成功”，不能定位底层原因。
- CSV与方法摘要见resources/datasets/win32-file-renameinfo-class-ab-56-279.csv、resources/webpages/windows-file-renameinfo-class-ab-56-279.md；仍未取得本地ProcMon/WinDbg或NTSTATUS。


## 56.279 Win32 wrapper 与 Native service 状态差异
- Windows Server 2025 build26100 / NTFS上，Win32 FileRenameInfo(3)与FileRenameInfoEx(22)跨目录RootDirectory case均FALSE/87；同一source/target HANDLE和缓冲区随后经NtSetInformationFile Native class 10/65均返回NTSTATUS=0并实际完成重命名，target File ID与原source一致。
- 这说明文件系统/Native rename路径能够完成该操作，Win32 SetFileInformationByHandle调用路径有不同表现；具体参数验证/封送/内部调用步骤仍需API跟踪，不能只凭此结果确定单一根因。Native接口只用于诊断，不作为生产替代。
- 归档CSV和方法说明见resources/datasets/win32-ntsetinformationfile-status-diagnostic-56-279.csv、resources/webpages/windows-native-ntstatus-diagnostic-56-279.md；官方来源SRC-01-1144至1146、项目证据SRC-01-1147。
- CI专项Run 48981370282与总体验证Run 48981370287全部success；仍需本机WinDbg/ProcMon进一步验证用户环境。


## 56.279 重命名后目录 HANDLE 复用与DELETE权限/并发状态跨版本差异
- 第三方Windows 10 build19045 / NTFS独立报告称，目录HANDLE自身rename后沿用到下一层会STATUS_SHARING_VIOLATION，重开后成功；该PR尚未合并。
- 本仓库Server2025 build26100 / NTFS精确匹配对方profile后old/reopen两种方式均成功；Server2022 build20348 / NTFS出现sharing violation。后续已拆出两类条件：其一，在没有其它同目录DELETE staging HANDLE并发打开的fresh/reopened测试中，RootDirectory自身DesiredAccess含DELETE的两个2×2格失败；其二，同目录对象上另一个DELETE-capable staging HANDLE仍打开时，即使预先打开的RootDirectory HANDLE不含DELETE也失败。
- Server2022关闭staging DELETE HANDLE后，同一个预先打开的restricted RootDirectory HANDLE无需重开即可成功；按路径reopen也成功。Server2025三个状态均成功。因此不能简单归因为“self-renamed handle不可复用”，也不能把2×2单因素矩阵套用到仍有并发staging handle的情况。
- 数据见`resources/datasets/win32-renamed-root-handle-lifecycle-56-279.csv`、`resources/datasets/win32-rootdirectory-delete-access-share-matrix-56-279.csv`、`resources/datasets/win32-preopened-restricted-root-handle-concurrency-56-279.csv`；方法见对应webpages；来源SRC-01-1148至1150、1153、1157。


## 56.279 same-parent RootDirectory 0x81 实验
- Server2025 build26100 / NTFS上，same-parent非空RootDirectory 0x81（LIST_DIRECTORY|READ_ATTRIBUTES，无TRAVERSE）且无显式NUL时，Win32 FileRenameInfo仍返回87；同一HANDLE/缓冲区的Native class10返回STATUS_SUCCESS并完成rename，File ID匹配。
- 当前runner的结果说明缺少FILE_TRAVERSE不能单独解释该87。Microsoft Q&A答复指出Win32文档允许relative FileName配non-null RootDirectory且未排除same-parent；WDK Native DDI的NULL-root guidance不是Win32禁止条款。本次100-byte buffer比WDK DDI最小长度说明短4 bytes，Native成功仅是观察，不是兼容性契约。归档CSV/方法见resources/datasets/win32-same-parent-rootdirectory-access-0x81-56-279.csv和resources/webpages/windows-same-parent-rootdirectory-access-0x81-56-279.md。


## 56.279 WDK缓冲区与RootDirectory DELETE权限跨版本矩阵
- 跨目录case已使用WDK最小结构长度buffer114 bytes（sizeof FILE_RENAME_INFO 24 + FileName 88 + UTF16 NUL 2），Server2022 build20348和Server2025 build26100上Win32 FileRenameInfo(3)/FileRenameInfoEx(22)仍87；Native class10/65均STATUS_SUCCESS并完成rename。排除buffer少4 bytes作为跨目录87的充分解释。
- RootDirectory HANDLE DesiredAccess中的DELETE × ShareMode中的FILE_SHARE_DELETE 2×2（同目录无其它DELETE-capable staging handle并发打开）：Server2022含DELETE access的两格0xC0000043、不含DELETE的两格success；share-delete开关不改变结果。Server2025四格均success。另有并发对照证明Server2022须先关闭另一个DELETE-capable staging HANDLE，受限旧RootDirectory handle才能继续使用。
- 先前Server2022 self-renamed旧HANDLE和reopened HANDLE均失败，是因为两格共同含DELETE access，不能据此宣称句柄生命周期本身是原因。数据见`resources/datasets/win32-rootdirectory-delete-access-share-matrix-56-279.csv`与`resources/datasets/win32-rootdirectory-crossdir-wdk-minimum-buffer-56-279.csv`；方法与来源SRC-01-1152/1153。


## 56.279 WinDbg本机调用边界采集准备
- 已归档WinDbg x64命令模板`resources/tools/windbg_rootdirectory_capture_commands.txt`及解释`resources/webpages/windbg-rootdirectory-api-boundary-capture-56-279.md`，用于记录SetFileInformationByHandle wrapper参数与NtSetInformationFile调用/返回状态。
- 这是待执行采集方案，不是已获取的本机WinDbg证据；只在临时诊断probe上运行，不修改生产Native调用路径。


## 56.279 WinDbg本机采集模板
- 已归档WinDbg x64 `$$<`脚本执行模板，使用`$$`注释和`bp /1` one-shot返回断点，并按实际buffer长度导出字段：`resources/tools/windbg_rootdirectory_capture_commands.txt`；步骤和解释矩阵：`resources/webpages/windbg-rootdirectory-api-boundary-capture-56-279.md`。
- 语法已按Microsoft Learn核对；但还没有用户本机WinDbg trace，当前只完成采集准备，不是本机实测。


## 56.279 Server 2022 并发staging DELETE HANDLE影响
- Server2022 build20348 / NTFS上，另一个仍打开的同目录DELETE-capable staging HANDLE会让不含DELETE的预打开RootDirectory HANDLE返回STATUS_SHARING_VIOLATION；关闭staging HANDLE后，同一旧RootDirectory句柄不重开即可成功，按路径reopen也成功。Server2025 build26100不受此条件影响。
- 与之前2×2结合，Server2022至少存在两种相关sharing violation条件：RootDirectory自身含DELETE access，或同目录另一个DELETE-capable staging handle仍打开。2×2数据是在没有其它staging DELETE handle并发保留情况下测得。
- 原始数据/说明见`resources/datasets/win32-preopened-restricted-root-handle-concurrency-56-279.csv`、`resources/webpages/windows-preopened-restricted-root-handle-concurrency-56-279.md`；SRC-01-1157/1158。Native IOSB对负值立即返回状态现标记无效，使用NTSTATUS返回值。



## 56.279 RootDirectory DELETE/share矩阵
- Server 2022 build20348：reopened parent HANDLE的DesiredAccess含DELETE时失败，不含DELETE时成功；FILE_SHARE_DELETE单独加入不触发失败。Server 2025 build26100四种组合均成功。
- 不要将该版本差异误当成primary跨目录Win32 ERROR87根因；WDK minimum access下基础Win32 case仍87、Native class10/65成功。归档CSV：`resources/datasets/win32-rootdirectory-delete-share-2x2-56-279.csv`。

## 56.295 checkpoint 最大未持久化工作窗口与原子保存故障边界
- interval=k 时在第 k 条 callback 已写入内存、但 CLI checkpoint save callback 尚未运行的瞬间中断，直接测量 durable=0、memory=k、unsaved=k；k=1/5/20/50/100 五档均吻合。
- 从 durable checkpoint 恢复后，五档均为 COMPLETED / resume_count=1 / 176 attempt records；最终整个 replicate_cache SHA-256 全部匹配不中断完整 workload。
- recovery simulations 176 次中只有 k 次为已算未存的重放，其余 176-k 次是中断前尚未执行的工作。
- 新增临时文件 partial write 注入：写入 17 bytes 后 EIO，旧 checkpoint 保留、临时文件清理、旧 checkpoint 可恢复。
- CI Run 49059849031：Linux checkpoint suite 110/110、interval helper 7/7，完整/恢复 benchmark success；macOS directory fsync portability、Windows dir_fd capability probe success。
- 归档：报告 01.01_补充研究_56.295_checkpoint最大未持久化工作窗口与原子保存故障边界.md；数据 resources/datasets/servo-checkpoint-max-window-recovery-56-295.csv；方法 resources/webpages/servo-checkpoint-max-window-failure-boundary-method-2026.md；流程 resources/diagrams/servo-checkpoint-max-window-failure-boundary-flow-56-295.mmd。
- 不变项：checkpoint v2、lock metadata v1、flock、durability policy、默认 interval=5、V1.0冻结基线23/269；无生产逻辑改动。


## 56.296 checkpoint 原子保存提交阶段故障矩阵
- 新增 resources/tools/benchmark_servo_checkpoint_atomic_save_fault_matrix.py，直接使用生产 checkpoint lock、load、atomic save 函数执行六个场景：成功控制组、临时文件创建、17-byte partial write、临时文件 fsync、replace、replace 后父目录 fsync。
- temporary_create / temporary_partial_write / temporary_file_sync / replace 四类 replace 前 EIO 均保持旧 checkpoint 880 bytes 原样；新 marker 不可见；loader 可恢复；无 temp 残留。
- parent_directory_sync 在 replace 后注入 EIO：新 checkpoint 881 bytes 已可见且 integrity valid；loader 可恢复；这代表 visible commit / durability unconfirmed，而不是 no-commit。
- 所有六个场景的 integrity 验证和 loader reload 均通过，temp 残留为 0。CI Run 49078835977 三个 jobs 全部 success：Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe；checkpoint suite 110/110，interval helper 7/7，fault matrix 6/6。
- 归档：01.01_补充研究_56.296_checkpoint原子保存提交阶段故障矩阵.md；CSV resources/datasets/servo-checkpoint-atomic-save-fault-matrix-56-296.csv；template resources/templates/servo-checkpoint-atomic-save-fault-matrix-template.csv；方法 resources/webpages/servo-checkpoint-atomic-save-fault-matrix-method-2026.md；流程 resources/diagrams/servo-checkpoint-atomic-save-fault-matrix-56-296.mmd。
- 不变项：生产 checkpoint save/load、v2 schema、lock metadata v1、flock、durability policy、默认 interval=5、V1.0 冻结基线 23/269 均未修改。


## 56.297 checkpoint replace 后异常状态识别与 CLI 恢复语义
- 在既有“完成 checkpoint replace 后 parent-directory fsync EIO”跨进程测试中，新增完整 `replicate_cache` 相等、attempt record 数量保持、cache reuse 指标为正的断言。
- 首个 CLI 非零退出后，COMPLETED checkpoint 仍可见、结果文件未发布；第二个独立进程经生产 loader 验证后恢复，最终 resume_count=1、状态 COMPLETED 并发布结果。
- 结论：replace 后 fsync 异常不等于未提交；必须重新加载并校验可见 checkpoint。测试只证明受控 EIO 场景的进程恢复/缓存幂等性，不证明真实断电持久性。
- 资源：`resources/datasets/servo-checkpoint-post-replace-cli-recovery-56-297.csv`、`resources/templates/servo-checkpoint-post-replace-cli-recovery-template.csv`、`resources/webpages/servo-checkpoint-post-replace-cli-recovery-method-2026.md`、`resources/diagrams/servo-checkpoint-post-replace-cli-recovery-56-297.mmd`。

- 56.297 最终验收：Run 49079802078 三个 jobs 全部 success；Linux checkpoint regression 110/110，post-replace EIO 后 fresh-process recovery 断言通过，cache 完整相等、attempt record 数量不变、cache reuse 为正。Run 49079802063 的 Linux/macOS POSIX 与 Windows HANDLE prototype jobs 全部 success。


## 56.298 checkpoint 完成后结果文件发布故障与跨进程重试
- 输出 `os.replace()` 后父目录 fsync EIO：首次 CLI 返回非零，但结果 JSON 已可见，checkpoint 保持 COMPLETED / resume_count=0。
- 第二个独立 CLI 进程在锁保护下加载 completed checkpoint，复用缓存并重新发布结果，最终 resume_count=1。
- 新增断言：完整 replicate_cache 相等、attempt records 数量不变、retry 不再执行 bootstrap simulations、业务结果稳定投影完全一致；耗时与缓存命中诊断字段不参与语义比较。
- 首轮 macOS 测试发现 `/var` / `/private/var` canonical path 期望差异，测试改为比较 `Path.resolve()`；无生产逻辑改动。
- CI 最终全部通过：Run 49080713732 三 jobs success，Linux checkpoint 110/110；Run 49080713737 Linux/macOS/Windows 2022/Windows latest 四 jobs success。
- 资源：`resources/datasets/servo-checkpoint-post-output-fsync-retry-56-298.csv`、`resources/templates/servo-checkpoint-post-output-fsync-retry-template.csv`、`resources/webpages/servo-checkpoint-post-output-fsync-retry-method-2026.md`、`resources/diagrams/servo-checkpoint-post-output-fsync-retry-56-298.mmd`。


## 56.299 CLI checkpoint 与结果文件跨阶段故障状态矩阵
- 归并 56.283–56.298 的 CLI/checkpoint/output 故障证据为 S0–S7，明确区分 replace 前旧文件保留、replace 后新文件可见但目录持久性未确认、fsync 成功但 close 报错、父目录移动和并发 last-writer-wins。
- 消费者验收：CLI 非零时不凭文件存在性认定新结果；重新验证 checkpoint 与输出路径，必要时从已验证 COMPLETED checkpoint 重试。
- checkpoint 与 output JSON 是两个独立原子发布对象；历史结果保留采用唯一输出路径，不依赖共享 basename。
- 资源：`resources/datasets/servo-cli-checkpoint-output-publication-state-matrix-56-299.csv`、`resources/templates/servo-cli-checkpoint-output-publication-state-matrix-template.csv`、`resources/webpages/servo-cli-checkpoint-output-consumer-acceptance-method-2026.md`、`resources/diagrams/servo-cli-checkpoint-output-publication-state-matrix-56-299.mmd`。


## 56.300 CLI 共享输出路径双进程竞争与 last-writer-wins 验证
- 新增两个独立 CLI 子进程的确定性交错测试。不同 checkpoint 的两个进程在共同目标 basename 尚不存在时均通过最后一次目标 stat，再由测试屏障按 A、B 顺序放行最终 replace。
- 两个 CLI 均应成功，两个 checkpoint 分别保持 COMPLETED；最终输出逐字节等于后发布 writer-b 的完整 staged JSON，而不是混合内容。
- 证明 checkpoint 级 flock 不提供跨 checkpoint 的输出路径互斥；共享 basename 是 last-writer-wins。保留历史结果必须使用每次运行独立输出路径。
- CI Run 49084711364：Linux 与 macOS checkpoint/CLI suite 各 111 tests 全通过，Windows 2022/latest HANDLE 专项 success，四个 jobs 全部通过。
- 资源：resources/datasets/servo-cli-shared-output-two-process-race-56-300.csv、resources/templates/servo-cli-shared-output-two-process-race-template-56-300.csv、resources/webpages/servo-cli-shared-output-two-process-race-method-2026.md、resources/diagrams/servo-cli-shared-output-two-process-race-56-300.mmd。


## 56.301 CLI 独立运行目录唯一化与结果归档规范
- 新增 resources/tools/prepare_servo_run_directory.py 运行目录分配器，以 exclusive mkdir 避免覆盖已有运行目录，并在 input/case.json 保存输入原始字节快照。
- 固定目录布局：checkpoint/bootstrap-checkpoint.json、output/result.json、logs/stdout.log、logs/stderr.log、metadata/run.json；运行目录使用 UTC timestamp、case slug 和随机后缀。
- manifest 使用 run_directory_id，避免与 bootstrap replicate run_id 混淆；记录输入原始字节 SHA-256 和固定相对路径，不记录本机源路径。
- 同一计算恢复时必须复用同一 run directory，不得重新分配；不同计算使用不同目录。manifest 只描述目录与输入，不承担多文件事务或最终结果完整性证明。
- 新增 manifest v1 schema、8 项单测、CI allocator smoke、实际 CLI 端到端 smoke、首次执行 shell 示例、目录布局 CSV/模板、方法说明和 Mermaid 图；日志创建前设置 `umask 077`。
- 资源：resources/tools/prepare_servo_run_directory.py、resources/tools/test_prepare_servo_run_directory.py、resources/schemas/servo-run-directory-manifest-v1.schema.json、resources/examples/servo-run-directory-launch-example-v1.sh、resources/datasets/servo-run-directory-layout-contract-56-301.csv、resources/templates/servo-run-directory-inventory-template-56-301.csv、resources/webpages/servo-run-directory-allocation-method-2026.md、resources/diagrams/servo-run-directory-layout-56-301.mmd。


## 56.302 运行目录生命周期、保留期限与清理保护
- 新增 resources/tools/inspect_servo_run_lifecycle.py，只读盘点运行目录；不删除、不移动、不压缩、不改写。
- 通过 checkpoint sidecar 的非阻塞 flock 识别当前锁状态。ACTIVE_LOCKED 不可清理；LOCK_STATE_UNCERTAIN、UNKNOWN 和完成证据不一致均保留并人工审查。
- COMPLETED 要求 checkpoint.status 与 output.checkpointing.status 均为 COMPLETED，且 output.checkpoint_path 精确指向本目录 checkpoint。
- 默认审查阈值：完成态 30 天；未启动或中断/空闲态 90 天。阈值只触发人工审查，不是自动删除期限。
- 新增 10 项单测、inventory v1 schema、保留策略 CSV、审计模板、方法说明、状态机图和 CI 只读 smoke。
- 归档要求先停止运行，复制整个目录，生成逐文件 SHA-256 清单并验证归档副本；本轮不提供自动归档或 prune。
- 资源：resources/tools/inspect_servo_run_lifecycle.py、resources/tools/test_inspect_servo_run_lifecycle.py、resources/schemas/servo-run-lifecycle-inventory-v1.schema.json、resources/datasets/servo-run-lifecycle-retention-policy-56-302.csv、resources/templates/servo-run-lifecycle-inventory-template-56-302.csv、resources/webpages/servo-run-lifecycle-retention-method-2026.md、resources/diagrams/servo-run-lifecycle-state-machine-56-302.mmd。


## 56.303 运行目录归档包、逐文件 SHA-256 与恢复副本演练
- 新增 resources/tools/archive_servo_run_directory.py：仅接受完成证据完整且 lock sidecar 可独占加锁的运行目录；拒绝符号链接、特殊文件和多硬链接。
- manifest 输入 SHA-256 必须匹配输入快照；checkpoint 与 output 均为 COMPLETED，且 output checkpoint_path 指向源目录 checkpoint。
- TAR 包和逐文件 SHA-256 清单存放在源目录之外；归档成员、相对路径、文件大小和摘要均复核。
- 在全新隔离目录执行字节级恢复演练。因 output 保存源 checkpoint 绝对路径，恢复结果标记 BYTE_IDENTICAL_PATH_RELOCATION_REQUIRED，不代表可以直接恢复执行。
- 不删除或改写源目录；不验证 checkpoint 内部 integrity_sha256 规范化语义，不宣称跨主机锁或掉电验证。
- 新增 7 项安全/完整性测试、schema、策略 CSV、审计模板和流程图；CI 增加单测与合成完成态归档 smoke。
- 资源：resources/tools/archive_servo_run_directory.py、resources/tools/test_archive_servo_run_directory.py、resources/schemas/servo-run-archive-manifest-v1.schema.json、resources/datasets/servo-run-archive-policy-56-303.csv、resources/templates/servo-run-archive-inventory-template-56-303.csv、resources/diagrams/servo-run-archive-restore-flow-56-303.mmd。


## 56.304 运行目录恢复路径重映射与证据一致性验证
- 新增 resources/tools/relocate_servo_run_directory.py：从恢复副本创建新的独立目录，仅重写 output 中 checkpoint_path。
- 重新验证 manifest、input_json_sha256、checkpoint v2 COMPLETED 状态与 checkpoint integrity_sha256（canonical JSON SHA-256）。
- checkpoint payload 不变，源恢复副本和原始归档不变；拒绝活动锁、符号链接、特殊文件、多硬链接和目标冲突。
- relocation record 记录源/目标路径、摘要和证据状态；production_resume_validated 明确为 false。
- 新增 6 项单元测试、schema、策略 CSV、审计模板和流程图；CI 增加单测、schema 检查和归档恢复后的路径重映射 smoke。
- 资源：resources/tools/relocate_servo_run_directory.py、resources/tools/test_relocate_servo_run_directory.py、resources/schemas/servo-run-relocation-record-v1.schema.json、resources/datasets/servo-run-relocation-policy-56-304.csv、resources/templates/servo-run-relocation-audit-template-56-304.csv、resources/diagrams/servo-run-path-relocation-56-304.mmd。



## 56.305 恢复副本的生产加载器只读预检与恢复资格判定
- 新增 resources/tools/preflight_servo_bootstrap_checkpoint.py，独立只读预检，不调用会递增 resume_count 的生产 _load_or_create_checkpoint。
- 使用既有 checkpoint sidecar 的只读共享非阻塞 flock；锁竞争、缺失文件或 I/O 异常返回 RESUME_UNCERTAIN。
- 复用生产 checkpoint v2 的 integrity、run/source/environment fingerprint、schedule、seed、replicate cache 和 RNG state 校验。
- 三态结果：RESUME_ELIGIBLE、RESUME_INCOMPATIBLE、RESUME_UNCERTAIN；固定 read_only=true、restore_executed=false。
- 新增 4 项单测、结果 schema、策略 CSV、审计模板、方法报告、Mermaid 流程图；CI 在归档恢复副本路径重映射后执行只读预检 smoke。
- CI 在预检通过后，仅对二次隔离副本执行生产 CLI 恢复路径，并检查 resume_count +1 与最终 COMPLETED；CI Run 49096535313 三个 jobs 全部 success。源归档与只读预检对象保持不变。未改变 checkpoint v2 schema/protocol/default interval，不代表 HIL 或物理电机验证。
- 资源：resources/tools/preflight_servo_bootstrap_checkpoint.py、resources/tools/test_preflight_servo_bootstrap_checkpoint.py、resources/schemas/servo-checkpoint-resume-preflight-v1.schema.json、resources/datasets/servo-checkpoint-resume-preflight-policy-56-305.csv、resources/templates/servo-checkpoint-resume-preflight-audit-template-56-305.csv、resources/diagrams/servo-checkpoint-resume-preflight-56-305.mmd。


## 56.306 只读预检与生产恢复之间的 TOCTOU 竞态及锁交接验证
- 预检共享 flock 覆盖读取和完整判定过程，输出 checkpoint canonical SHA-256、device、inode、size；读取前后检查文件身份。
- 生产恢复不消费预检对象，始终重新获取排他 flock，通过 pinned parent FD 重新读取和校验当前 checkpoint。
- 新增测试：排他 writer 锁阻止预检；预检后 checkpoint 被原子替换且 run fingerprint 不匹配时，生产 loader 拒绝恢复。
- 扩展 preflight schema，CI smoke 检查快照标识字段；新增研究报告、流程图、策略数据与审计模板。
- 资源：resources/tools/preflight_servo_bootstrap_checkpoint.py、resources/tools/test_preflight_servo_bootstrap_checkpoint.py、resources/datasets/servo-checkpoint-toctou-policy-56-306.csv、resources/templates/servo-checkpoint-toctou-audit-template-56-306.csv、resources/diagrams/servo-checkpoint-toctou-56-306.mmd。
- 限制：仅覆盖本机 POSIX flock 合作进程；不代表跨主机/NFS/SMB 租约、恶意同 UID/root 写入防护、HIL 或物理电机验证。
- CI Run #49097528747 success：Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 全部通过；未覆盖跨主机锁、HIL 或物理电机。

## 56.307 checkpoint 锁文件身份与父目录路径竞态
- 只读预检复用生产路径规范和 sidecar 身份检查；父目录通过 `O_DIRECTORY | O_NOFOLLOW` 固定 FD，锁文件相对该 FD 打开。
- flock 获取后再次核验 sidecar fd/path inode 与父目录 pathname identity；锁文件符号链接、硬链接、打开后替换及父目录 rename/recreate 均加入确定性测试。
- 预检快照增加 lock/parent device/inode；生产恢复仍独立获取排他锁并重读，不接受预检结果作为授权。
- 报告：`01.01_补充研究_56.307_checkpoint锁文件身份替换、父目录路径变化与符号链接竞态专项验证.md`；策略与审计资源位于 `resources/datasets/servo-checkpoint-lock-path-race-policy-56-307.csv`、`resources/templates/servo-checkpoint-lock-path-race-audit-template-56-307.csv`、`resources/diagrams/servo-checkpoint-lock-path-race-56-307.mmd`。
- 边界：仅本机 POSIX 合作进程；flock 为 advisory，不防恶意同 UID/root，也不代表 NFS/SMB、HIL 或物理电机验证。

## 56.308 checkpoint 锁释放、进程异常退出与锁状态恢复
- 审计生产 `_checkpoint_lock` 正常退出时的显式 LOCK_UN 与 FD close；新增子进程 `os._exit`、SIGKILL 后由内核回收 FD 并释放 flock 的验证。
- 检查生产 sidecar FD 默认 non-inheritable / FD_CLOEXEC；额外验证调用方显式 `pass_fds` 可让子进程继承同一 open file description，导致 holder 退出后锁仍保持，直至最后继承 FD 关闭。
- 锁状态以内核 flock 为准，不以 sidecar 文件存在、PID 或 metadata 时间判断；崩溃释放锁不代表 checkpoint 内容完整，恢复仍需生产 loader 完整校验。
- 报告：`01.01_补充研究_56.308_checkpoint锁释放、进程异常退出与锁状态恢复边界验证.md`；测试：`resources/tools/test_servo_checkpoint_lock_lifecycle.py`；策略、审计模板、时序图分别位于 resources/datasets、resources/templates、resources/diagrams 的 56-308 文件。
- 边界：本轮 Linux 本机 POSIX flock；不代表 NFS/SMB、系统掉电持久性、HIL 或物理电机验证。checkpoint v2、lock metadata v1 与生产锁协议未修改。


## 56.309 checkpoint 锁竞争、等待策略与恢复操作超时边界
- 生产 `_checkpoint_lock` 采用 `LOCK_EX | LOCK_NB`，竞争时立即返回 `already locked`；无隐式等待、重试、退避或等待 deadline。
- 新增独立子进程竞争、释放后重新获取、失败 FD 关闭及 fail-fast 验证，并加入 CI。
- 等待/退避/超时/取消如有需求，应由调用方显式实现；当前生产 CLI 保持立即失败，不虚构等待功能。
- 未修改 checkpoint v2、lock metadata v1、恢复协议或默认 interval；测试边界仍为本机 POSIX flock 合作进程。


## 56.310 checkpoint 恢复期间 SIGINT 中断与状态一致性验证（CI 验证中）
- 新增 `resources/tools/test_servo_checkpoint_sigint_recovery.py`：正式 CLI 子进程在 checkpoint 初始保存后进入受控计算阶段，收到 SIGINT 后必须非零退出。
- 断言结果文件未发布、checkpoint 保持 IN_PROGRESS 且 resume_count 不变；父进程随后重新取得同一 sidecar flock。
- 专题报告：`01.01_补充研究_56.310_checkpoint恢复期间SIGINT中断与状态一致性验证.md`；验收 CSV、审计模板和时序图分别位于 resources/datasets、resources/templates、resources/diagrams。
- 不修改生产信号处理、checkpoint v2、lock metadata v1、默认间隔或恢复协议；测试仅覆盖 POSIX 信号/flock 与受控计算替身，不代表掉电、HIL 或实机验证。

## 56.311 checkpoint 中断后的已提交 replicate 进度、重算边界与恢复结果一致性验证（CI 通过）
- 生产 CLI 的默认 checkpoint interval 为 5；每条 replicate attempt 更新缓存与 RNG state，但只有累计达到 interval 时才持久化。测试显式指定 5，不更改默认值。
- 新增 `resources/tools/test_servo_checkpoint_replicate_commit_recovery.py`：第一个 CLI 子进程在第 7 条 attempt 后通过 `os._exit` 异常退出，验证磁盘只保留前 5 条；第二个 CLI 子进程经生产 loader 恢复，真实增量校准器重算第 6–20 条。
- 验证恢复后共 20 条 attempt、checkpoint `COMPLETED`、`resume_count=1` 且结果文件已发布；增量校准器本身的恢复/基线一致性由既有单元测试覆盖。
- 专题报告：`01.01_补充研究_56.311_checkpoint中断后的已提交replicate进度、重算边界与恢复结果一致性验证.md`；验收 CSV、审计模板、时序图位于 resources 对应目录。
- CI Run #49104947747 success：Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 全部通过。
- 不修改 checkpoint v2 schema、锁协议、默认间隔或生产算法；不代表掉电持久性、NFS/SMB、HIL 或物理电机验证。


## 56.312 checkpoint 原子替换前后异常退出与可恢复状态判定验证（CI 通过）
- 新增生产保存路径原子替换边界的双子进程故障注入：在真实 `os.replace` 前退出，验证旧 checkpoint 字节保留且临时文件可能残留；在真实 replace 后、父目录同步前退出，验证新 checkpoint 在当前系统可见且完整性有效。
- 恢复 loader 分别读取旧版本和新版本；确认遗留临时文件不被当作 checkpoint。
- 重要边界：replace 后可见不等于目录项掉电持久性已确认；`os._exit` 不是内核崩溃或断电测试。
- 新增报告、验收 CSV、审计模板、时序图、TaskplanRecord，并加入 FRACAS CI。
- CI Run #49105518122 success：Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 全部通过。
- 不修改 checkpoint v2 schema、锁协议、默认 interval、durability mode 或生产保存顺序。

## 56.313 checkpoint 恢复完整性与证据链一致性验证（CI 通过）
- 新增 `resources/tools/test_servo_checkpoint_recovery_evidence_chain.py`：以真实生产 checkpoint v2 保存/恢复 API 为基础，生成独立 evidence manifest，并将证据绑定到精确字节摘要和文件对象身份。
- 覆盖正常恢复、字节相同但 inode 改变的原子替换、payload 篡改导致 integrity 拒绝，以及 run definition mismatch；核对 loader 的 resume_count/status 状态转换。
- 专题报告：`01.01_补充研究_56.313_checkpoint恢复完整性与证据链一致性验证.md`；验收 CSV、审计模板、时序图位于 resources 对应目录。
- manifest 是测试/审计侧车，不修改生产 schema/协议，不参与生产恢复决策；inode 不是跨文件系统永久身份，未签名 manifest 不构成不可抵赖证据。无掉电、NFS/SMB、HIL 或实机结论。
- CI：Run #49106666173 success（Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 全部通过）。

## 56.314 checkpoint 多次中断恢复与随机状态确定性一致性验证（CI 通过）
- 新增 `resources/tools/test_servo_checkpoint_multi_resume_determinism.py`：两次独立 CLI 进程异常退出，检查提交前缀分别为 5/10 条；第三次恢复完成 20 条，resume_count=2。
- 以相同输入运行不中断基线，逐项比较 attempt_records、RNG state、observed fit 和 bootstrap 统计量数量。
- 专题报告：`01.01_补充研究_56.314_checkpoint多次中断恢复与随机状态确定性一致性验证.md`；验收 CSV、审计模板、时序图位于 resources 对应目录。
- 显式 interval=5 仅用于测试，不修改生产默认值、checkpoint v2 schema、锁协议或算法；不代表掉电、跨平台 RNG、NFS/SMB、HIL 或实机验证。
- FRACAS CI 新增测试步骤，等待验收。


- 2026-12-13 内部研究游标推进至56.315：新增 checkpoint 跨 `PYTHONHASHSEED` 变化的多进程恢复确定性测试；首进程 seed=11、恢复进程 seed=98765/314159，并与不同 seed 的不中断基线比较 attempt、RNG state、observed fit 和统计量数量。FRACAS CI Run [#49109819828](https://github.com/rexyll/RobotServoSystem/actions/runs/49109819828) success（Linux validate、macOS directory-fsync portability、Windows dir_fd capability probe 三个 jobs 全部通过）；不改变生产 checkpoint v2、环境指纹、锁协议、PRNG 算法及默认 interval。


- 2026-12-13 内部研究游标推进至56.316：审计 checkpoint 数值环境兼容边界。当前指纹仅含 Python 实现/版本及 RNG 状态版本；相关源码依赖链为标准库路径，未发现 NumPy/SciPy/BLAS/LAPACK 直接依赖。新增 mock 元数据差异恢复边界测试并接入 FRACAS CI；此测试不模拟真实异构硬件，也不证明跨平台数值等价。生产指纹、checkpoint v2 与恢复策略未修改。

- 56.316 验收：FRACAS CI Run [#49110628734](https://github.com/rexyll/RobotServoSystem/actions/runs/49110628734) 三个 jobs 全部 success；新增数值环境兼容边界测试通过。mock 元数据差异只证明当前指纹未覆盖这些字段，不作为真实异构平台数值一致性证据。


## 56.317 跨平台数值结果一致性实测
- 新增 `resources/tools/probe_servo_cross_platform_numerics.py`，以相同合成输入调用生产热模型与 Bootstrap profile interval，输出 IEEE-754 `float.hex()` 位级观测及数值字段，FRACAS workflow 在 Linux/macOS/Windows 上传独立 artifact 并聚合比较。
- 三平台热模型 6/6、Bootstrap 59/59 数值字段全部位级一致，最大绝对差 0；容差 relative=1e-9、absolute=1e-10 全部通过。
- Linux/macOS 生产 checkpoint restore 均通过，resume_count=1 且 RNG state SHA-256 相同。Windows 当前生产锁依赖 POSIX `fcntl/O_DIRECTORY/O_NOFOLLOW`，因此 checkpoint restore 明确标记不支持。
- 专题报告：`01.01_补充研究_56.317_跨平台数值结果一致性实测.md`；数据集、审计模板和流程图位于 resources 对应目录。
- CI Run [#49111731019](https://github.com/rexyll/RobotServoSystem/actions/runs/49111731019) 完整 workflow 全部通过：validate、三平台数值观测与聚合比较、macOS directory-fsync portability、Windows dir_fd capability probe 均 success。
- 不将本次合成 CI 结果外推为跨所有 Python 版本/CPU/libm 的保证；不代表掉电、NFS/SMB、HIL 或实机验证；不修改生产 checkpoint 指纹、schema、锁协议或默认值。


## 56.318 跨 Python 版本与 CPU 架构数值复现边界扩展验证
- FRACAS 增加 15 组 CPython 3.10–3.14 实测矩阵，覆盖 Linux x86_64/aarch64、macOS Intel x86_64/Apple Silicon arm64、Windows AMD64/ARM64。
- 以 Linux x86_64 / CPython 3.12.16 为基准，15 组环境的热模型 6/6、Bootstrap 59/59 数值字段均位级一致；975 个字段比较最大绝对差 0，relative=1e-9、absolute=1e-10 容差全部通过。
- 11 组 POSIX 环境本地 checkpoint restore 成功，resume_count=1，RNG state SHA-256 一致；Windows 4 组因生产锁依赖 POSIX API 标记 NOT_SUPPORTED。
- 报告：`01.01_补充研究_56.318_跨Python版本与CPU架构数值复现边界扩展验证.md`；CSV、审计模板、流程图归档于 resources 对应目录。
- FRACAS CI Run [#49112852450](https://github.com/rexyll/RobotServoSystem/actions/runs/49112852450) 全 workflow success。
- 本地 checkpoint restore 不等于跨版本 checkpoint 文件交接；不外推为任意 Python/CPU/libm/输入的通用保证，不修改生产指纹/schema/锁协议/默认值。


## 56.319 跨 Python 版本 checkpoint 文件交接与恢复兼容边界验证
- 新增 resources/tools/probe_servo_checkpoint_cross_python_handoff.py，使用生产 checkpoint lock、_load_or_create_checkpoint 与 _save_checkpoint_atomic，由 CPython 3.12.16 生成实际 checkpoint 文件并上传为 CI artifact。
- 五个独立消费者下载同一 artifact：CPython 3.12.16 接受并恢复（resume_count=1）；3.10.22、3.11.18、3.13.18、3.14.10 均由生产 loader 按 environment fingerprint 拒绝。
- 所有消费者 checkpoint SHA-256 前后保持 52aad9d0c80afa8e04104af1fdb34a78e3636a03d8e00a710e1126ca3b195c63，拒绝路径无文件修改；CI 聚合器断言五种预期结果全部成立。
- 报告：01.01_补充研究_56.319_跨Python版本checkpoint文件交接与恢复兼容边界验证.md；数据集、审计模板、流程图位于 resources 对应目录。
- FRACAS CI [Run #49114003342](https://github.com/rexyll/RobotServoSystem/actions/runs/49114003342) 全 workflow success。
- 结论仅覆盖 Linux x86_64 / CPython 3.10.22–3.14.10；不代表跨 Python 实现、CPU 架构、OS 或 checkpoint schema 版本迁移。未修改生产指纹、checkpoint v2、锁协议、恢复策略和默认参数。


## 56.320 跨 CPU 架构与操作系统 checkpoint 文件交接验证
- Linux x86_64 / CPython 3.12.10 通过生产 checkpoint lock、loader 和原子保存生成唯一 artifact；Linux x86_64、Linux aarch64、macOS Intel x86_64、macOS Apple Silicon arm64 四个平台下载同一文件并调用生产 loader。
- 四个平台均为 CPython 3.12.10，均 ACCEPTED，内存恢复对象 resume_count=1；checkpoint SHA-256 前后保持 1734413f2986802689dfd9e724a661e469d3fb07025c1e948b1a607c9b6e4372。
- 报告：01.01_补充研究_56.320_跨CPU架构与操作系统checkpoint文件交接及恢复兼容边界验证.md；数据集、审计模板、流程图位于 resources 对应目录。
- FRACAS CI [Run #49115638095](https://github.com/rexyll/RobotServoSystem/actions/runs/49115638095) 全 36 jobs success。
- 该结果只证明生产 loader 对相同 CPython 3.12.10 环境指纹接受文件；不证明跨 OS/架构的完整恢复续算、随机状态后续序列或数值结果等价。Windows 不在本轮文件交接范围内；未修改生产指纹、schema、锁协议、恢复策略和默认参数。

## 56.321 checkpoint 跨架构恢复后的随机数状态延续与增量计算一致性验证
- 新增 `resources/tools/probe_servo_checkpoint_cross_arch_continuation.py`：由 Linux x86_64 生成真实生产 checkpoint，在第7条 replicate 完成后退出，磁盘提交前缀为5条；四个平台使用同一 artifact 恢复并继续至20条。
- Linux x86_64、Linux aarch64、macOS Intel x86_64、macOS Apple Silicon arm64 均恢复成功，`resume_count=1`；RNG state、attempt records、observed fit、Bootstrap统计量数量与各自不中断基线精确一致，跨平台聚合比较通过。
- 专题报告：`01.01_补充研究_56.321_checkpoint跨架构恢复后的随机数状态延续与增量计算一致性验证.md`；CSV、审计模板、流程图位于 resources 对应目录。
- CI Run [#49117654272](https://github.com/rexyll/RobotServoSystem/actions/runs/49117654272) 四个平台续算与聚合成功；完整 workflow最终结果以run页面为准。
- 仅覆盖当前合成输入、CPython 3.12.10及托管runner；不代表任意输入/运行时/架构的普遍保证，不涉及掉电、Windows文件交接、NFS/SMB、HIL或实机。生产 checkpoint schema、指纹、锁协议、恢复策略、PRNG算法和默认interval未修改。

## 56.322 checkpoint 跨架构恢复后再次中断与二次恢复闭环验证
- 扩展 `resources/tools/probe_servo_checkpoint_cross_arch_continuation.py`，支持 `multi-resume`：四个平台首次恢复后在第12条计算时退出，磁盘提交10条、`IN_PROGRESS`、`resume_count=1)，且不发布结果；第二次恢复完成20条，`COMPLETED`、`resume_count=2)，才发布最终结果。
- Linux x86_64、Linux aarch64、macOS Intel x86_64、macOS Apple Silicon arm64 均通过；RNG state、attempt records、observed fit、Bootstrap统计量数量与各自不中断基线和跨平台结果精确一致。
- 专题报告：`01.01_补充研究_56.322_checkpoint跨架构恢复后再次中断与二次恢复闭环验证.md`；CSV、审计模板、流程图位于 resources 对应目录。
- FRACAS CI [Run #49118809622](https://github.com/rexyll/RobotServoSystem/actions/runs/49118809622)：42/42 jobs success。
- 仅覆盖当前合成输入、CPython 3.12.10、四种托管 runner 和进程退出注入；不代表掉电/内核崩溃或任意平台/输入，不涉及Windows文件交接、NFS/SMB/HIL/实物机器人。生产 schema、指纹、锁协议、恢复策略、PRNG算法、默认interval及生产算法未修改。

## 56.323 checkpoint 恢复数据损坏检测与拒绝边界验证
- 新增 `resources/tools/test_servo_checkpoint_corruption_rejection.py`：使用生产 CLI/lock/loader/增量计算/原子保存路径生成 checkpoint，覆盖原始字节摘要不匹配、attempt_records 为空但重算摘要、无效 PRNG state 但重算摘要。
- 生产 loader 对三类场景均明确拒绝；checkpoint 字节、SHA-256、device/inode 不变，不生成结果，不静默创建空 checkpoint，也不自动回退。
- 专题报告、CSV、审计模板、流程图和每日任务记录已归档；FRACAS [Run #49120047150](https://github.com/rexyll/RobotServoSystem/actions/runs/49120047150)：42/42 jobs success。
- 摘要不是密钥签名；不能排除结构合法但伪造的记录。当前无自动回退机制，须人工调查或从可信备份恢复。生产 schema、完整性算法、锁、恢复策略、PRNG和默认 interval 未修改。

## 56.324 checkpoint 可信备份与人工恢复演练
- 新增 `resources/tools/test_servo_checkpoint_trusted_backup_rehearsal.py`，覆盖主文件损坏拒绝、损坏备份拒绝、可信备份独立证据校验、人工恢复、生产 CLI 续算和不中断基线比较。
- 证据清单核验 SHA-256、文件大小、格式版本、run/source fingerprint、Python 环境、状态、resume_count、attempt 数。清单为测试侧旁路文件，不是数字签名。
- 新增专题报告、CSV、审计模板、流程图及每日任务记录。无生产自动回退；未修改 checkpoint schema、摘要算法、锁、恢复策略、PRNG 或默认 interval。

## 56.325 checkpoint 备份传输与接收端完整性验证
- 新增 `resources/tools/test_servo_checkpoint_backup_transfer.py`，覆盖中断 staging、完整重传、重复投递幂等、损坏传输拒绝、接收端生产 loader 校验及续算一致性。
- 新增专题报告、CSV、审计模板、流程图及每日任务记录。当前为本地文件传输模拟，不代表生产传输服务；manifest 非数字签名。

## 56.326 checkpoint 接收端并发发布与重复任务幂等验证
- 新增 `resources/tools/test_servo_checkpoint_backup_concurrent_publish.py`，覆盖并发有效副本、重复投递、损坏副本拒绝、staging 隔离、POSIX 文件锁和原子发布。
- 新增专题报告、CSV、审计模板、流程图和每日记录。测试使用合成字节隔离发布竞争，不代表生产传输协议或分布式文件系统已验证。

## 56.327 checkpoint 接收端发布崩溃与 staging 清理恢复
- 新增 publisher crash recovery 测试，覆盖 replace 前/后进程退出、flock 自动释放、活跃 staging 清理保护、陈旧 staging 清理和幂等重试。
- replace 前崩溃保留完整旧目标，replace 后崩溃保留完整新目标；重试后目标为完整新版本。
- 清理策略仅为测试侧演练，要求先取得独占发布锁；不代表生产自动清理器。POSIX 本地文件系统进程退出测试，不代表掉电、内核崩溃或网络文件系统。

## 56.328 checkpoint 接收端发布链接边界
- 新增 `resources/tools/test_servo_checkpoint_publisher_link_boundaries.py`，验证拒绝 staging 符号链接/硬链接、destination 符号链接被替换而非跟随，以及普通单链接 staging 发布。
- 独立测试侧发布器，不代表生产服务已有相同防护；lstat 与 replace 间仍有 TOCTOU 窗口。仅 POSIX 本地文件系统验证。

## 56.329 checkpoint 接收端发布父目录替换竞态与 dirfd 锚定
- 新增 resources/tools/test_servo_checkpoint_publisher_parent_directory_race.py：确定性复现父目录在校验后被替换时，路径字符串发布被重定向；使用固定目录 fd 与 dir_fd 相对 replace 后，发布仍落在最初打开的目录对象。
- 报告、CSV、审计模板、流程图和每日任务记录已归档，测试接入 FRACAS workflow。
- 仅为独立测试侧模型，不证明生产发布器具备 dirfd 防护；仅验证支持 dir_fd 相对 replace 的 POSIX 环境。未修改生产 checkpoint schema、锁协议、完整性算法、恢复策略或默认 interval。

## 56.330 checkpoint 接收端 staging basename 替换竞态
- 新增 resources/tools/test_servo_checkpoint_publisher_staging_name_race.py：证明固定目录 fd 不固定 staging basename 对应 inode；仅 dir_fd 相对 replace 可发布被替换的 staging 文件。
- 增加已打开 fd 与目录项 st_dev/st_ino 身份复核，确定性检测复核前发生的替换并拒绝；复核后至 rename 前仍存在 TOCTOU 窗口。
- 报告、CSV、审计模板、流程图和每日记录已归档并接入 FRACAS workflow。独立测试侧模型，不证明生产服务已实现防护。


## 56.331 checkpoint 接收端发布文件权限、umask 与目录访问边界
- 新增 resources/tools/test_servo_checkpoint_publisher_permission_boundaries.py，覆盖三种 umask 对 staging 文件 mode 的影响、os.replace 对 staging inode mode 的保留，以及父目录 write/execute/read 权限边界。
- 新增专题报告、CSV、审计模板、流程图和每日记录，并接入 FRACAS workflow。
- 独立测试侧 POSIX mode-bit 模型；root 身份下权限拒绝测试按设计 skip。ACL、xattr、跨 UID、MAC、NFS/SMB、Windows ACL 和掉电不在范围内；不代表生产服务已增加权限加固。


## 56.336 checkpoint 接收端 sticky bit 目录与原子发布所有权限制
- 新增 `resources/tools/test_servo_checkpoint_publisher_sticky_directory.py`，通过 root 构造不同 UID/GID，再将发布子进程降权执行，验证 sticky directory 的拒绝与 owner 例外。
- 三项场景：发布者只拥有 staging、旧目标属于 daemon 时得到 `EPERM` 且文件对象不变；发布者拥有旧目标时允许替换；发布者拥有接收目录时允许替换其他用户的文件。
- 专题报告、CSV、审计模板、流程图和每日任务记录已归档，FRACAS 新增 root 驱动专项 job。
- 独立 Linux 本地文件系统测试模型，不代表生产 publisher 已实现 sticky bit 防护；不外推至 NFS/SMB、容器 user namespace、idmapped mounts、MAC 或 Windows ACL。未修改生产 checkpoint schema、文件格式、锁、完整性算法、owner/group 策略、恢复策略和默认 interval。


## 56.337 checkpoint 接收端 sticky bit 源/目标目录项独立权限校验
- 新增 `resources/tools/test_servo_checkpoint_publisher_sticky_entry_rules.py`：验证 source 与 destination 目录项的 sticky-bit owner 检查相互独立；目标名不存在时仍检查源目录项。
- 新增三个测试：目标所有者不能移动第三方 staging；第三方 staging 不能移入新目标名；staging 所有者可以发布到新目标名。测试实际以 nobody/daemon 两个不同非 root 身份运行，排除 root `CAP_FOWNER`。
- 报告、CSV、审计模板、流程图和每日记录已归档，FRACAS 新增独立 root 驱动 job。新增测试本地 Linux root 环境 3/3 通过。
- 独立 Linux 本地文件系统测试模型，不代表生产 publisher 已实现 sticky bit 防护；未修改生产 checkpoint schema、文件格式、锁、完整性算法、owner/group 策略、恢复策略和默认 interval。


## 56.338 checkpoint 接收端跨目录 rename 的源/目标 sticky bit 独立约束
- 新增 `resources/tools/test_servo_checkpoint_publisher_sticky_cross_directory.py`，覆盖源 sticky 拒绝、目标 sticky 拒绝、目标名不存在时允许创建，以及源目录所有者例外四种跨目录情形。
- 所有 rename 在同一临时文件系统内执行，由 root 测试 harness 降权至 nobody；源/目标文件的另一所有者使用 daemon。拒绝时核对内容与 inode 未变；成功时核对目标引用 staging inode。
- 报告、CSV、审计模板、流程图与每日记录已归档，FRACAS 新增独立 root 驱动 job。本地 Linux 特权环境新增测试 4/4 通过。
- 独立 Linux 本地文件系统模型，不证明生产 publisher 已实现 sticky bit 检查；不覆盖跨设备 `EXDEV)、NFS/SMB、容器 user namespace、idmapped mounts、MAC 或 Windows ACL。未修改生产 checkpoint schema、文件格式、锁、完整性算法、owner/group 策略、恢复策略和默认 interval。


## 56.339 checkpoint 接收端目录 write/execute 权限与 sticky bit 组合边界
- 新增 resources/tools/test_servo_checkpoint_publisher_directory_access.py，分别构造源目录无 write/no execute、目标目录无 write/no execute 四种拒绝路径，执行身份为 nobody。
- 验证两目录无 read 位、但均有 write+execute 且 sticky 所有权检查通过时，已知 basename 的跨目录 rename 可以成功；read 不是 rename 已知目录项的必要权限。
- 新增专题报告、CSV、审计模板、流程图和每日任务记录并接入 FRACAS；本地 Linux 特权环境 5/5 通过。
- 独立 Linux 本地文件系统模型，不证明生产 publisher 已实现权限预检；不外推至 NFS/SMB、ACL/MAC 叠加、容器 user namespace、idmapped mounts、跨设备 EXDEV 或 Windows ACL。未修改生产 checkpoint schema、锁、完整性算法、owner/group 策略、恢复策略和默认 interval。


## 56.340 checkpoint 接收端 POSIX ACL、ACL mask 与 sticky bit 叠加边界
- 新增 resources/tools/test_servo_checkpoint_publisher_acl_sticky.py，以 system.posix_acl_access xattr 设置源/接收目录 named-user ACL 和 ACL mask。
- 验证 ACL mask 将 named ACL rwx 限制为 rw- 时两侧目录 execute 授权失败（EACCES）；ACL 完整 rwx 不会绕过源或接收 sticky 目录的文件所有权限制（EPERM）。
- 验证 ACL 和 sticky 所有权条件同时满足时可以完成跨目录原子替换，目标承接 staging inode。新增测试本地 Linux root 环境 5/5 通过。
- 专题报告、CSV、审计模板、流程图和每日任务记录已归档，FRACAS 新增 Ubuntu root job。
- 独立 Linux ACL/sticky 测试模型，不代表生产服务已实施 ACL/sticky 权限预检；未修改生产 checkpoint schema、文件格式、锁、完整性算法、owner/group 策略、恢复策略和默认 interval。

## 56.341 checkpoint 接收端 default ACL、umask 与 staging 创建位置联合边界
- 新增 `resources/tools/test_servo_checkpoint_publisher_default_acl_umask.py`，以不同非 root UID 创建 staging，并用独立 named ACL 用户验证实际权限。
- 接收目录有 default ACL 时，mode 0666 + umask 0777 得到 mode 0660；创建 mode 0640/0600 分别将继承 ACL mask 限制为 r--/---。
- receiver 内创建的 staging 经 rename 保留 inherited access ACL；外部无 default ACL 目录创建的 staging 不会在 rename 时合并 receiver default ACL，也不会继承被替换旧目标的 ACL。
- 新增专题报告、CSV、审计模板、流程图和每日记录并接入 FRACAS。独立 Linux POSIX ACL 测试模型，不调用生产 publisher；未修改生产 checkpoint schema、锁、完整性算法、owner/group 策略、恢复策略或默认 interval。

## 56.342 checkpoint 接收端 setgid、default ACL 与 staging GID 联合边界
- 新增 resources/tools/test_servo_checkpoint_publisher_setgid_acl.py，使用 root harness 与 nobody/daemon 两个不同非 root 身份验证 GID 继承、ACL 有效权限及 rename 后元数据。
- receiver 内创建 staging 时继承 setgid 目录 GID 和 default ACL；mode 0666 + umask 0777 得到 mode 0660，daemon 组可读写；mode 0600 虽继承接收组 GID，但 ACL mask 为 ---、reader 得到 EACCES。
- 外部 staging rename 到 setgid receiver 后保留源 inode 的 UID/GID/mode/access ACL，不会获得 receiver setgid GID 或 default ACL；staging 在其他 setgid 源目录创建时，rename 后仍保留源目录继承的 GID。
- 新增专题报告、CSV、审计模板、流程图和每日记录并接入 FRACAS。独立 Linux POSIX ACL/setgid 测试模型，不调用生产 publisher；未修改生产 checkpoint schema、锁、完整性算法、owner/group 策略、恢复策略或默认 interval。

## 56.343 checkpoint 发布前后显式 owner/group、mode 与 ACL 修订失败窗口
- 新增 resources/tools/test_servo_checkpoint_publisher_metadata_repair.py，使用 root harness 与 nobody/daemon 身份验证 fchown/chgrp、fchmod/chmod、POSIX ACL 修订和 os.replace 的先后顺序。
- rename 前 chgrp 或 ACL 修订失败返回 EPERM 时，旧目标与 staging 均保持原 inode；rename 后同样失败时，新 inode 已发布，旧目标已被替换，后置 metadata 失败不代表发布未发生。
- 验证 staging 在 rename 前完成 GID/mode/ACL 规范化后，目标首次可见即具有已核验元数据；验证 chown 改变 GID 后清除 setgid，chmod 可恢复指定 mode，并会改变 POSIX ACL mask 和 named-user 有效权限。
- 新增专题报告、CSV、审计模板、流程图和每日记录并接入 FRACAS。独立 Linux 测试模型，不调用生产 publisher；未修改生产 checkpoint schema、锁、完整性算法、owner/group 策略、恢复策略或默认 interval。

## 56.344 checkpoint 原子替换期间文件描述符快照与并发读取者可见性
- 新增 resources/tools/test_servo_checkpoint_publisher_reader_views.py，覆盖已打开旧目标 fd、预先打开 staging fd 与 replace 后新路径读取者的 inode 视图。
- 验证旧读者 fd 在 replace 后仍引用旧 inode；预先打开的 staging fd 在发布后仍引用新 target inode，通过该 fd 修改 mode 会反映到 target 路径而不改变旧 inode。
- 使用 4 个读取线程并发观察 100 次 os.replace；每次以单 fd 执行 fstat/read/fstat，验证固定长度、generation、SHA-256 与 mode 一致，未观察到半成品或混合代际数据。
- 新增专题报告、CSV、审计模板、时序图和每日记录并接入 FRACAS。独立 Linux 本地文件系统模型，不调用生产 publisher 或生产 reader；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。

## 56.345 checkpoint 并发替换期间独立 stat/open 的跨 inode 观察风险
- 新增 resources/tools/test_servo_checkpoint_publisher_path_stat_open_race.py，利用线程事件确定性复现 stat(path) 与 open(path) 两次独立路径解析跨越 os.replace 的竞态。
- 验证先 stat 后 open 可组合出旧 inode 元数据与新 inode 内容；先 open 后 stat 可组合出旧 fd 内容与新路径元数据。
- 用单次 open 后同一 fd 执行 fstat/read/fstat 作对照，证明 fd 快照持续引用一个 inode；路径随后切换到新 inode不改变该 fd。
- 新增专题报告、CSV、审计模板、时序图和每日记录并接入 FRACAS。独立 Linux 本地文件系统模型，不调用生产 reader/publisher；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。

## 56.346 checkpoint 替换后旧 inode 的 fd 生命周期、备份清理与空间回收边界
- 新增 resources/tools/test_servo_checkpoint_publisher_unlinked_inode_lifetime.py，验证 replace 删除旧路径后打开 fd 仍能读取旧 inode，nlink 可降至 0，Linux procfs fd 显示 deleted，st_blocks 仍可通过 fd 读取。
- 验证 hard-link backup 从 nlink 2→1→0 的清理过程；backup unlink 后 fd 继续读取旧数据，最后 fd close 后 procfs descriptor 条目消失。
- 验证多个延迟读取者持有旧 inode 时，关闭一个 fd 不影响其他 fd；最后一个 fd 关闭前旧 inode 仍可访问。
- 新增专题报告、CSV、审计模板、时序图和每日记录并接入 FRACAS。未将 statvfs 可用空间变化作为可移植断言；实际块回收时机取决于文件系统和其他内核引用。
- 独立 Linux 本地文件系统测试模型，不调用生产 publisher/reader；未修改生产 checkpoint schema、锁、完整性算法、恢复策略或默认 interval。

## 56.347 checkpoint mmap 映射跨 unlink 与 fd 关闭的 inode 生命周期
- 新增 resources/tools/test_servo_checkpoint_publisher_mmap_lifetime.py，证明路径原子替换及原始 fd close 后，已建立 mmap 映射仍能读取旧 inode 数据；procfs fd 项消失不等于映射已解除。
- 验证两个独立映射分别持有生命周期：关闭 mapping A 后 mapping B 继续可读；最后一个 mapping 关闭后不能再访问其映射对象。
- 报告、CSV、审计模板、生命周期图和每日记录归档并接入 FRACAS CI；不据此声称物理存储块即时回收，也不代表生产 reader 采用 mmap。

## 56.348 checkpoint 原位截断对既有 mmap 映射的 SIGBUS 边界
- 新增 `resources/tools/test_servo_checkpoint_publisher_mmap_truncate_sigbus.py`，验证原位截断后最后一个部分页的 EOF 后区域零填充，以及完全超出 EOF 的整页访问会在 Linux 触发 SIGBUS。
- 将危险访问隔离到子进程，父进程验证 SIGBUS 退出；增加 os.replace 对照，说明路径替换不会截断旧 inode，旧 mapping 仍可读取旧代际。
- 报告、CSV、审计模板、边界图和每日记录已归档并接入 FRACAS CI。独立 Linux 测试侧模型，不证明生产 reader 采用 mmap 或有防截断保护；生产 schema、锁、完整性算法、恢复策略和默认 interval 未修改。


## 56.349 checkpoint mmap 与并发原位截断竞态窗口压力验证
- 新增 `resources/tools/test_servo_checkpoint_publisher_mmap_truncate_race.py`：三个独立子进程并发运行只读 mmap 页访问与最多 180 轮原位截断/恢复；SIGBUS 仅在子进程中观察，父进程区分 SIGBUS 与完整计数的正常结束。
- 新增重复原子替换对照，128 次 `os.replace` 期间旧 mapping 保持原 inode 字节内容；新路径指向最终代际文件。
- 新增专题报告、CSV、审计模板、竞态图和每日记录并接入 FRACAS CI。压力结果受调度影响；正常结束不证明并发截断安全。
- 仅为独立 Linux 测试侧模型，不证明生产 reader 使用 mmap 或已有生命周期保护；未修改生产 checkpoint schema、文件格式、锁协议、完整性算法、恢复策略、owner/group 策略和默认 interval。

- 2026-12-14 CI 专项 job 成功（2/2）：三个并发压力子进程均以 SIGBUS 退出，原子替换对照通过；Safety audit 2/2。FRACAS 全矩阵仍在运行，未宣称全矩阵通过。

 
## 56.350 Linux advisory flock 对 checkpoint mmap 生命周期与截断协调边界
- 新增 resources/tools/test_servo_checkpoint_publisher_mmap_flock_lifecycle.py，验证合作式 LOCK_SH/LOCK_EX 如何协调 mmap 解除与原位截断；reader unmap/unlock 前 publisher 独占锁被阻塞。
- 验证不遵守协议的 publisher 可绕过 advisory flock 直接 ftruncate，隔离 reader 子进程触发 SIGBUS。
- 验证 os.replace 后旧 inode 锁不迁移到新路径 inode，新旧 inode 存在不同 flock 锁域；新增专题报告、CSV、审计模板、流程图、每日记录并接入 FRACAS。
- 仅 Linux 独立测试模型，不证明生产代码使用 flock；未修改生产 schema、文件格式、现有锁协议、完整性算法、恢复策略或默认 interval。

- 56.350 专项 CI 于 2026-12-14 成功（3/3）：合作式锁生命周期协调、未遵守 advisory lock 的截断导致 SIGBUS、原子替换后新旧 inode 锁域分离；Safety audit 2/2。FRACAS 总矩阵尚未全部完成。

- 56.351 补充 Linux flock 生命周期：dup 与 fork 共享 open-file description；FD_CLOEXEC 只约束 exec、不阻止 fork；独立 open 创建独立锁描述对象；新增 5 项 Linux 测试与资料归档，保持生产 checkpoint 锁协议不变。

- 56.351 专项 CI 在 Ubuntu 26.04.1 / CPython 3.15.2 成功，5/5；Safety audit 2/2 成功。FRACAS 全矩阵未完成，最近检查 58 jobs 中 25 success、14 in progress、19 queued。

- 56.352 补充 Linux flock reader/writer 竞争：publisher 等待所有当前共享 reader 释放；本地 5 轮中 late reader 先于已排队 writer 获锁，属于有限环境观察，不是通用公平性保证。新增独立测试与资料归档，未改生产锁协议。

- 56.353 验证持续 late-reader 到达与 writer-intent gate：本地 8/8 后到 reader 在初始 reader 释放前获 LOCK_SH；writer-intent 模型在持有 gate 后阻止 5 个 late reader admission，writer SIGKILL 后门闩释放。有限环境观察，不声称通用 starvation 或 FIFO 保证；未修改生产锁协议。

- 56.354 补充 sidecar 锁文件生命周期：验证 unlink/recreate、原子替换与 copy/unlink 迁移会产生新的 inode 锁域；同文件系统目录 rename 保留原 inode，但旧路径重建会出现另一个锁域。新增测试与资源归档，未修改生产锁协议。

- 56.354 专项 CI 4/4 成功，覆盖 sidecar 删除重建、原子替换、同文件系统目录重命名和复制迁移；Safety audit 2/2。FRACAS 总矩阵未完成（最近 65 jobs：18 success、16 in progress、31 queued）。

- 56.355 验证 dir_fd/openat 锚定：directory fd 跨目录 rename 仍指向原目录，旧路径 symlink 不改变相对 basename 的锚定；绝对路径忽略 dir_fd；目录 fd 不固定 sidecar 子文件 inode，unlink/recreate 产生新锁域。新增 Linux 测试与参考资料，未修改生产锁协议。


- 56.355 专项 CI：Ubuntu 26.04.1 / CPython 3.15.2，dir_fd sidecar anchoring job 3/3 成功；Safety Audit 2/2 成功。FRACAS 总矩阵为 64 success、4 cancelled、3 skipped、0 failure，workflow conclusion=failure（矩阵未完整执行）。独立测试模型，未改生产锁协议。


## 56.356 Linux AF_UNIX SCM_RIGHTS 文件描述符传递与 flock 共享语义
- 新增 `resources/tools/test_servo_checkpoint_scm_rights_fd_semantics.py`：以 AF_UNIX SCM_RIGHTS 传递 directory fd 和已加锁 sidecar fd，验证两种不同的 flock 语义，并检查 MSG_CMSG_CLOEXEC。
- 专题报告、CSV 验收矩阵、审计模板、时序图和官方参考摘要归档于 resources 对应目录；新增 FRACAS 独立 Linux job。
- 独立 Linux 实验模型，不修改生产 checkpoint 锁协议或 schema；CI 状态以专项 job 实际日志为准。

- 56.356 专项 CI job [151766955381](https://github.com/rexyll/RobotServoSystem/actions/runs/49321828999/job/151766955381) 成功（Ubuntu 26.04.1 / CPython 3.15.2，2/2）；Safety Audit 2/2。FRACAS 总矩阵尚未结束。


## 56.357 Linux AF_UNIX peer credentials 身份时点
- 新增 `resources/tools/test_servo_checkpoint_scm_credentials_peercred.py`，覆盖 socketpair 创建时 SO_PEERCRED 快照、SO_PASSCRED/SCM_CREDENTIALS 当前消息发送者身份，以及 pathname listener 接收端对 connect 方的 SO_PEERCRED。
- 专题报告、CSV、审计模板、时序图和 Linux 官方参考摘要已归档；FRACAS 新增 Linux 专项 job。
- 独立 Linux IPC 语义测试，不设置生产 UID/GID allowlist，不修改生产 checkpoint writer 或锁协议。

- 56.357 专项 CI job [151769667545](https://github.com/rexyll/RobotServoSystem/actions/runs/49322586940/job/151769667545) 成功（Ubuntu 26.04.1 / CPython 3.15.2，2/2）；Safety Audit 2/2。FRACAS 总矩阵尚未结束。


## 56.358 Linux openat2 RESOLVE_* 路径解析约束
- 新增 resources/tools/test_servo_checkpoint_openat2_resolve.py：通过 x86_64 syscall 437 直接验证 BENEATH、IN_ROOT、NO_SYMLINKS、NO_MAGICLINKS 与 NO_XDEV。
- 新增研究报告、Linux man-pages/UAPI 参考摘要、CSV 验收矩阵、审计模板和流程图，并将专项 job 接入 FRACAS。
- 仅为 Linux x86_64 独立测试模型；不修改生产 checkpoint writer、路径解析、锁协议或 schema。

- 56.358 专项 CI job [151774742926](https://github.com/rexyll/RobotServoSystem/actions/runs/49324006638/job/151774742926) 成功（Ubuntu 26.04.1 / CPython 3.15.2，5/5）；Safety Audit 2/2。FRACAS 总矩阵尚未结束。


## 56.359 Linux openat2 BENEATH 与 symlink TOCTOU 竞态
- 新增 resources/tools/test_servo_checkpoint_openat2_beneath_race.py：确定性复现 realpath 检查与后续 open 间的 symlink 替换窗口，并以 openat2 BENEATH 对照；另运行 500 次 symlink 原子换向、600 次受限打开。
- 成功读取必须是可信目录内数据；记录 EXDEV/EAGAIN/ENOENT，EAGAIN 不作为必须出现的竞态命中条件。
- 新增专题报告、参考摘要、CSV、审计模板、时序图和 FRACAS 专项 job。独立 Linux 测试模型，不修改生产 checkpoint 路径处理。

- 56.359 专项 CI job [151777532790](https://github.com/rexyll/RobotServoSystem/actions/runs/49324781379/job/151777532790) 成功（2/2）；Safety Audit 记录时 1/2 完成，FRACAS 总矩阵仍执行中。


## 56.360 Linux openat2 O_PATH|O_NOFOLLOW symlink inode 句柄
- 新增 resources/tools/test_servo_checkpoint_openat2_symlink_handle.py，覆盖最终 symlink 的 O_PATH fd、空路径 readlinkat、路径替换后的 inode 稳定性、中间 symlink 拒绝和 procfs magic-link inspect handle。
- 新增专题报告、参考摘要、CSV、审计模板、Mermaid 时序图和 FRACAS job。独立 Linux x86_64 测试，不修改生产 checkpoint 路径策略。

- 56.360 专项 CI job [151780383224](https://github.com/rexyll/RobotServoSystem/actions/runs/49325580590/job/151780383224) 成功（Ubuntu 26.04.1 / CPython 3.15.2，3/3）；Safety Audit 2/2。FRACAS 总矩阵记录时尚未结束。


## 56.361 Linux openat2 路径约束与 hard link inode 来源边界
- 新增 resources/tools/test_servo_checkpoint_openat2_hardlink_boundary.py：验证 BENEATH/NO_XDEV 允许根内 hardlink 名称指向同 mount 的根外 inode；symlink 逃逸仍返回 EXDEV；两别名 flock 争用表现为同一 inode 锁域。
- 新增专题报告、官方 link(2)/symlink(7)/openat2(2) 摘要、CSV、审计模板、结构图和 FRACAS job。仅限本地测试文件系统，不更改生产单链接/创建策略。

- 56.361 专项 CI job [151783229565](https://github.com/rexyll/RobotServoSystem/actions/runs/49326374984/job/151783229565) 成功（Ubuntu 26.04.1 / CPython 3.15.2，2/2）；Safety Audit 2/2。FRACAS 总矩阵记录时尚未结束（59 success、3 running、11 queued）。


## 56.362 Linux fs.protected_hardlinks 权限规则
- 新增 resources/tools/test_servo_checkpoint_protected_hardlinks.py：root harness 创建不同 owner/mode 文件，nobody 子进程通过继承的 destination dirfd 执行 linkat 风格创建；验证 EPERM 与成功条件、CAP_FOWNER 例外。
- 测试仅读取 protected_hardlinks；值非 1 时 skip，绝不修改 sysctl；仅用现存 nobody 账户和临时目录。
- 新增专题报告、proc_sys_fs(5)/link(2)参考摘要、CSV、审计模板、策略流程图及 FRACAS 专项 job。研究不设定生产 sysctl 或 st_nlink 策略。

- 56.362 专项 CI job [151787351894](https://github.com/rexyll/RobotServoSystem/actions/runs/49327526954/job/151787351894) 成功（Ubuntu 26.04.1 / CPython 3.15.2，4/4，protected_hardlinks=1）；Safety Audit 2/2。FRACAS 总矩阵尚未完成。


## 56.363 Linux fs.protected_symlinks 跟随权限规则
- 新增 resources/tools/test_servo_checkpoint_protected_symlinks.py：root harness 创建 sticky dir 和 symlink，并让 nobody/daemon 子进程经继承的 directory fd 执行 openat；验证跟随者 UID、symlink owner、parent dir owner 的 allow/deny 组合。
- 对照 mode 0777 与 01755 目录，确认只有 sticky 与 world-writable 同时存在时触发该策略。只读 sysctl，值非 1 时 skip。
- 新增专题报告、官方资料摘要、CSV、审计模板、策略流程图及 FRACAS job。不修改生产目录 owner/group 或 sysctl。

- 56.363 专项 CI job [151790166062](https://github.com/rexyll/RobotServoSystem/actions/runs/49328311338/job/151790166062) 成功（Ubuntu 26.04.1 / CPython 3.15.2，4/4，protected_symlinks=1）；Safety Audit 2/2。FRACAS 总矩阵仍执行中。


## 56.364 Linux protected_symlinks 的 FSUID / EUID 区分
- 新增 resources/tools/test_servo_checkpoint_protected_symlinks_fsuid.py：保持 RUID/EUID/saved UID 不变，仅设置 FSUID 不同，验证 protected_symlinks 的 owner match 依据 FSUID 而非 EUID。
- 通过 /proc/self/status Uid 行核验 RUID/EUID/SUID/FSUID；相同 directory fd 和 symlink basename 的 open 结果随 FSUID 变化。
- 新增专题报告、官方 references、CSV、审计模板、时序图及 FRACAS job。仅研究 Linux 行为，不建议新生产程序主动依赖 setfsuid。

- 56.364 专项 CI job [151793474252](https://github.com/rexyll/RobotServoSystem/actions/runs/49329235624/job/151793474252) 成功（Ubuntu 26.04.1 / CPython 3.15.2，2/2）；相同 EUID 下 FSUID 不同导致 follow / EACCES 差异。Safety Audit 2/2。


## 56.365 Linux protected_regular / protected_fifos 与 O_CREAT
- 新增 resources/tools/test_servo_checkpoint_protected_regular_fifos.py：覆盖现存 regular/FIFO 的 O_CREAT 限制、directory owner / caller owner 例外、group-writable sticky mode=2 扩展、O_EXCL / no-O_CREAT 对照。
- 读取 sysctl 实际值 0/1/2 并据此断言，不修改主机配置；FIFO parent reader 防止 ENXIO 干扰；使用 root harness 与 nobody/daemon 子进程，经 dirfd 执行 openat。
- 新增报告、内核文档参考、CSV、审计模板、策略流程图和 FRACAS job。不修改生产 lockfile 创建方式或目录权限策略。

- 56.365 专项 CI job [151797742859](https://github.com/rexyll/RobotServoSystem/actions/runs/49330425084/job/151797742859) 成功（Ubuntu 26.04.1 / CPython 3.15.2，5/5）；protected_regular/fifos 测试按 runner 实际 sysctl 值执行，未修改系统设置。Safety Audit 2/2。


## 56.366 Linux O_TMPFILE 匿名 inode 生命周期与 linkat 发布
- 新增 resources/tools/test_servo_checkpoint_otmpfile_lifecycle.py：覆盖匿名 inode st_nlink=0 生命周期、AT_EMPTY_PATH 和 procfs fallback、O_EXCL 禁止链接、linkat 目标冲突 EEXIST 及新名字发布。
- CI 使用 root harness；AT_EMPTY_PATH 仅在检测到 CAP_DAC_READ_SEARCH 时执行；O_TMPFILE 不受支持的临时文件系统按 skip 处理。无 sysctl 或生产配置修改。
- 新增专题报告、Linux open(2)/linkat(2)参考、CSV、审计模板、流程图及 FRACAS job。


## 56.406 跨主机 writer ownership、lease 与 fencing 证据边界
- 对比本机 POSIX flock、NFSv4.1 lease/reclaim、Consul session/LockIndex、etcd lease/revision、Kubernetes Lease 与 Chubby sequencer。
- 新增租约到期但旧 owner 仍存活、客户端检查与 TPM side effect 的 TOCTOU、资源端 fencing、epoch 持久化和 operation ID 去重模型；8项单元测试。
- 结论：租约/锁服务不会自动阻止旧 owner 执行外部副作用；fencing token 必须由实际资源端强制校验。
- TPM2_NV_Increment 不含应用层 fencing token/operation ID；多主机故障转移只能作为唯一 TPM gateway + 旧设备访问外部 fencing 的候选架构，尚未实现/验证。
- 新增报告、CSV、Mermaid、参考摘要和 SRC-01-1197 至 1202；FRACAS validate模型测试8/8通过，整轮workflow仍未结束。


## 56.407 fork 子进程继承 flock 描述符后的 TPM NV Counter 恢复
- 将56.351的OFD/fork描述符生命周期与56.405的TPM NV Counter恢复组合；新增两个真实fork + swtpm故障测试。
- 验证non-inheritable/FD_CLOEXEC只约束exec：fork child仍持有相同OFD，父进程SIGKILL后flock保持busy，直到最后一个引用关闭。
- before-dispatch场景释放锁后仍为AmbiguousNotAdvanced；post-increment场景释放锁后仅提交registry，counter不二次递增。
- 新增专题报告、CSV、Mermaid时序图和任务记录；FRACAS Ubuntu 24.04 swtpm job [153285730070](https://github.com/rexyll/RobotServoSystem/actions/runs/49758053109/job/153285730070) success：基础NV Counter 6/6、既有recovery 12/12、新增fork继承恢复2/2，REQUIRE_SWTPM=1且无skip；整轮workflow矩阵未结束。


## 56.408 fork 子进程显式 LOCK_UN 提前释放父进程 flock 与 TPM 双 writer 冲突
- 新增两项 Linux 专项测试：fork child 对继承的共享 OFD 执行 LOCK_UN 后，parent/child 均继续存活且 fd 仍打开，但第三方已可取得 LOCK_EX；真实 swtpm 场景中 writer B 完成 before+1 时，writer A 仍可在 B 持锁期间执行第二次 increment。
- writer A 观察到 before+2 后 recovery 必须 RecoveryError/fail closed，journal 保持 dispatching、registry 保持 before；writer B 保持 completed。
- 新增专题报告、CSV、Mermaid、SRC-01-1197 的参考摘要与独立 TaskplanRecord；FRACAS 增加 REQUIRE_SWTPM=1 专项 job。
- 本提交后 CI 待验收；仅限 Linux 本地 POSIX flock + swtpm/libtpms，不代表物理 TPM/HIL；未修改生产代码或冻结 Taskplan.md。


## 56.408 专项 CI 实际验收（2026-12-16）
- FRACAS Run [49772726068](https://github.com/rexyll/RobotServoSystem/actions/runs/49772726068)，swtpm NV Counter 专项 job [153335356454](https://github.com/rexyll/RobotServoSystem/actions/runs/49772726068/job/153335356454) success。
- Ubuntu 24.04 / swtpm 0.7.3-0ubuntu5.24.04.1 / libtpms 0.9.3-0ubuntu4.24.04.1 / tpm2-tools 5.6-1build4；REQUIRE_SWTPM=1。
- 基础 NV Counter 6/6、既有 recovery 12/12、56.407 fork recovery 2/2、56.408 fork-child LOCK_UN conflict 2/2；日志中两项新测试均为 ok，Ran 2 tests，无 skip。
- 实测：child 对共享 OFD 执行 LOCK_UN 后仍持有 FD 且仍存活，parent 也仍存活且 FD 仍打开；新 open 可以取得 LOCK_EX。writer B 完成 before+1 后仍持锁，writer A 在此期间执行第二次 increment，counter 达到 before+2；A recovery 拒绝归因并 fail closed，A registry/journal 不被错误推进。
- FRACAS Run aggregate 为 failure：109 jobs success、3 cancelled、2 skipped、0 failure；取消项为 macOS 检查/恢复任务。仅声明 swtpm 专项 job success，不声明 workflow overall success。
- swtpm/libtpms 是软件模拟器，不代表物理 TPM、掉电、硬件 NV 耐久性或 HIL。未修改生产代码与冻结 Taskplan.md。

## 56.409 独立 open-file description 的 LOCK_UN 负向对照
- 验证 fork child 通过独立 open() 打开同一 sidecar inode 后，对自己的独立 OFD 执行 LOCK_UN，不会解除 parent 原 OFD 的 flock。
- 新增 Linux fork 测试：child 独立 OFD 的 LOCK_EX|LOCK_NB 被 parent 原锁阻塞；child 对未持锁 OFD 执行 LOCK_UN 后，第三方 probe 仍 busy；parent 释放后第三方可取得锁，即使 child fd 仍打开。
- 新增报告、CSV、Mermaid、TaskplanRecord 和 FRACAS job；CI 待验收。不修改生产实现。


## 56.412 状态复核与 56.413 研究进度（2026-12-16）
- 56.412 已提交专题报告、测试、CSV、Mermaid、来源摘要及 FRACAS 独立 Ubuntu job；push run [49813858933](https://github.com/rexyll/RobotServoSystem/actions/runs/49813858933) aggregate 为 failure，当前已获取的 job 列表不足以独立确认 56.412 专项 job 的状态，故不宣称该专题 CI 通过。
- 最新内部研究游标推进至 56.413：验证 Python `set_forkserver_preload()` 的模块导入副作用。preload 模块在 forkserver 中打开并锁定的 non-inheritable fd 会在 fork 时被 worker 继承；在 `os.register_at_fork(after_in_child=...)` 中关闭后，worker 不再保留该 fd。
- 56.413 本地 Linux / CPython 3.13.5 测试 1/1 通过（内部两个隔离 helper 情形均通过）；独立 Ubuntu FRACAS job 已接入，远程 CI 待验收。
- 结论仅适用于本专题 CPython/Linux/POSIX 测试边界；01.01 继续进行中，01.02 未启动；未修改 V1.0 任务基线。


## 56.414 at-fork callback 与 FD 数字复用风险（2026-12-16）
- 新增专题 56.414：验证 `after_in_child` 回调注册顺序和父进程连续 fork 时的持久性；复现捕获旧 FD 整数后，父进程关闭并复用该整数，child callback 误关闭 replacement 文件的风险。
- 新增单一 FD owner 状态管理对照：owner close 时先清空 FD 状态；child callback 检查当前 owner 状态，因此不会关闭复用后的 replacement FD。该模式要求所有 close/transfer 都由同一 owner 管理，不覆盖外部绕过 owner 的关闭路径。
- 本地 Linux / CPython 3.13.5：3 个 unittest 全部通过，无 skip；测试脚本 SHA-256 为 `12ed34485e190b12d7ef27d33c095c0e08d9b2ff910717a669eca25c040f5fba`。
- 新增专题报告、测试、CSV、Mermaid、官方来源摘要和 SRC-01-1208；接入独立 Ubuntu FRACAS job。远程 CI 待验收。
- 01.01 继续进行中；01.02 未启动；不修改冻结 Taskplan.md 或生产 checkpoint 锁实现。


## 56.415 多线程 FD owner 转换与 at-fork 锁协调（2026-12-17）
- 新增专题 56.415：在后台线程 close/open/owner 发布的中间窗口，由主解释器主线程 fork；无同步对照稳定复现 child stale callback 误关闭 replacement FD。
- 同一 owner lock 同时保护 close/open/owner 状态发布，并由 before callback 在 fork 前取得；after_in_parent 释放父进程锁，after_in_child 关闭 child 当前 owner FD 并释放子进程锁。parent FD 保持打开。
- 本地 Linux / CPython 3.13.5：2/2 unittest 通过，无 skip；测试脚本 SHA-256：`71fcb54f303c04f973cec28a526df3d74e318851b37a6ea5f95e6ba128b455ab`。
- 同步更新 56.412/56.414 的 CI 证据：FRACAS Run #921 中各自专项 job 均 3/3 success；56.413 在该 run 中因测试文件语法截断失败，已由 `991d443` 修复，Run #922 queued。
- 新增报告、测试、CSV、Mermaid、参考摘要 SRC-01-1209，并接入独立 Ubuntu FRACAS job。56.415 远程 CI 待验收。
- 01.01 仍进行中；01.02 未启动；不修改冻结 Taskplan.md 或生产 checkpoint 锁实现。


## 56.416 多个 at-fork owner 回调的锁顺序与死锁（2026-12-17）
- 新增双锁测试：普通业务 A→B 获取；正确注册 B→A 后，before 回调按 A→B 获取，after 回调按 B→A 释放；child 确认两锁均可非阻塞获取。
- 错误注册 A→B 会使 before 回调按 B→A 获取，与普通业务 A→B 反向；隔离 helper 确定性形成死锁，外层 subprocess timeout 检出并终止。
- 本地 Linux / CPython 3.13.5：2/2 unittest 通过，无 skip；测试脚本 SHA-256 为 `b4350c9298ff882ee4f5b715eacf476f2a51dfeebfc0f45eef14bebc263f0806`。
- 复用来源 SRC-01-1208/1209；新增专题报告、测试、CSV、Mermaid、参考摘要及独立 Ubuntu FRACAS job。远程 CI 待验收。
- 不修改生产锁实现、TPM witness 协议或冻结 Taskplan.md。


## 56.416 远程验收状态（2026-12-17）
- 56.412：Run #925 专项 job 3/3 success。
- 56.413：Run #925 专项 job 1/1 success。
- 56.414：Run #925 专项 job 3/3 success。
- 56.415：Run #925 专项 job 2/2 success。
- 56.416：Run #926 已创建独立 Ubuntu job，当前 queued，尚未远程验收。


## 56.417 at-fork callback 异常与 unraisable 处理（2026-12-17）
- 新增专题研究 CPython at-fork callback 抛异常时的实际行为：before 异常不会取消 fork；parent/child after 异常也不阻断其进程中的后续 callback；异常通过 sys.unraisablehook 报告。
- 本地 Linux / CPython 3.13.5：2/2 unittest 通过，无 skip；分别验证 before 异常与 parent/child after 异常三种阶段。
- CPython v3.15.2 `Modules/posixmodule.c` 的 `run_at_forkers()` 对 callback 异常调用 `PyErr_FormatUnraisable` 后继续循环；这是实现细节，不作为 Python API 跨实现保证。
- 新增专题报告、测试、CSV、Mermaid、参考摘要和 SRC-01-1210；接入独立 Ubuntu FRACAS job。FRACAS Run [#927](https://github.com/rexyll/RobotServoSystem/actions/runs/49963033915) 的专项 job [154002675983](https://github.com/rexyll/RobotServoSystem/actions/runs/49963033915/job/154002675983) success；Ubuntu / CPython 3.15.2，2/2，无 skip。
- 56.416 已通过远程 CI：Run #926 job 154000488404，Ubuntu / CPython 3.15.2，2/2。
- 不修改生产 checkpoint lock、TPM witness 协议或冻结 Taskplan.md。


## 56.418 Python at-fork callback 列表快照与动态注册时序（2026-12-17）
- CPython v3.15.2 的 `run_at_forkers()` 在每个阶段开始时复制该阶段 callback list；同阶段 callback 内新注册的 callback 不进入当前遍历副本。
- before 阶段注册的 after_in_parent / after_in_child callback 可在当前 fork 后续阶段执行，因为 parent/child after 列表分别在后续阶段取快照。
- 在 parent 或 child after callback 内注册的同阶段 callback，要到对应进程下一次 fork 才执行；child 新注册只影响 child 及其后代。
- 本地 Linux / CPython 3.13.5：3/3 unittest 通过，无 skip；测试文件 Git blob SHA：`f9dfdb602241aa93846e74dc03dc249e4304ebd3`。
- 新增专题报告、测试、CSV、Mermaid、参考摘要和 SRC-01-1211；独立 Ubuntu FRACAS job [154021952832](https://github.com/rexyll/RobotServoSystem/actions/runs/49968878773/job/154021952832) success，CPython 3.15.2 实际执行 3/3，无 skip。
- 不修改冻结 Taskplan.md、生产 checkpoint lock 或 TPM witness 协议；01.01 仍进行中，01.02 未启动。


## 56.419 Python at-fork callback 重复注册、重复执行与增长风险（2026-12-17）
- 同一个 callable 在 before、after_in_parent、after_in_child 中分别显式注册两次，三个阶段各执行两次；没有按 callable identity 去重。
- CPython v3.15.2 的 `register_at_forker()` 对非空 callback 直接调用 `PyList_Append`；API 文档没有承诺 identity 去重，并明确没有注销 callback 的接口。
- parent after callback 每次执行时再次注册自己，连续四次 fork 的调用数为 1、2、4、8；每次 fork 后注册表条目数为 2、4、8、16，暴露无 guard 自注册的几何增长风险。
- 本地 Linux / CPython 3.13.5：2/2 unittest 通过，无 skip；测试脚本 SHA-256：`0b3b5a7704f053e127e4d0b87c9cbf5df77a762906a9ea0c596617b6f436e970`。
- 新增专题报告、测试、CSV、Mermaid、参考摘要和 SRC-01-1212；接入独立 Ubuntu FRACAS job。远程 CI 待验收。
- 建议在进程初始化阶段统一注册；禁止 callback 无条件自注册；动态注册必须有进程内去重 guard。
- 不修改冻结 Taskplan.md、生产 checkpoint lock 或 TPM witness 协议；01.01 仍进行中，01.02 未启动。



## 56.480 最终验收与关闭（2026-12-20）
- 专题 CI Run [50591894010](https://github.com/rexyll/RobotServoSystem/actions/runs/50591894010)：completed/success；Ubuntu 26.04 / Python 3.15.3，py_compile 成功、34/34 tests，8/8 steps。
- 首轮 Run [50591873641](https://github.com/rexyll/RobotServoSystem/actions/runs/50591873641) 仅 1 项夹具断言失败：共模下界测试输入未实际越界；将 `ground_offset_min_mv` 从 -9000 调整为 -9500 mV，模型逻辑未变，修正后 34/34 通过。
- 安全时序审计 Run [50591955150](https://github.com/rexyll/RobotServoSystem/actions/runs/50591955150)：completed/success，2/2 jobs（test 与 collector-integration-smoke）全部成功。
- FRACAS/Taxonomy Run [50591894111](https://github.com/rexyll/RobotServoSystem/actions/runs/50591894111)：完整分页 131/131 jobs 全部 success，主 validate 88/88 steps success；Windows、Ubuntu、macOS 合成伺服观察 jobs 全部成功。
- 56.480 正式关闭；验收仅覆盖来源核对、区间算术模型、合成数据和软件级回归，不代表真实差分链路电气兼容、信号完整性、EMC、误码率、实机或功能安全验证。


## 56.481 RS-422 差分线终端匹配与接收端负载预算（已关闭）
- 新增精确区间模型，计算终端容差与电缆差分特性阻抗组合的 worst-case 反射系数和相对阻抗误差。
- 合成终端电阻、接收器差分输入阻抗和可选偏置网络差分等效阻抗，报告最小差分负载。
- 与驱动器参考测试负载仅作 heavier/equal/lighter 比较；不把匹配误差或负载比较当作 VOD 保证判据。
- 新增 35 项合成测试、专题报告、Mermaid 图、来源摘要 SRC-01-1440 至 SRC-01-1442 和独立 workflow。
- 专题 CI 35/35、独立安全时序审计 2/2 jobs、FRACAS/Taxonomy 131/131 jobs（主 validate 88/88 steps）全部通过。仅限离线模型与合成数据验证，不代表真实线缆、信号完整性或实机验证。


## 56.482 RS-422 多接收器支线传播延迟与本地边沿预算（已关闭）
- 新增离线模型：基于支线长度、电缆速度因子、接入点 0–100% 上升/下降边沿，精确计算单程/往返延迟、TI AN-1031 §9 的 1/8 典型指导限值与最大指导长度。
- 明确必须使用 stub tap 处的最快边沿；远离 driver 的 trunk edge 可能因电缆电容而变慢。不得用 RS-485 1/10 或 10–90% 边沿定义替代 RS-422 的 0–100% 指导。
- 新增 37 项合成测试、专题报告、Mermaid 图、来源摘要 SRC-01-1443 至 SRC-01-1444 和独立 workflow。
- 专题 CI 37/37、独立安全时序审计 2/2 jobs、FRACAS/Taxonomy 131/131 jobs（主 validate 88/88 steps）全部通过。仅限离线模型和合成数据，不代表真实支线/传输线信号完整性验证。


## 56.483 RS-422 T 形支线接点反射、首个回波幅值与主干扰动预算（进行中）
- 建立理想无损三端口 T 接点模型，分别计算初始接点反射、支线末端反射和返回主干的首个回波；用精确有理数表示电压波系数。
- 对比开路、短路、匹配和高阻接收器末端，计算回波往返延迟、相对最快边沿时间及下一轮支线循环系数。
- 明确限制为单支线、一阶回波；不把不同时间事件幅值直接相加，不冒充完整多次反射/真实波形仿真。
- 新增模型、合成单元测试、Mermaid 图、来源摘要和独立 CI；通过本地与远程测试后再进入安全审计及 FRACAS/Taxonomy 全矩阵。
