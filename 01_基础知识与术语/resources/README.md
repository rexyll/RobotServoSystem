# 01 基础知识与术语 — Resources

本目录只存放与本章节直接相关、可合法保存并适合长期核对的资料。

## 资源分类

- images/：产品图片、原理图、结构图和测试照片。
- documents/：DOC、DOCX、PDF、数据手册、应用笔记、论文和允许保存的标准资料。
- videos/：视频文件、允许保存的片段、字幕或演示资料。
- webpages/：允许保存的 HTML、网页快照、PDF 打印件或网页存档。
- diagrams/：自行绘制或生成的架构图、电路图、流程图和时序图。
- datasets/：CSV、XLSX、JSON、测量记录和公开参数数据。
- sources.md：本章节外部/用户提供资料来源登记表。

正文或对话中实际引用、展示或用于论证的资料，都必须登记到 sources.md。可合法下载的图片、文档和视频保存原件；网页保存原始 URL 并尽可能保存许可允许的快照。登记标题、发布者/作者、发布日期/版本、获取日期、URL、本地路径、许可状态和核验状态。

版权或访问权限不允许保存原件时，不得绕过访问控制；改为保存官方 URL、元数据、允许的短摘要/引用和不可保存原因。

## 2026-12-06 新增实时调度分析资料

- `webpages/liu-layland-1973-real-time-scheduling.md`：Liu & Layland 1973，经典RM/EDF单处理器调度理论及利用率界适用条件（SRC-01-0568）。
- `webpages/linux-sched-deadline-edf-cbs.md`：Linux SCHED_DEADLINE的GEDF/CBS、runtime/deadline/period及admission test（SRC-01-0569）。
- `term-audits/2026-12-06-realtime-task-set-schedulability-analysis.md`：任务集模型、固定优先级RTA、RM/EDF、多核与机器人伺服实时性边界专项记录。

## 2026-12-06 优先级反转与锁协议资料

- `webpages/linux-rtmutex-priority-inheritance.md`：Linux RT-mutex、PI-futex与PI chain实现（SRC-01-0570）。
- `webpages/posix-mutex-priority-protocols.md`：POSIX PTHREAD_PRIO_NONE、PTHREAD_PRIO_INHERIT与PTHREAD_PRIO_PROTECT协议语义（SRC-01-0571）。
- `term-audits/2026-12-06-priority-inversion-pi-pcp-semantic-review.md`：优先级反转重复术语、PI、PCP及机器人伺服锁设计专项审查。

- `webpages/sha-rajkumar-lehoczky-1990-priority-inheritance-protocols.md`：Basic PIP与经典PCP的原始论文及阻塞界适用条件（SRC-01-0572）。
- `term-audits/2026-12-06-resource-sharing-blocking-bound-analysis.md`：资源共享、临界区阻塞项B_i及PCP理论边界专项分析。


## 2026-12-06 无锁数据交换与并发同步资料
- `webpages/nonblocking-progress-and-cpp-atomics.md`：Boost.Lockfree进展保证、SPSC/MPSC/SPMC/MPMC及C++原子内存序/lock-free属性（SRC-01-0573～0575）。
- `webpages/linux-seqlock-rcu-and-hazard-pointers.md`：Linux seqcount/seqlock、RCU及Michael 2004 hazard pointer论文摘要（SRC-01-0576～0578）。
- `term-audits/2026-12-06-lock-free-concurrency-semantic-review.md`：进展保证、C++内存模型、内存回收与机器人伺服周期数据通道专项审查。


## 2026-12-06 多轴数据一致性与时间戳资料
- `webpages/ethercat-dc-and-multiaxis-synchronization.md`：EtherCAT DC参考时钟、本地时钟、传播延迟、offset/drift校正与多轴同步边界（SRC-01-0579～0580）。
- `webpages/linux-clock-domains-and-robot-real-time.md`：Linux REALTIME/MONOTONIC/MONOTONIC_RAW/BOOTTIME时钟语义，以及ROS 2 hard/soft/firm实时和周期deadline建议（SRC-01-0581～0583）。
- `term-audits/2026-12-06-multiaxis-temporal-consistency-review.md`：多轴版本/时间一致性、跨时钟域映射、数据年龄、命令批次、过载与验证边界专项审查。


## 2026-12-06 反馈数据新鲜度与PDO有效性资料
- `webpages/ethercat-wkc-and-process-data-freshness.md`：ETG WKC诊断与Beckhoff ESC WKC计数规则，明确WKC正确不证明设备产生新反馈样本（SRC-01-0584～0585）。
- `webpages/ethercat-sm-pdi-watchdog-and-ros2-qos-freshness.md`：SM/PDI watchdog监测边界及ROS 2/DDS Deadline、Lifespan、Liveliness语义（SRC-01-0586～0587）。
- `term-audits/2026-12-06-feedback-freshness-validity-review.md`：反馈新鲜度、样本冻结/重复/乱序、watchdog和上层QoS边界专项审查。


## 2026-12-06 多轴反馈异常与安全控制策略资料
- `webpages/cia402-state-machine-and-drive-control.md`：TI/ABB官方资料，整理CiA 402 Controlword/Statusword、状态转换及Quick Stop/Fault Reaction边界（SRC-01-0588～0589）。
- `webpages/iec61800-5-2-safe-stop-functions.md`：IEC 61800-5-2标准目录摘录及Siemens安全调试手册，整理STO、SS1及设备实现差异（SRC-01-0590～0591）。
- `term-audits/2026-12-06-multiaxis-feedback-safety-control-review.md`：反馈质量、运动组故障传播、普通驱动控制与功能安全分层专项审查。


## 2026-12-06 多轴伺服FTA、FMEA与诊断覆盖率资料
- `webpages/fta-fmea-and-fault-detection-metrics.md`：IEC 60812、IEC 61025、NASA FTA手册及NREL故障检测指标资料摘要（SRC-01-0592～0595）。
- `term-audits/2026-12-06-multiaxis-servo-fta-fmea-review.md`：多轴伺服FTA/FMEA数据质量、共因失效、诊断指标、安全DC边界和分层验证专项审查。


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


## 2026-12-06 伺服驱动器隔离式Σ-Δ电流采样与Sinc滤波同步（56.120）
- `webpages/servo-drive-sigma-delta-sinc-synchronization.md`：ADI Part 1/2、TI AMC1306x Rev.D、SBAA607A及C2000 SDFM API公开资料摘要（SRC-01-0696～0700）。
- `term-audits/2026-12-06-servo-sigma-delta-sinc-synchronization-review.md`：位流/滤波时间语义、PWM冲激响应对齐、SDFM Comparator Filter和保护链验证边界。
- `term-additions/RBS-TERM-1294-1301.md`：8条Σ-Δ/Sinc/PWM同步新术语。
- `templates/servo-drive-sigma-delta-sinc-filter-and-pwm-sync-template.csv`：调制器时钟、抽取参数、滤波群延迟/建立时间及PWM响应中心对齐记录。
- `templates/servo-drive-sdfm-comparator-path-verification-template.csv`：Comparator Filter阈值、滤波延迟、硬件Trip路由和故障验证记录。
- `diagrams/servo-drive-sigma-delta-sinc-sampling-and-protection.mmd`：Σ-Δ位流数据路径、PWM同步、FOC反馈和可选保护路径自绘图源。
- 标准/厂商PDF仅登记官方URL、元数据和摘要；未在未核实再分发许可前复制全文。


## 2026-12-06 电流反馈链故障诊断专题（56.121）
- \`webpages/servo-current-feedback-fault-diagnostics.md\`：PMSM传感器故障诊断/容错论文与TI输入越界、开路诊断资料摘要（SRC-01-0701～0706）。
- \`term-additions/RBS-TERM-1302-1309.md\`：8条电流反馈故障诊断活动术语。
- \`templates/servo-current-feedback-fault-injection-matrix.csv\`：故障注入、检测延迟、隔离、重构误差、降级与恢复记录模板。
- \`diagrams/servo-current-feedback-fault-diagnosis-and-recovery.mmd\`：电流反馈诊断与恢复流程图源。
- \`term-audits/2026-12-06-servo-current-feedback-fault-diagnostics-review.md\`：本专题边界审查；未执行目标硬件故障注入。


## 2026-12-06 电流反馈故障注入与诊断验证（56.122）
- \`webpages/servo-current-feedback-fault-injection-validation.md\`：实验验证论文、多相PMSM故障诊断论文及MathWorks故障注入官方文档摘要。
- \`templates/servo-current-feedback-fault-injection-test-cases.csv\`：故障注入测试用例矩阵。
- \`templates/servo-current-feedback-diagnostic-metrics.csv\`：事件级诊断和重构指标定义。
- \`diagrams/servo-current-feedback-fault-validation-pipeline.mmd\`：MIL/SIL/PIL/HIL/台架/实机验证流程图。


## 2026-12-06 电流反馈故障诊断算法设计与实现（56.123）
- \`webpages/servo-current-feedback-diagnostic-algorithms.md\`：鲁棒状态观察器、区间滑模观察器、滑模电流观察器和Luenberger容错实验资料摘要。
- \`algorithms/servo_current_feedback_diagnostics.py\`：标准库Python离线算法参考原语。
- \`algorithms/test_servo_current_feedback_diagnostics.py\`：算法原语单元测试。
- \`term-additions/RBS-TERM-1310-1314.md\`：5条诊断算法术语补充。

- `diagrams/servo-current-feedback-diagnostic-algorithm.mmd`：电流反馈诊断算法处理链与容错准入流程图源。


## 2026-12-06 PMSM电流观察器建模、离散化与实时实现（56.124）
- \`webpages/pmsm-current-observer-modeling-discretization.md\`：观察器建模、鲁棒性、抖振和时延资料摘要。
- \`algorithms/pmsm_dq_current_observer.py\`：PMSM dq模型、Euler/Tustin离散化和一步预测参考代码。
- \`algorithms/test_pmsm_dq_current_observer.py\`：离线参考代码单元测试。
- \`term-additions/RBS-TERM-1315-1319.md\`：五条观察器/离散化术语补充。

- `diagrams/pmsm-current-observer-model-and-discretization.mmd`：PMSM电流观察器建模、离散化和诊断残差流程图源。


## 2026-12-06 PMSM滑模电流观察器设计与离散实现（56.125）
- `webpages/pmsm-sliding-mode-current-observer-design.md`：五篇PMSM滑模电流观察器/故障重构论文摘要（SRC-01-0723～0727）。
- `algorithms/pmsm_alpha_beta_sliding_current_observer.py`：简化αβ电流预测、预校正残差和Sat注入参考代码。
- `algorithms/test_pmsm_alpha_beta_sliding_current_observer.py`：离线算法单元测试。
- `term-additions/RBS-TERM-1320-1325.md`：滑模面、到达条件、边界层、等效控制注入、抖振和超螺旋算法术语。
- `diagrams/pmsm-sliding-current-observer-diagnostic-flow.mmd`：滑模电流诊断流程图源。


## 2026-12-06 PMSM滑模观察器离散稳定性、采样延迟与量化鲁棒性（56.126）
- `webpages/pmsm-discrete-smo-sampling-delay-quantization.md`：离散PMSM滑模控制、计算延迟、准滑模及传感器故障诊断论文摘要（SRC-01-0728～0733）。
- `algorithms/discrete_smo_scalar_reference.py`：标量离散SMO参考模型，含Sat、一步延迟和量化。
- `algorithms/test_discrete_smo_scalar_reference.py`：6项离线数值/输入边界测试。
- `diagrams/discrete-smo-delay-quantization-validation.mmd`：采样延迟与量化验证流程图源。

## 2026-12-06 PMSM滑模观察器自适应增益、残差阈值与故障检测灵敏度（56.127）
- webpages/pmsm-adaptive-smo-gain-residual-threshold-diagnosis.md：自适应SMO增益、PMSM故障诊断自适应阈值和稳健尺度统计公开资料摘要（SRC-01-0734～0736）。
- algorithms/adaptive_smo_diagnostic_reference.py：有界增益适应、MAD尺度估计、健康基线阈值和滞回状态机离线参考。
- algorithms/test_adaptive_smo_diagnostic_reference.py：9项单元测试。
- algorithms/simulate_adaptive_smo_residual_stream.py：随机种子127的合成残差流和检测指标复现脚本。
- diagrams/adaptive-smo-residual-threshold-diagnostic.mmd：增益调节与故障残差诊断流程图源。
- term-additions/RBS-TERM-1330-1335.md：六条术语补充。


## 2026-12-08 Collector file_storage 隔离预生产卷与快照准入（56.174）
- tools/audit_robot_ot_filestorage_staging_readiness.py、tools/test_audit_robot_ot_filestorage_staging_readiness.py：只读模板/策略审计与单元测试，不操作目标存储。
- templates/robot-ot-filestorage-staging-volume-profile-template.csv：目标卷、文件系统、挂载、fsync、容量/quota与权限盘点。
- templates/robot-ot-filestorage-snapshot-test-plan-template.csv：12项目标环境快照/恢复准入用例；初始均为NOT_EXECUTED。
- templates/robot-ot-filestorage-failure-domain-template.csv：位置、存储账户、身份/删除管理域和不可变备份证据。
- templates/robot-ot-filestorage-restore-evidence-template.csv：快照类别、恢复卷、bbolt、事件对账、RPO/RTO与审批证据。
- webpages/robot-ot-filestorage-staging-readiness-sources.md、diagrams/robot-ot-filestorage-staging-readiness.mmd、term-audits/2026-12-08-robot-ot-filestorage-staging-readiness-review.md。


## 2026-12-08 Linux目标卷只读盘点（56.175）
- tools/inspect_robot_ot_storage_mount_readonly.py、tools/test_inspect_robot_ot_storage_mount_readonly.py：读取目录stat/statvfs和当前mount namespace信息；目标目录不写入。
- schemas/robot-ot-readonly-storage-host-inventory-v1.schema.json：主机侧只读盘点JSON结构。
- webpages/robot-ot-storage-readonly-inventory-sources.md、diagrams/robot-ot-storage-readonly-inventory-flow.mmd、term-audits/2026-12-08-robot-ot-storage-readonly-inventory-review.md。
- 报告必须输出到目标目录之外的不同st_dev设备；目标主机需在真实Collector service identity上下文运行。quota、CSI/provider、fsync/snapshot语义不能由本机探针确认。


## 2026-12-09 Kubernetes CSI持久卷与VolumeSnapshot离线盘点（56.176）
- tools/audit_robot_ot_csi_inventory.py、tools/test_audit_robot_ot_csi_inventory.py：只读解析kubectl预导出的JSON；无集群访问。
- schemas/robot-ot-csi-inventory-report-v1.schema.json：报告结构。
- templates/robot-ot-csi-inventory-evidence-template.csv：把集群对象映射和人工审核结果登记入册。
- webpages/robot-ot-csi-inventory-sources.md、diagrams/robot-ot-csi-inventory-flow.mmd、term-audits/2026-12-09-robot-ot-csi-inventory-review.md。
- 必需导出PVC/PV/StorageClass/CSIDriver/CSINode；可选导出Pod、Snapshot/Content/Class、GroupSnapshot、CRD。
- 报告脱敏backend handles/参数值/CSI nodeID/Pod字段；真实原始导出应由运维保存在受限目录，禁止提交到Git。


## 2026-12-09 Linux主机与Kubernetes CSI跨层证据关联审计（56.177）
- tools/audit_robot_ot_host_csi_correlation.py、tools/test_audit_robot_ot_host_csi_correlation.py：离线关联两个既有层级报告，不连接集群/CRI/CSI。
- schemas/robot-ot-host-csi-correlation-report-v1.schema.json：输出报告Schema。
- templates/robot-ot-host-csi-mount-mapping-template.csv：需由授权操作人员填写并附节点身份与挂载映射证据引用。
- webpages/robot-ot-host-csi-correlation-sources.md、diagrams/robot-ot-host-csi-correlation-flow.mmd、term-audits/2026-12-09-robot-ot-host-csi-correlation-review.md。
- 不可将container mountPath当作node/host path；本地引用不等于内容核实，匹配状态不等于存储准入。


### 56.177 CI验证
- GitHub Actions #226（run 48107960665）通过；47 modules / 527 tests，跨层关联新增28 tests；Collector两条software smoke分别8/8、0 duplicate、0 missing。Artifact 16189056550。无真实节点或CSI现场访问。


## 2026-12-09 Linux 节点容器进程与挂载命名空间只读采集（56.178）
- tools/capture_robot_ot_node_mount_evidence.py、tools/test_capture_robot_ot_node_mount_evidence.py：读取指定 PID 与 PID 1 的 procfs 视图，测试使用合成 procfs 目录。
- schemas/robot-ot-node-mount-observation-v1.schema.json：节点/容器观测报告 Schema。
- templates/robot-ot-node-mount-capture-evidence-template.csv：采集 ID、Pod UID、PID/starttime、namespace hash、mount/device 和证据引用台账。
- webpages/robot-ot-node-mount-capture-sources.md、diagrams/robot-ot-node-mount-capture-flow.mmd、term-audits/2026-12-09-robot-ot-node-mount-capture-review.md。
- 只输出 hash 和必要挂载元数据；真实报告存放受限证据库，禁止提交 Git。


### 56.178 CI验证
- GitHub Actions #229（run 48112816093）通过：48 modules / 558 tests，节点采集专题 31 tests；ResourceWarning=0。
- Collector 两条 software smoke 各 8/8，0 duplicate、0 missing；Artifact 16191945871。CI 使用合成 procfs fixture，非目标节点现场验证。


## 2026-12-09 四层统一关联证据接口（56.179）
- tools/audit_robot_ot_host_csi_correlation.py：现在要求56.175 host report、56.176 CSI report、56.178 node capture report和人工mapping CSV。
- templates/robot-ot-host-csi-mount-mapping-template.csv：增加Pod UID/mountPropagation/readOnly、container hash、PID/starttime/namespace、两侧mount ID/device、machine-id hash、node report digest和引用字段。
- schemas/robot-ot-host-csi-node-correlation-report-v1.schema.json：56.179四层关联报告结构。
- CSI offline inventory新增Pod UID与mountPropagation输出；不连接集群。


- CI #231（run 48115010485）已暴露新接口初始迭代的两项问题：缺少re导入，以及mapping CSV字段清单漏列container_mount_read_only。已补齐，并将CSV观察时间也纳入host/CSI/node三份报告的最大时间偏差计算；Collector smoke job在#231已成功。
- 56.179 新增验证用例覆盖readOnly和CSI mountPropagation不一致；待后续CI完整复验后记录最终测试总数与Artifact。


## 56.179 CI验证
- GitHub Actions #232（run 48115335134）通过：48 modules / 570 tests；56.179 correlation 40、56.176 CSI 17、56.178 node capture 31；ResourceWarning=0。
- Collector软件级SIGKILL/restart与SIGTERM backup/restore smoke各8/8，0 duplicate、0 missing；Artifact 16190814476。无真实Kubernetes/CRI/CSI/节点现场访问。


## 2026-12-09 四层证据包签名认证与WORM准入（56.181）
- tools/robot_ot_evidence_attestation.py、tools/test_robot_ot_evidence_attestation.py：OpenSSL 3.x Ed25519/DSSE签名、in-toto Statement v1和外部trust policy验签。
- schemas/robot-ot-dsse-in-toto-envelope-v1.schema.json、robot-ot-evidence-trust-policy-v1.schema.json、robot-ot-evidence-in-toto-statement-v1.schema.json：信封、信任策略和statement结构。
- templates/robot-ot-evidence-trust-policy-template.json、robot-ot-evidence-signature-verification-register-template.csv、robot-ot-evidence-worm-storage-record-template.csv：独立信任锚、验签记录和WORM配置核验登记。
- webpages/robot-ot-evidence-attestation-sources.md、diagrams/robot-ot-evidence-attestation-flow.mmd、term-audits/2026-12-09-robot-ot-evidence-attestation-review.md。
- DSSE信封、trust policy、公钥和私钥均不得放入56.180包。issuedAt不是可信时间戳；未接入TSA、Sigstore、HSM或云WORM API。未创建/修改云资源，无真实OT现场验证。


### 56.181 CI验证
- GitHub Actions #239（run 48213056639）整体success；50组测试602/602通过，签名认证专题16/16；Python compile和三个Schema JSON语法检查通过。
- Collector两条既有software smoke各8/8唯一送达、0重复、0缺失；Artifact 16242335804。
- 无真实身份目录、TSA、Sigstore、HSM、云WORM、机器人节点/Kubernetes/CRI/CSI或OT现场集成。


## 2026-12-09 证据保管链与生命周期记录（56.182）
- tools/audit_robot_ot_evidence_custody_chain.py：离线seal/verify账本header和事件哈希链，审查事件排序、传递/签收、DSSE envelope、密钥生命周期、时间证明与WORM读回关联。
- schemas/robot-ot-evidence-custody-ledger-v1.schema.json：保管链账本结构契约。
- templates/robot-ot-evidence-custody-ledger-template.json及四份CSV：账本、事件、密钥生命周期、TSA/Rekor证明、WORM对象版本与核验记录。
- webpages/robot-ot-evidence-custody-chain-sources.md、diagrams/robot-ot-evidence-custody-chain-flow.mmd、term-audits/2026-12-09-robot-ot-evidence-custody-chain-review.md。
- 对应研究游标：56.182。

- 56.182最终CI #249（48220698283）通过；原有23项专项覆盖加2项外部proof闭锁测试，合计25/25。

- 后续文档一致性提交由GitHub Actions CI #250（run **48220874712**，commit `85d352ef38c171a360154cb850843d46082864d3`）复核：两个job overall success；52次unittest运行累计652次测试执行记录，56.182专项25/25（工作流中重复执行两次，每次25/25）；Collector两条软件级smoke均8/8送达、0重复、0丢失。Artifact **16245508125**（SHA-256 `f36cdf04dcf186aa7db4eb80b5483e534d27cc053278744309c6900513a0ddd6`）；CI：https://github.com/rexyll/RobotServoSystem/actions/runs/48220874712。该次提交仅收敛专题最终验收记录，未增加新的现场验证。

- 56.182来源去重、25项测试数字和章节游标修订由GitHub Actions CI #251（run **48222259459**，commit `e4f98cbf3c3471944522704cc53f567ea02d910e`）整体复核成功；test与collector-integration-smoke两个job成功，52次unittest运行累计652次测试执行记录，56.182专项25/25（重复执行两次）；Collector两条软件级smoke均8/8送达、0重复、0丢失。Artifact **16246825621**（SHA-256 `64f2dec73305737e0dec0de4973644fbe64c2c603394cc261c2147117c3a938d`）；CI：https://github.com/rexyll/RobotServoSystem/actions/runs/48222259459。


## 2026-12-09 核心术语跨批次深度一致性复核（56.183）
- `term-audits/2026-12-09-core-terms-deep-consistency-audit.md`：RBS-TERM-0001～0048定义范围、首选词、别名、缩写、来源角色和关联关系审查；与全局1,407项术语库精确碰撞检查。
- `../01.01_补充研究_56.183_核心术语定义范围别名与来源质量跨批次深度一致性复核.md`：专题记录及修订决策。
- 数据更新：`datasets/robot-servo-terminology.csv`；规范Prismatic/Sliding joint、Controlled axis别名、M_p/kθ符号、Settling time层级、历史映射别名及全局字段错位。
- 核心48项所引用33个SRC ID均在sources.md中存在；本专题未新增来源ID。未复审所有标准全文，也未执行实机/台架/HIL测试。
- 对应研究游标：56.183；01.01仍进行中，01.02未开始。


## 2026-12-09 伺服生命周期、分层就绪与受控停机（56.184）
- `webpages/servo-lifecycle-readiness-and-shutdown-sources.md`：ROS 2 Control硬件组件生命周期、systemd启动/就绪/超时、TI CiA 402示例及ETG.2200从站状态机边界摘要（SRC-01-0979～0984）。
- `term-audits/2026-12-09-servo-lifecycle-readiness-shutdown-semantic-review.md`：RBS-TERM-1146～1164共19项的语义层级、来源角色、E0证据等级、关系和全局来源缺口审计。
- `../01.01_补充研究_56.184_机器人伺服生命周期分层就绪与受控停机术语治理.md`：56.184专题研究。
- 更新`datasets/robot-servo-terminology.csv`：19项定义/备注/来源/关联，移除分类误填abbreviation，14项补齐来源；所有RBS关系目标有效。
- 全局source_id空缺由34降至20，其中1项为历史映射、19项活动词条仍待复核。本轮未执行真实设备/总线/HIL/功能安全测试。
- 对应研究游标：56.184；01.01仍进行中，01.02尚未开始。


## 2026-12-09 编码器、回零与机械参考点术语资料（56.185）
- `webpages/servo-homing-encoder-reference-sources.md`：HEIDENHAIN单圈/多圈绝对编码器、Rockwell active/passive homing、Beckhoff CiA 402 Home Offset、NumPy周期展开与Siemens homing mark/reference cam资料摘要（SRC-01-0985～0990）。
- `term-audits/2026-12-09-homing-encoder-reference-semantic-review.md`：7项活动术语及Joint Zero Offset重复映射、来源角色、E0证据等级与全局静态审查。
- 对应研究游标：56.185。无实机回零/编码器断电保持/多圈展开/重复性测试。


## 2026-12-09 校准参数估计与标定验证术语（56.186）
- webpages/robot-calibration-parameter-estimation-sources.md：0991～0997，覆盖构型观测性、SciPy残差/WLS/鲁棒loss、Ceres协方差、LTI状态可观测性、NIST full-pose、数据泄漏与kinematic base frame。
- term-audits/2026-12-09-calibration-parameter-estimation-semantic-review.md：0929、0888及1191～1205审查。
- diagrams/robot-calibration-parameter-estimation-workflow.mmd：Calibration Configuration、Identifiability、Residual、WLS、Covariance及Independent Validation流程。
- 更新datasets/robot-servo-terminology.csv及terminology-id-mapping.csv；1191保留ID并历史映射至0929。


## 2026-12-09 伺服安全停止子功能与机器停止类别（56.187）
- webpages/servo-functional-safety-stop-terminology-sources.md：IEC 61800-5-2 Edition 2.1修订摘要、IEC 60204-1 Edition 6.1、ISO 13850生命周期状态、ETG FSoE黑通道及SEW-EURODRIVE SS1/SS2/SOS/SLS产品示例。
- term-audits/2026-12-09-functional-safety-stop-terms-semantic-review.md：1398～1407定义/缩写/别名/关联审查。
- diagrams/servo-functional-safety-stop-functions.mmd：STO、SS1-t/r、SS2-t/r、SOS、SLS以及Stop Category/急停复位关系。
- 更新datasets/robot-servo-terminology.csv；没有增加或重编号term_id。

## 2026-12-09 功能安全等级、架构类别与危险失效度量（56.188）
- `webpages/functional-safety-integrity-levels-and-metrics-sources.md`：IEC 61508-1/-4/-6、ISO 13849-1:2023、IEC 62061:2026版次和Siemens V21模式/指标边界；来源SRC-01-0999～1001及复用来源。
- `term-audits/2026-12-09-safety-integrity-and-metrics-semantic-review.md`：0197～0205、0194/0351和1408～1411语义、字段、来源与关系审查。
- `diagrams/functional-safety-integrity-metrics-map.mmd`：PLr/PL/架构类别、MTTFd/DCavg/CCF与PFDavg/PFH模式选择关系图。
- 更新`datasets/robot-servo-terminology.csv`、`datasets/terminology-id-mapping.csv`及01.01正文；0194映射到0351，增加1408～1411。
- GitHub Actions #286（run 48261312311）对应的test与collector-integration-smoke jobs均成功；范围为安全审计工具/模板测试及Collector软件级smoke，不代表完成SISTEMA/Markov/PFH计算、PL/SIL论证、真实设备/HIL/机器人安全功能验证或认证。

## 2026-12-09 功能安全停止子功能术语碰撞治理（56.189）
- `term-audits/2026-12-09-functional-safety-stop-collision-resolution.md`：人工复核STO、SS1、SS2、SOS、SLS五组术语，新增6条功能安全历史ID映射及来源迁移，并补登记此前遗漏的1181→1189。
- 更新`datasets/robot-servo-terminology.csv`与`datasets/terminology-id-mapping.csv`：1,411条/14列、术语表58条历史映射状态、独立映射台账58条；活动词条来源和关联静态检查通过。
- 对应专题文档：`../01.01_补充研究_56.189_功能安全停止子功能术语碰撞与历史ID治理.md`。未新增来源ID；未运行新CI或真实安全功能/HIL验证。

## 2026-12-09 状态监测术语及电机振动诊断标准边界（56.190）
- `webpages/condition-monitoring-standard-scope-2026.md`：ISO 13372、ISO 17359、ISO 13373-1/-9、ISO 13374及ISO 13379-1官方版次和范围摘要；新增SRC-01-1002（ISO 13373-9:2026）。
- `term-audits/2026-12-09-condition-monitoring-term-collision-review.md`：审查0168/0417同义关系、来源迁移、入向/出向关联和相邻诊断/维护概念边界。
- 更新`datasets/robot-servo-terminology.csv`与`datasets/terminology-id-mapping.csv`：0417→0168，当前术语表1,411条/14列、历史映射59条；活动词条来源与关联静态检查通过。
- 对应专题文档：`../01.01_补充研究_56.190_状态监测术语统一与电机振动诊断标准边界.md`。未执行目标设备监测或诊断测试。

## 2026-12-09 陷波滤波器定义及伺服共振应用（56.191）
- `webpages/notch-filter-sources-2026.md`：MathWorks R2026b通用notch filter设计属性及Mitsubishi MR-J5机械共振陷波参数/风险范围摘要；新增SRC-01-1003。
- `term-audits/2026-12-09-notch-filter-term-collision-review.md`：审查0157/0941同义关系、来源角色、产品/通用定义边界及历史ID映射。
- 更新`datasets/robot-servo-terminology.csv`及`datasets/terminology-id-mapping.csv`：0941→0157；当前术语表1,411条/14列、历史映射状态60条、映射台账60条。
- 对应专题文档：`../01.01_补充研究_56.191_陷波滤波器定义伺服共振应用与历史ID归一.md`。未执行目标伺服轴FRF、滤波标定或闭环稳定性测试。

## 2026-12-09 故障残差与电流反馈诊断术语治理（56.192）
- `webpages/servo-current-feedback-fault-diagnostics.md`：补充ISO 13379-1:2025、IEEE TIA 2026和IEEE TIM 2024公开出版记录复核，明确通用诊断框架与具体PMSM残差方法的证据角色。
- `term-audits/2026-12-09-fault-residual-term-collision-review.md`：对0169/1308审查语义、来源、相邻术语及10条入向关联迁移。
- 更新`datasets/robot-servo-terminology.csv`与`datasets/terminology-id-mapping.csv`：1308→0169；历史映射状态及台账均为61条，活动词条1,350条，活动精确碰撞候选中文44组/英文58组。未新增SRC ID。
- 对应专题文档：`../01.01_补充研究_56.192_故障残差定义与电流反馈诊断应用及历史ID归一.md`。未执行目标硬件故障注入、覆盖率/延迟测量、HIL或实机测试。


## 2026-12-09 Health Indicator / Condition Indicator 分层（56.193）
- `webpages/condition-indicator-vs-health-indicator-sources-2026.md`：MathWorks、ADS-79A-HDBK和PHM Society资料的CI/HI概念与术语差异摘要；新来源SRC-01-1004～1006。
- `term-audits/2026-12-09-health-indicator-condition-indicator-semantic-review.md`：审查0170/0418首选词重复、Condition Indicator别名误归、来源和关系分层。
- 更新`datasets/robot-servo-terminology.csv`与`datasets/terminology-id-mapping.csv`：0418→0170；新增活动词条1412 Condition Indicator。当前1,412条/14列、历史映射62条、映射台账62条、活动词条1,350条。
- 对应专题文档：`../01.01_补充研究_56.193_健康指标与状态特征指标分层命名差异及历史ID治理.md`。未执行目标CI特征、HI融合、退化或RUL验证。

## 2026-12-09 危险率与可修复系统失效发生率（56.194）
- `webpages/hazard-rate-vs-failure-intensity-sources-2026.md`：NIST Chapter 8相关条款与IEC 61124:2023、IEC 61703:2016官方目录摘要。
- `term-audits/2026-12-09-hazard-rate-repairable-failure-intensity-semantic-review.md`：0190/0357归一、0189指标族调整、1413 ROCOF及关联迁移。
- 更新术语CSV、历史映射台账与sources.md；未进行目标设备可靠性估计、HIL或实机验证。


## 2026-12-09 维修、修复与恢复时间术语治理（56.195）
- webpages/mean-repair-restoration-times-sources-2026.md：IEC 60050-192、IEC TS 61400-26-4、ISO/TR 12489、ISO 14224及NASA可用性口径摘要；新增来源SRC-01-1008～1009并复用既有来源。
- term-audits/2026-12-09-maintenance-time-terminology-review.md：MTTR/MRT/MART/MTTRes/MACMT/MDT的来源限定、事件时间线及重复缩写审查。
- diagrams/servo-maintenance-time-taxonomy.mmd：维修准备、主动修复、恢复及down-time指标的时间线图源。
- datasets/robot-servo-terminology.csv：修订0182、0185、0186、0325～0328、0330并新增1414～1418；不改历史映射台账。


## 2026-12-09 机器人伺服FRACAS与维修事件数据模型（56.196）
- specifications/servo-fracas-data-model-v1.md：六实体规范化数据模型、事件生命周期、字段字典、时间口径和兼容规则。
- schemas/servo-fracas-event-v1.schema.json：Draft 2020-12 JSON Schema。
- examples/servo-fracas-synthetic-example-v1.json：纯合成事件，示例含并行诊断/物流等待。
- tools/validate_servo_fracas_v1.py：标准库结构、CSV列、主键/关联和时间顺序校验器。
- templates/servo-fracas-*-v1.csv：六张规范化空表；旧扁平模板保留兼容。
- webpages/servo-fracas-data-model-sources-2026.md、term-audits/2026-12-09-fracas-term-collision-review.md：来源和术语治理材料。


## 2026-12-09 机器人伺服失效分类体系与厂商告警码映射（56.197）
- specifications/servo-failure-taxonomy-v1.md：建立症状、厂商告警、功能失效模式、机理、原因、影响及处置的正交分类初稿。
- templates/servo-failure-taxonomy-v1.csv：项目分类词表模板。
- templates/servo-vendor-alarm-mapping-v1.csv：厂商原始告警码、型号/固件/手册版本、停止方式、映射关系和证据等级模板。
- webpages/servo-failure-taxonomy-sources-2026.md：Delta ASDA-A3、Yaskawa Sigma-7、Mitsubishi MR-J5、Siemens SINAMICS V90官方资料摘要。只登记链接和摘要，不复制受版权保护手册。
- 进行中：尚未完成首批taxonomy叶节点和四家厂商的代表性代码映射，未开展现场相关性验证。

- 首批词表4条，首批厂商告警映射5条；Delta AL08A、Yaskawa A.100、Mitsubishi AL.020、Siemens F7801/F31110。Yaskawa记录限定特定FT/EX tracking手册型号，Siemens F31110仅候选映射。
- 静态检查确认CSV列数、唯一ID及来源ID登记；未开展现场故障相关性验证。

- taxonomy词表现包含4个症状节点及24个初始工程分类节点（功能失效模式6、机理7、原因7、影响4）；字段增加classification_dimension。
- FRACAS Failure Item模板和JSON Schema已同步增加taxonomy引用字段；Python校验器表头常量同步更新，尚未执行Python。

 
## 2026-12-09 FMEA/FMECA与失效分类词表关联（56.198）
- `specifications/servo-fmea-taxonomy-link-v1.md`：定义外部FMEA/FMECA分析项与版本化taxonomy节点的关联契约、字段语义、证据等级和校验规则。
- `templates/servo-fmea-taxonomy-link-v1.csv`：一行一条关联的空模板；未取得受控FMEA分析源文件前不填造分析ID或风险排序。
- `webpages/servo-fmea-taxonomy-link-sources-2026.md`：IEC 60812:2018官方出版记录、范围和FMEA/FMECA边界摘要；新增SRC-01-1015。
- 明确FMEA/FMECA潜在失效分析与FRACAS实际事件记录分离；厂商告警码不得直接推断FMEA失效模式/机理/原因。

 
## 2026-12-09 FRACAS / taxonomy / FMEA交叉引用自动校验（56.199）
- `tools/validate_servo_fracas_v1.py`：扩展标准库校验器，检查taxonomy主键/父节点/来源、厂商代码映射的精确产品与手册范围重复、悬空taxonomy目标、FMEA关联字段/维度/证据/状态、FRACAS Failure Item可选taxonomy三元组及Schema CSV列一致性。
- `.github/workflows/servo-fracas-taxonomy-validation.yml`：对resources变更和PR执行校验。
- GitHub Actions run [48330834135](https://github.com/rexyll/RobotServoSystem/actions/runs/48330834135) 成功；校验为结构/引用一致性，不代表现场根因确认、FMEA充分性、风险可接受性或设备/HIL验收。

 
## 2026-12-09 电机、驱动器与反馈系统失效分类细化（56.200）
- `specifications/servo-failure-taxonomy-motor-drive-feedback-2026.md`：37个新增分类节点、四条Rockwell Kinetix 6000手册级告警映射、证据边界及版本治理说明。
- `webpages/servo-failure-taxonomy-motor-drive-feedback-sources-2026.md`：归档IEC 60034-18-41/-42、IEC 60034-27-4、IEC 61800-5-1、IEC 61800-5-3、Rockwell Kinetix 6000和Renishaw RESOLUTE官方资料；登记SRC-01-1016至SRC-01-1022。
- Taxonomy保持完整快照：v1.0.0保留原28节点；v1.1.0为65节点完整快照（复制原28节点并新增37个proposed节点）。新增节点未获领域审核前不可作为已确认根因。
- 新增Rockwell Kinetix 6000 E07/E20/E09/E10映射，目标固定到症状词表v1.1.0；映射仅证明手册代码含义，不证明现场根因。
- 本轮没有电机绝缘测试、局部放电/浪涌、功率器件测试、编码器信号裕量/EMC或现场故障注入。


## 2026-12-09 伺服对象层级与跨厂商语义映射

- `templates/servo-asset-object-hierarchy-v1.csv`：RBS-SERVO-OBJECT v1.0.0参考对象层级；不是产品BOM/库存。
- `schemas/servo-asset-object-hierarchy-v1.schema.json`：对象层级记录Schema。
- `templates/servo-cross-vendor-semantic-relations-v1.csv`：厂商告警映射之间的成对语义关系。
- `schemas/servo-cross-vendor-semantic-relations-v1.schema.json`：跨厂商关系记录Schema。
- `specifications/servo-asset-hierarchy-and-cross-vendor-mapping-v1.md`：层级规则、关系类型、适用范围和证据限制。
- `tools/validate_servo_fracas_v1.py`：增加对象父节点/层级/循环和跨厂商映射端点/目标/来源检查。

## 2026-12-09 产品型号、订货号与BOM关联模型（56.203）
- templates/servo-product-object-bom-link-v1.csv：通用对象类型到厂商产品系列/型号/订货配置/BOM项/资产实例的关系模板；当前仅有2条系列级候选记录，未填精确型号、订货号或BOM。
- schemas/servo-product-object-bom-link-v1.schema.json、specifications/servo-product-object-bom-link-v1.md：关联字段、关系类型、证据等级和分层约束。
- webpages/servo-product-object-bom-link-sources.md：复用SRC-01-0636与SRC-01-1014官方来源，明确只能支持系列级上下文。
- tools/validate_servo_fracas_v1.py：校验关系目标、来源、状态、系列级空字段和BOM项必填字段。

## 2026-12-09 精确型号、订货号与产品参数证据（56.204）
- templates/servo-product-parameter-evidence-v1.csv：17条参数证据记录，包含Delta ASDA-A3型号代码候选3条、Siemens V90 PN 200 V精确订货号参数14条。
- schemas/servo-product-parameter-evidence-v1.schema.json、specifications/servo-product-parameter-evidence-v1.md：参数身份层级、数值/文本、单位、工况、文档修订、PDF页码和证据约束。
- webpages/servo-product-parameter-evidence-sources.md：SRC-01-1023 Delta官方A3手册和SRC-01-1024 Siemens V90 PN操作说明来源摘要。
- tools/validate_servo_fracas_v1.py：新增参数记录CSV、Schema、来源ID、身份层级和值类型校验；同时检查产品对象/BOM关系表中的精确订货号候选关系。


## 2026-12-09 电机—驱动器官方配套关系与兼容性矩阵（56.205）
- `templates/servo-motor-drive-compatibility-v1.csv`：4条官方配套证据记录（Delta 3条条件型号模式；Siemens 1条官方明确配套模式）。
- `schemas/servo-motor-drive-compatibility-v1.schema.json`、`specifications/servo-motor-drive-compatibility-v1.md`：身份层级、配套类别、选件占位符、证据和状态规则。
- `webpages/servo-motor-drive-compatibility-sources.md`：复用SRC-01-1023与SRC-01-1024，记录官方手册页码和适用范围。
- `tools/validate_servo_fracas_v1.py`：增加兼容矩阵唯一ID、来源、厂商/产品系列、数值、占位符和候选状态校验。
- 不将Delta驱动器后缀或Siemens电机□选件展开为猜测SKU；所有记录保持proposed，静态校验不代表实机兼容或采购批准。


## 2026-12-09 反馈编码器、抱闸、线缆连接器与固件兼容性（56.206）
- `templates/servo-feedback-brake-cable-interface-v1.csv`：7条接口证据记录（Delta 3条、Siemens 4条）。
- `schemas/servo-feedback-brake-cable-interface-v1.schema.json`与`specifications/servo-feedback-brake-cable-interface-v1.md`：编码器、Motor ID、动力/反馈线缆、抱闸及固件依赖的字段与证据规则。
- `webpages/servo-feedback-brake-cable-interface-sources.md`：新增SRC-01-1025（Delta ASDA-A3 2024-01-24版）及SRC-01-1026（Siemens V90 PN/S-1FL6 08/2023版）的官方来源摘要。
- `tools/validate_servo_fracas_v1.py`：增加接口CSV表头、唯一ID、来源、产品范围、枚举、固件版本不臆测、绝对编码器电池信息及抱闸供电字段校验。
- 所有记录保持proposed；线缆pattern不等于完整订货号，固件手册条目未给出完整Motor ID兼容版本矩阵。


## 2026-12-09 伺服电机与机械负载选型及动态匹配（56.207）
- templates/servo-load-matching-case-v1.csv：3条合成案例，覆盖旋转轴、滚珠丝杠轴和垂直滚珠丝杠轴；所有案例为low/proposed，不代表真实型号或实测。
- schemas/servo-load-matching-case-v1.schema.json、specifications/servo-load-matching-v1.md：惯量折算、速度/加速度、动态转矩、周期RMS转矩、垂直轴重力转矩、保持制动器和再生能量边界。
- webpages/servo-load-matching-sources.md：新增SRC-01-1027 Siemens V90/S-1FL6选型附录及SRC-01-1028 Delta ASDA-A3再生能量算例。
- tools/validate_servo_fracas_v1.py：新增案例Schema契约、CSV表头/唯一ID、数值范围、运动时间、垂直轴输入、来源登记及synthetic保守状态校验。静态校验不代表完整动力学/热分析或实机验证。


## 2026-12-09 伺服电机—机械负载匹配计算内核（56.207增补）
- tools/servo_load_matching_calculator.py：标准库受限计算内核；仅计算电机侧惯量、惯量比、惯性加减速转矩、旋转动能和垂直滚珠丝杠提升方向重力转矩幅值。
- tools/test_servo_load_matching_calculator.py：5项单元测试；FRACAS CI增加unittest和CLI smoke test。
- examples/servo-load-matching-synthetic-input-v1.json：独立合成输入；不关联厂商型号或来源参数。
- 不计算热等效转矩、过载曲线、实际方向相关负载、制动电阻或抱闸安全；不输出选型通过/失败结论。


## 2026-12-10 轨迹同步惯性转矩剖面与周期RMS计算（56.208）
- `tools/servo_load_matching_calculator.py`：增加正向rest-to-rest梯形轨迹分段惯性转矩剖面，逐段输出起止时刻、持续时间、惯性转矩和速度端点；增加完整周期惯性RMS。
- `tools/test_servo_load_matching_calculator.py`：新增2项测试，覆盖加速正转矩/减速负转矩、周期RMS、未分配周期余量显式建模。
- 专题报告：`../01.01_补充研究_56.208_轨迹同步惯性转矩剖面与周期RMS计算.md`；模型规范已追加56.208公式和边界。
- 不将惯性RMS称为热等效转矩；垂直重力、摩擦、工艺外力、过载曲线、热模型、再生和抱闸安全均未纳入。


## 2026-12-10 方向相关负载转矩与完整轨迹总转矩模型（56.209）
- `tools/servo_load_matching_calculator.py`：增加`motion_direction`、正/负方向传动效率、带符号负载轴外部需求转矩、摩擦阻力幅值；增加`required_motor_torque_profile`、总需求转矩峰值和周期RMS。
- `schemas/servo-load-matching-case-v1.schema.json`：增加方向和负载输入可选字段；原CSV案例模板保持原列不变。
- `examples/servo-load-matching-synthetic-input-v1.json`：补入方向效率和负载字段，仍为合成数据。
- `tools/test_servo_load_matching_calculator.py`：扩展至14项测试，覆盖正/负行程、motoring/regenerative简化映射、方向效率、摩擦符号、垂直重力符号及非法输入。
- `specifications/servo-load-matching-v1.md`与56.209专题报告记录公式、约定和限制。
- 总需求RMS不是热等效转矩；静态效率采用标记的保守近似；没有真实产品效率/实测轴数据、热/制动安全或HIL/实机验证。


## 2026-12-10 伺服电机周期负载热模型（56.210）
- tools/servo_motor_thermal_model.py：单节点绕组等效热模型，分段精确温度更新和周期稳态迭代。
- tools/test_servo_motor_thermal_model.py：8项单元测试，覆盖解析稳态、温度相关铜耗反馈、周期温度轨迹和输入边界。
- schemas/servo-motor-thermal-case-v1.schema.json、examples/servo-motor-thermal-synthetic-input-v1.json：热模型输入契约和纯合成示例。
- specifications/servo-motor-thermal-model-v1.md：热平衡方程、参数来源、工作制和模型限制。
- webpages/servo-motor-thermal-modeling-sources-2026.md：IEC 60034-1:2026、MathWorks、IET和IEEE来源摘要；SRC-01-1029～1032已登记。
- 单节点模型不推断铁耗/磁体/机械损耗，不把转矩RMS直接转换为铜耗；无目标电机台架温升、热参数辨识或HIL/实机验证。


## 2026-12-10 电机损耗分离与多节点LPTN辨识（56.211）
- tools/servo_motor_lptn.py、tools/test_servo_motor_lptn.py：多节点热阻/热容网络模拟、隐式Euler、周期稳态和节点/损耗拓扑检查。
- tools/servo_motor_lptn_identification.py、tools/test_servo_motor_lptn_identification.py：固定拓扑/热容条件下基于热平衡回归和NNLS辨识热导，检查设计矩阵秩与条件数。
- schemas/servo-motor-lptn-case-v1.schema.json、examples/servo-motor-lptn-synthetic-input-v1.json：四节点合成热网络输入。
- schemas/servo-motor-lptn-identification-v1.schema.json、examples/servo-motor-lptn-identification-synthetic-input-v1.json：三节点合成参数回收数据。
- templates/servo-motor-loss-separation-v1.csv、servo-motor-lptn-temperature-measurements-v1.csv、servo-motor-lptn-thermal-edges-v1.csv：损耗、温度测点及热边记录模板。
- specifications/servo-motor-loss-separation-and-lptn-identification-v1.md、webpages/servo-motor-loss-separation-and-lptn-identification-sources-2026.md：方法边界与标准/论文资料摘要。
- 来源登记SRC-01-1033～1037，复用SRC-01-1032。合成结果不代表真实电机损耗或温升。


## 2026-12-10 伺服电机热试验设计与数据采集（56.212）
- tools/servo_motor_thermal_test_validator.py、tools/test_servo_motor_thermal_test_validator.py：检查run配置、共同clock_id、通道/校准信息、时间戳/最大间隔、无效样本和原始文件SHA-256引用。
- tools/servo_measurement_uncertainty.py、tools/test_servo_measurement_uncertainty.py：一阶GUM标量不确定度传播、相关系数与相关矩阵半正定检查、扩展不确定度计算。
- schemas/servo-motor-thermal-test-dataset-v1.schema.json、examples/servo-motor-thermal-test-synthetic-dataset-v1.json：温度/扭矩/转速/电气趋势通道的合成同步数据契约。
- schemas/servo-measurement-uncertainty-v1.schema.json、examples/servo-measurement-uncertainty-synthetic-input-v1.json：合成不确定度预算。
- templates/servo-motor-thermal-test-plan-v1.csv、servo-motor-thermal-sensor-register-v1.csv、servo-motor-thermal-acquisition-channel-v1.csv、servo-motor-thermal-uncertainty-budget-v1.csv、servo-motor-thermal-test-matrix-v1.csv、servo-motor-thermal-raw-file-manifest-v1.csv：试验、传感器、采集、预算、矩阵和原始文件模板。
- specifications/servo-motor-thermal-test-design-and-acquisition-v1.md：测温方法、功率边界、同步、多速率、试验流程、稳态判据及56.211数据准入要求。
- webpages/servo-motor-thermal-test-design-sources-2026.md：新增SRC-01-1038～1046，其中1034和1033复用既有记录。
- 示例数据全部synthetic_calculation；数据校验器只验证结构/采样完整性，不能替代传感器校准或试验验收；不确定度工具不能自动推断覆盖概率。


## 2026-12-10 伺服电机热模型独立验证与输入不确定度传播（56.213）
- tools/servo_motor_thermal_validation.py、tools/test_servo_motor_thermal_validation.py：完整run和load profile隔离检查，逐节点Bias/MAE/RMSE/P95/Max、峰值/峰值时间、整段漂移、cycle_id周期漂移、lag-1残差相关及预测分位区间点覆盖诊断。
- tools/servo_motor_thermal_uncertainty.py、tools/test_servo_motor_thermal_uncertainty.py：Monte Carlo直接调用56.210单节点或56.211多节点求解器，支持normal、rectangular、triangular、lognormal边缘分布，固定种子，报告经验分位数及输入—输出Pearson敏感性。
- schemas/servo-motor-thermal-validation-v1.schema.json、examples/servo-motor-thermal-validation-synthetic-input-v1.json：独立验证数据结构和合成示例。
- schemas/servo-motor-thermal-uncertainty-propagation-v1.schema.json、examples/servo-motor-thermal-uncertainty-synthetic-input-v1.json：输入不确定度传播契约和合成案例；细粒度分布/目标边界由运行时工具再次校验。
- templates/servo-motor-thermal-validation-run-register-v1.csv、servo-motor-thermal-validation-observations-v1.csv、servo-motor-thermal-uq-input-budget-v1.csv、servo-motor-thermal-validation-report-v1.csv：运行集登记、节点观测、输入UQ预算、验证报告模板。
- specifications/servo-motor-thermal-model-validation-and-uncertainty-v1.md：完整运行隔离、测量/预测对齐、误差指标、输入分布、相关性、模型形式误差和真实验证准入。
- webpages/servo-thermal-model-validation-and-uq-sources-2026.md：新增SRC-01-1047～1050（ASME V&V 20、JCGM 101、NIST IR 8298、NASA-STD-7009B）。
- 本轮案例均为合成数据；当前Monte Carlo只支持独立边缘分布，未包含模型形式误差/遗漏热路径/未列参数；validation工具检查ID而非证明物理独立；CI不等于热台架验证。


## 2026-12-10 伺服电机热模型残差结构诊断与试验可辨识性（56.214）
- tools/servo_motor_thermal_residual_diagnostics.py、tools/test_servo_motor_thermal_residual_diagnostics.py：对独立validation run按节点计算残差Bias/MAE/RMSE/样本标准差/最大误差、残差趋势斜率、Durbin-Watson、lag autocorrelation、正负符号runs统计及声明工况因子的等数量分箱诊断。
- tools/servo_motor_thermal_experiment_design.py、tools/test_servo_motor_thermal_experiment_design.py：调用56.210单节点和56.211多节点热模型内核，对候选参数进行有限差分敏感度计算；按节点测量标准不确定度和参数特征尺度标准化，计算FIM奇异值/秩/条件数/参数列相关/log-determinant，并统计多因子离散试验网格覆盖。
- schemas/servo-motor-thermal-residual-diagnostics-v1.schema.json、examples/servo-motor-thermal-residual-diagnostics-synthetic-input-v1.json：合成验证run残差诊断契约及案例。
- schemas/servo-motor-thermal-experiment-design-v1.schema.json、examples/servo-motor-thermal-experiment-design-synthetic-input-v1.json：合成候选工况矩阵、热模型参数和测量不确定度数据契约。
- templates/servo-motor-thermal-residual-observations-v1.csv、servo-motor-thermal-experiment-matrix-v1.csv、servo-motor-thermal-identifiability-parameters-v1.csv、servo-motor-thermal-design-space-v1.csv：残差数据、试验矩阵、候选参数尺度和设计空间模板。
- specifications/servo-motor-thermal-residual-and-identifiability-v1.md：残差符号、运行隔离、图形诊断、局部敏感度/FIM、数值秩、条件数和有限网格覆盖边界。
- webpages/servo-thermal-residual-and-identifiability-sources-2026.md：新增SRC-01-1051～1055（NIST残差诊断、参数敏感度奇异值、实际可辨识性综述及热试验设计研究）。
- 本轮案例全部为synthetic_calculation；不宣称结构可辨识证明、全局参数唯一、自动最优试验或真实电机验证。


## 2026-12-10 联合参数不确定度与Profile Likelihood（56.215）
- `tools/servo_motor_thermal_joint_inference.py`：联合不确定度与Profile Likelihood入口，调用56.210单节点/56.211多节点模型。
- 联合Monte Carlo支持独立边缘和Gaussian Copula；验证潜在正态相关矩阵，分别报告潜在矩阵、样本Pearson矩阵和温度经验分位数。
- Profile Likelihood逐个固定目标参数并重新优化其他候选热参数；仅从校准run拟合，不接收validation数据。
- `tools/test_servo_motor_thermal_joint_inference.py`：8项单元测试；CI增加2条合成CLI smoke test。
- `schemas/servo-motor-thermal-joint-inference-v1.schema.json`：联合UQ/Profile输入契约。
- `examples/servo-motor-thermal-joint-uq-synthetic-input-v1.json`、`servo-motor-thermal-profile-synthetic-input-v1.json`：Gaussian Copula与双参数Profile合成案例。
- `templates/servo-motor-thermal-joint-parameter-correlation-v1.csv`、`servo-motor-thermal-profile-calibration-observations-v1.csv`：联合相关和校准观测模板。
- `specifications/servo-motor-thermal-joint-uncertainty-and-profile-likelihood-v1.md`、`webpages/servo-thermal-joint-inference-sources-2026.md`；SRC-01-1056～1059已登记。
- 所有案例为synthetic_calculation；Copula依赖结构须有来源；Profile独立高斯误差假设和简化优化器限制见规范。


## 2026-12-10 Profile-Wise热模型预测置信集合（56.216）
- `tools/servo_motor_thermal_profile_prediction.py`：将56.215一维参数profile集合和二维参数联合置信域映射到56.210/56.211热模型预测输出；输出nominal prediction、单参数profile区间、合并一维profile-wise置信包络和二维interest parameter联合区域预测包络。
- 支持held_out_validation_runs覆盖审查；验证run ID必须和校准run ID不重叠；validation只计算观测落入率，不拟合参数。测量标准不确定度扩展guard-band另行输出。
- `tools/test_servo_motor_thermal_profile_prediction.py`：7项测试，覆盖一维/二维置信集合、多节点LPTN、validation隔离、覆盖检查与非法目标拒绝。
- `schemas/servo-motor-thermal-profile-prediction-v1.schema.json`、`examples/servo-motor-thermal-profile-wise-prediction-synthetic-input-v1.json`：输入Schema和合成案例。
- `templates/servo-motor-thermal-profile-wise-prediction-scenarios-v1.csv`、`servo-motor-thermal-profile-wise-validation-observations-v1.csv`、`servo-motor-thermal-joint-profile-region-v1.csv`：预测工况、验证数据及联合profile区域登记模板。
- `specifications/servo-motor-thermal-profile-wise-prediction-v1.md`、`webpages/servo-thermal-profile-prediction-sources-2026.md`；SRC-01-1060～1062已登记。
- 当前只生成确定性模型响应的点态置信集合，不含观测噪声/模型形式误差，不是完整future observation prediction interval；组合profile-wise envelope为近似整体置信集合，二维区域受网格分辨率和局部优化影响。
- 所有输入/验证案例为synthetic_calculation；无真实电机预测区间覆盖/HIL/实机证据。

- 56.216 CI：Run 48486475564 success，7项新增测试、全部93项工作流单元测试和13条CLI smoke test通过；并行Servo safety timing and arbitration audit Run 48486475382 success。未执行目标电机预测覆盖实测。

## 2026-12-10 热模型预测与验证 Profile Likelihood（56.217）
- tools/servo_motor_thermal_prediction_profile.py：复用56.215校准似然；扫描未来验证温度并逐点重优化候选热参数，计算Validation Profile Likelihood（VPL）。
- 按SRC-01-1061论文Eq.15–16从VPL最优模型响应恢复Prediction Profile Likelihood（PPL），去除未来测量残差惩罚，输出恒等式计算误差。
- 单节点和多节点LPTN均支持；确定性多起点有界坐标优化，profile网格暖启动，输出参数、响应、卡方、Delta卡方、连通分量、边界限制和收敛状态。
- tools/test_servo_motor_thermal_prediction_profile.py：6项单元测试；覆盖PPL/VPL恒等式、未来SD不参与校准参数拟合、无效输出键/SD拒绝、多节点LPTN和确定性重复。
- schemas/servo-motor-thermal-prediction-validation-profile-v1.schema.json、examples/servo-motor-thermal-prediction-profile-synthetic-input-v1.json：输入契约和合成样例。
- templates/servo-motor-thermal-prediction-validation-profile-v1.csv、specifications/servo-motor-thermal-prediction-profile-v1.md、webpages/servo-thermal-prediction-profile-sources-2026.md及专题报告已新增；SRC-01-1063登记profile优化数值算法参考。
- PPL针对确定性模型响应；VPL针对未来单次带测量噪声观测。有限网格/多起点不保证全局最优或全域覆盖；统计假设和模型形式误差边界详见技术规范。
- 全部案例为synthetic_calculation；未执行真实目标电机温升试验、预测覆盖率验证、HIL或实机验证。
- 56.217 CI：Run 48488791383 success；13套单元测试99/99通过，14/14条合成CLI smoke test通过。

## 2026-12-10 热模型 Profile Likelihood Bootstrap 阈值校准（56.218）
- tools/servo_motor_thermal_profile_bootstrap.py：逐null value做参数化Bootstrap，按约束零假设拟合生成数据，逐复制拟合无约束和约束模型，输出经验LR分布、经验阈值、原始Profile LR与渐近卡方阈值判定对比。
- 支持单节点热模型、多节点LPTN；1～4个候选热参数，单参数兴趣值可提供一至七个null候选值。
- 可选measurement_covariance_c2：已知正定协方差用Cholesky白化/相关Gaussian抽样；未提供则按各观测标准不确定度构造独立对角协方差。对角元素须与标准不确定度平方一致。
- 首轮CI发现数值嵌套次序反转；修正为先完成约束拟合，再将约束解作为完整模型起点，且保留起点目标值为可行候选，避免局部优化移动到更差解后错误报告LR。
- tools/test_servo_motor_thermal_profile_bootstrap.py：8项测试，覆盖boundary null、seed重复性、相关协方差、非正定矩阵、对角一致性、null边界/重复值和复制数校验。
- 新增Schema、合成示例、CSV模板、规范、专题报告和网页来源摘要；SRC-01-1064登记Tönsing et al. (2023)有限样本非线性ODE likelihood-ratio统计量研究。
- 边界：阈值条件于所声明模型、数据设计和已知误差协方差；不估计未知AR(1)、传感器漂移或过程噪声，不防护模型形式错误；20次复制只用于CI冒烟，不能作为精确95%尾分位。
- 全部案例为synthetic_calculation；没有真实目标电机profile区间覆盖、热台架、HIL或实机验证。
- 56.218 CI：Run 48491348552 success；14套单元测试107/107，15/15合成CLI smoke test通过。

 
## 2026-12-10 热模型Bootstrap区间端点与覆盖率评估（56.219）
- tools/servo_motor_thermal_profile_bootstrap_validation.py：adaptive interval逐点重新校准Bootstrap阈值，二分定位状态切换并报告多分量、边界截断与预算状态。
- 同工具pointwise coverage操作按真实参数向量生成独立外层合成数据，运行内层Bootstrap检验反演，并与渐近卡方阈值比较。
- 每个Bootstrap尾分位数输出顺序统计量Monte Carlo区间；覆盖率输出外层MCSE和Wilson 95%区间。
- 新增5项测试、Schema、两个synthetic示例、规范、专题报告、流程图、CSV模板和SRC-01-1065～1067来源摘要。
- 初始网格可能漏掉窄分量；点态覆盖率不等于全参数域覆盖；不代表真实电机实验。

 
### 56.219 CI验证
- Run [48493243780](https://github.com/rexyll/RobotServoSystem/actions/runs/48493243780) success：112/112单元测试、17/17合成CLI smoke test、FRACAS/taxonomy/FMEA引用检查通过；Bootstrap验证专项5/5。
- 安全审计与Collector软件集成冒烟Run [48493243806](https://github.com/rexyll/RobotServoSystem/actions/runs/48493243806) success。
- 软件CI不构成真实电机数据覆盖率、热台架、HIL或实机验证。

 
## 2026-12-10 Bootstrap置信集合网格/随机种子稳定性（56.220）
- tools/servo_motor_thermal_profile_bootstrap_stability.py：执行初始网格点数×随机种子全因子敏感性矩阵；共享seed跨网格配对，比较网格效应与seed效应。
- 默认对最小网格/第一个seed基准配置做完整重复运行，比较整个JSON结果；记录Python实现、版本和标准库random生成器。
- 每对结果比较置信集合分量数、边界截断、端点偏移、端点Bootstrap分位数MC歧义和搜索预算；输出STABLE、SENSITIVE或INCONCLUSIVE状态。
- 新增7项测试、Schema、synthetic示例、规范、专题报告、流程图、两张CSV模板及SRC-01-1068～1069来源摘要。
- 注意：最密网格只是参考，可能仍漏掉窄置信分量；有限seed数不建立严格MC误差上界；不代表实测/台架/HIL/实机验证。

 
### 56.220 CI验证
- FRACAS/Taxonomy Run [48495266456](https://github.com/rexyll/RobotServoSystem/actions/runs/48495266456) success：119/119单元测试、18/18合成CLI smoke test、FRACAS/taxonomy/FMEA引用检查通过；56.220专项7/7。
- 首轮矩阵超限测试使用5×5=25而未越过默认上限，已修正为6×5=30并最终通过；稳定性工具逻辑无需修改。
- 安全时序审计Run [48495080957](https://github.com/rexyll/RobotServoSystem/actions/runs/48495080957) success。
- CI仅代表软件行为和synthetic_calculation验证。


## 2026-12-10 Bootstrap复制数敏感性与端点自适应停止（56.221）
- tools/servo_motor_thermal_profile_bootstrap_precision.py：逐B/seed运行56.219 Profile区间；计算相邻B端点偏移、同B不同seed端点差异、多连通分量变化与端点质量。
- 停止门限分开量化：端点参数物理单位偏移/括区宽度；LR单位的Bootstrap临界值分位数Monte Carlo区间宽度。另要求无MC歧义、端点拟合失败/非收敛、搜索边界截断或预算耗尽。
- 只有达到最低复制数且连续多个B阶梯转换均满足条件才提前停止；最大B仍未达标明确输出未达精度目标/复制数敏感。
- 同seed复用嵌套随机前缀，但每个B阶梯会重跑旧Bootstrap拟合而不是缓存续跑。
- 新增9项测试、Schema、synthetic示例、规范、专题报告、来源摘要、流程图和CSV模板；登记SRC-01-1070～1071。
- 数值稳定性门限不是B→∞端点的严格误差界；synthetic验证不代表真实电机验证。


### 56.221 CI验证
- FRACAS/Taxonomy Run [48499096933](https://github.com/rexyll/RobotServoSystem/actions/runs/48499096933) success：128/128单元测试、19/19合成CLI smoke test、FRACAS/taxonomy/FMEA引用检查通过；56.221专项9/9。
- 首轮测试发现配置运行结果缺少run_id/B/seed元数据，已补齐并复验成功；算法统计判据未改变。
- 并行安全时序审计Run [48498962933](https://github.com/rexyll/RobotServoSystem/actions/runs/48498962933) success。
- CI仅代表软件行为和synthetic_calculation验证。


## 2026-12-10 Bootstrap复制拟合缓存与checkpoint续跑（56.222）
- tools/servo_motor_thermal_profile_bootstrap.py新增单null值增量Bootstrap校准器；validation.py按精确null值/派生seed缓存attempt记录；precision.py增加逐B缓存账本、PRNG状态恢复和checkpoint CLI。
- 每个attempt持久化LR或失败状态、非收敛/嵌套异常统计与random.Random内部状态；同一参数点B从20增至40时复用已有20次，只拟合新增加的20次。
- Checkpoint记录case/source/environment指纹、B阶梯、seed、缓存和完整性SHA-256；写入采用同目录临时文件+flush/fsync+os.replace。默认每5个新replicate保存一次。
- 新增8项测试、Schema、规范、专题报告、流程图、CSV模板和SRC-01-1072～1073来源摘要；单文件checkpoint仅支持单写者，Profile网格仍逐B重放。
- CI Run [48501680773](https://github.com/rexyll/RobotServoSystem/actions/runs/48501680773) success：18个模块136/136测试、56.221专项9/9、新增checkpoint专项8/8、21/21合成CLI smoke test通过；包括checkpoint创建和恢复两次端到端CLI测试。
- 软件/合成输入通过不代表真实电机热模型、测量覆盖率、热台架、HIL或实机验证。


## 2026-12-10 Bootstrap缓存效率与checkpoint故障注入（56.223）
- 增加Profile参数点缓存命中率、Bootstrap复制复用率、优化器fit invocation复用率及sweep复用率；缓存空壳不计命中。
- 新增优化器函数实际调用计数和已完成sweep计数，重用的observed fit和Bootstrap attempts对应的工作量单独计为reused。
- 进程中断快照：checkpoint间隔5，在第5次保存、第7次attempt后丢弃内存，恢复时应重做2次、不超过N-1=4次，最后LR序列逐项等于未中断结果。
- 原子写入故障注入：临时文件fsync失败、os.replace失败均须保持旧checkpoint字节不变并清理临时文件。
- attempt记录新增优化器工作量字段，state与checkpoint升级至v2；新增v2 Schema，保留原v1 Schema，不执行隐式迁移。
- 新增6项专项测试，CI计划运行checkpoint专项14/14；同时检查CLI work metrics及checkpoint创建/恢复。

- CI最终复验FRACAS/Taxonomy Run [48503977954](https://github.com/rexyll/RobotServoSystem/actions/runs/48503977954) success：18个模块142/142测试、checkpoint专项14/14、21/21 CLI smoke test通过；v2 Schema与cache metrics断言成功。
- 故障注入恢复：checkpoint每5条保存，在第7条后模拟中断，从第5条恢复，仅重算2条（上界4），恢复LR序列与基线一致；fsync和replace异常均不破坏旧checkpoint。
- 合成案例指标：cache point hit rate 50.00%；replicate reuse rate 47.62%；optimizer fit invocation reuse rate 47.73%；optimizer sweep reuse rate 47.73%；分别复用160条attempt、336次optimizer调用及590个sweep。不可将计数直接解释为固定时间提速。
- 并行Servo safety timing and arbitration audit Run [48503977811](https://github.com/rexyll/RobotServoSystem/actions/runs/48503977811)的test和collector-integration-smoke作业均success。


## 2026-12-10 Bootstrap checkpoint进程互斥（56.224）
- `webpages/servo-thermal-bootstrap-process-lock-sources-2026.md`：Python官方fcntl API与Linux flock(2)锁语义摘要（SRC-01-1074～1075）。
- `specifications/servo-motor-thermal-profile-bootstrap-lock-v1.md`：checkpoint sidecar advisory lock协议、生命周期与不支持边界。
- `schemas/servo-motor-thermal-profile-bootstrap-lock-v1.schema.json`：持锁owner诊断元数据Schema。
- `diagrams/servo-thermal-bootstrap-process-lock.mmd`：从互斥获取到释放的流程图源。
- `templates/servo-thermal-bootstrap-lock-contention-template.csv`：互斥、作用域退出及进程退出恢复验证矩阵。


## 2026-12-10 双CLI checkpoint竞争（56.225）
- diagrams/servo-thermal-bootstrap-dual-cli-contention.mmd：双CLI竞争与胜者恢复流程图。
- templates/servo-thermal-bootstrap-dual-cli-contention-template.csv：owner/competitor进程、锁状态、checkpoint摘要、输出完整性和退出码记录模板。
- 双CLI端到端测试位于tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py；复用SRC-01-1074～1075。


## 2026-12-10 Bootstrap checkpoint路径规范化与别名竞争（56.226）
- tools/servo_motor_thermal_profile_bootstrap_precision.py：规范化路径 helper，并将CLI锁/读/写统一到规范路径。
- tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py：相对/绝对/..路径、文件与父目录符号链接、异常后锁释放及双CLI别名竞争测试。
- specifications/servo-motor-thermal-profile-bootstrap-lock-v1.md：补充路径身份规范与未验证边界。
- term-audits/2026-12-10-servo-thermal-bootstrap-checkpoint-path-alias-review.md：专项设计与证据边界。
- diagrams/servo-thermal-bootstrap-checkpoint-path-alias-governance.mmd、templates/servo-thermal-bootstrap-checkpoint-path-alias-validation-template.csv：流程图源和验收记录模板。
- 56.226 CI最终复验：Run 48510962460，151/151测试、checkpoint专项23/23、21/21 CLI smoke test、49/49工作流步骤全部通过。首次断言问题及修正记录见Taskplan.md与TaskplanRecords/Taskplan-2026-12-10.md。

## 2026-12-10 Bootstrap checkpoint sidecar故障注入与身份校验（56.227）
- tools/servo_motor_thermal_profile_bootstrap_precision.py：sidecar O_NOFOLLOW（支持时）、普通文件校验、fd/path st_dev与st_ino一致性核验。
- tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py：open/flock/fchmod/write/fsync故障注入、权限0600、拒绝symlink sidecar、inode替换和checkpoint/sidecar inode变化测试。
- specifications/servo-motor-thermal-profile-bootstrap-lock-v1.md：补充失败关闭语义、身份检查时点和外部unlink/替换限制。
- term-audits/2026-12-10-servo-thermal-bootstrap-sidecar-failure-review.md：锁获取异常和文件系统身份专项审查。
- diagrams/servo-thermal-bootstrap-sidecar-failure-containment.mmd、templates/servo-thermal-bootstrap-sidecar-failure-validation-template.csv：故障处理流程和验收模板。
- 56.227 CI最终复验：FRACAS/Taxonomy Run 48516831456，158/158单元测试、checkpoint专项30/30、21/21 CLI smoke test、49/49步骤通过；安全时序审计Run 48516831367两个作业均success。

## 2026-12-10 Bootstrap checkpoint CLI输出失败与异常退出恢复（56.228）
- tools/servo_motor_thermal_profile_bootstrap_precision.py：新增 _write_output_atomic，结果文件同目录临时写入、fsync、os.replace和父目录fsync。
- tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py：输出文件fsync/replace/目录fsync故障注入、权限保持、新建0600、CLI输出失败后完成checkpoint重试，以及SIGKILL后恢复与基线结果对比。
- specifications/servo-motor-thermal-profile-bootstrap-lock-v1.md：补充输出持久化语义和SIGKILL恢复边界。
- term-audits/2026-12-10-servo-thermal-bootstrap-cli-output-and-crash-recovery-review.md：输出提交点和崩溃恢复专项分析。
- diagrams/servo-thermal-bootstrap-cli-output-and-crash-recovery.mmd、templates/servo-thermal-bootstrap-cli-failure-and-crash-recovery-template.csv：流程图源和验证模板。
- 56.228最终CI：FRACAS/Taxonomy Run 48522017756，164/164单元测试、checkpoint/CLI专项36/36、21/21 CLI smoke test、49/49步骤通过。

## 2026-12-10 Bootstrap checkpoint输出路径冲突与结果发布恢复（56.229）
- tools/servo_motor_thermal_profile_bootstrap_precision.py：新增checkpoint/sidecar输出路径身份预检，覆盖规范路径、符号链接和硬链接别名。
- tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py：新增路径冲突拒绝与COMPLETED后、结果发布前SIGKILL恢复测试。
- specifications/servo-motor-thermal-profile-bootstrap-lock-v1.md：记录路径冲突保护、结果发布窗口和格式兼容边界。
- 01.01_补充研究_56.229_伺服电机热模型Bootstrap_checkpoint与CLI输出路径冲突及结果发布恢复.md：专项实现与验证记录。
- diagrams/servo-thermal-bootstrap-output-path-conflicts-and-publish-recovery.mmd、templates/servo-thermal-bootstrap-output-path-and-publish-recovery-template.csv：流程图源及验证矩阵。


### 56.229 CI最终复验
- FRACAS/Taxonomy Run 48531827545 success：18模块168/168、checkpoint专项40/40、21/21 CLI smoke test、49/49步骤。
- Servo safety timing audit Run 48531827600 success：两个作业通过。
- tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py：增加stdout BrokenPipe注入、锁释放及完成checkpoint文件输出重试测试。

### 56.229 stdout BrokenPipe扩展验证
- stdout BrokenPipe后锁释放、COMPLETED checkpoint保留，并以文件输出路径恢复；专项41/41通过。
- FRACAS/Taxonomy Run 48532646861：169/169测试、21/21 CLI smoke、49/49步骤；Servo safety timing audit Run 48532647273两个作业均success。

## 2026-12-10 Bootstrap checkpoint硬链接身份约束（56.230）
- tools/servo_motor_thermal_profile_bootstrap_precision.py：新增`_ensure_checkpoint_single_link`，在sidecar创建前、flock后、load/save和原子replace关键点拒绝多硬链接checkpoint。
- tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py：新增静态硬链接拒绝、load/save保护、获取后硬链接故障注入及CLI无副作用验收4项测试。
- specifications/servo-motor-thermal-profile-bootstrap-lock-v1.md：记录单链接约束、检查时机和并发路径篡改边界；checkpoint v2与lock metadata v1不变。
- 新增研究报告`01.01_补充研究_56.230_伺服电机热模型Bootstrap_checkpoint硬链接别名拒绝.md`。
- webpages/servo-thermal-bootstrap-hardlink-checkpoint-sources-2026.md：SRC-01-1076～1077来源摘要；diagrams/servo-thermal-bootstrap-hardlink-checkpoint-guard.mmd：流程图；templates/servo-thermal-bootstrap-hardlink-checkpoint-validation-template.csv：测试矩阵。
- FRACAS/Taxonomy Run [48548942908](https://github.com/rexyll/RobotServoSystem/actions/runs/48548942908) success：18模块173/173；checkpoint/CLI专项45/45；21/21 CLI smoke test；49/49工作流步骤全部通过。
- 新增4项硬链接测试均通过；验证仅覆盖GitHub Linux runner本机POSIX和synthetic_calculation，不代表掉电、NFS/SMB/多主机、bind mount/reflink或真实伺服硬件。
- 独立Servo safety timing audit未由本轮文件路径触发，不将其历史运行结果计入本轮验收。

## 2026-12-10 Bootstrap checkpoint父目录fsync失败与可见提交恢复（56.231）
- tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py：新增真实CLI子进程故障注入；在COMPLETED checkpoint的os.replace之后对父目录fsync注入EIO，验证可见提交、锁释放及重启恢复。
- specifications/servo-motor-thermal-profile-bootstrap-lock-v1.md：区分文件fsync、os.replace可见提交和父目录fsync持久性确认。
- 专题报告：`01.01_补充研究_56.231_伺服电机热模型Bootstrap_checkpoint父目录fsync失败后的可见提交与恢复.md`。
- 来源摘要：webpages/servo-thermal-bootstrap-directory-fsync-sources-2026.md；SRC-01-1078 Linux fsync(2)、SRC-01-1079 Python os.fsync。
- 流程图：diagrams/servo-thermal-bootstrap-directory-fsync-recovery.mmd；验收模板：templates/servo-thermal-bootstrap-directory-fsync-validation-template.csv；专项审查：term-audits/2026-12-10-servo-thermal-checkpoint-directory-fsync-review.md。
- FRACAS/Taxonomy Run [48553098767](https://github.com/rexyll/RobotServoSystem/actions/runs/48553098767) success：18模块174/174、checkpoint/CLI专项46/46、21/21 CLI smoke tests、49/49 workflow steps。



## 2026-12-10 Bootstrap checkpoint跨平台目录fsync回退（56.232）
- tools/servo_motor_thermal_profile_bootstrap_precision.py：新增`_fsync_directory`，可选`O_DIRECTORY`缺失时回退到`O_RDONLY`并通过`fstat`/目录类型验证；目录fsync错误不被忽略。
- tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py：新增2项测试，验证无标志回退确实同步父目录，以及非目录fd被拒绝并关闭；56.231端到端故障测试取消对O_DIRECTORY的要求。
- specifications/servo-motor-thermal-profile-bootstrap-lock-v1.md：记录可选标志、目录描述符校验、显式失败策略及平台/文件系统能力限制。
- 专题报告：`01.01_补充研究_56.232_伺服电机热模型Bootstrap_checkpoint跨平台目录fsync回退与能力边界.md`。
- webpages/servo-thermal-bootstrap-directory-fsync-portability-sources-2026.md：SRC-01-1080～1081（Python官方O_DIRECTORY/os.open、os.fstat/stat.S_ISDIR资料）。
- term-audits/2026-12-10-servo-thermal-checkpoint-directory-fsync-portability-review.md、diagrams/servo-thermal-bootstrap-directory-fsync-portability.mmd、templates/servo-thermal-bootstrap-directory-fsync-portability-validation-template.csv：专项代码审查、流程图源及验证矩阵。
- 代码提交e33d6d7c94c9d4eb8921daa80ec99ba2c7be76bc；Run [48554320893](https://github.com/rexyll/RobotServoSystem/actions/runs/48554320893) success：176/176测试、checkpoint48/48、21/21 smoke、49/49步骤。
- 文档索引Run [48554710240](https://github.com/rexyll/RobotServoSystem/actions/runs/48554710240)亦success，复验以上结果。


## 2026-12-10 Bootstrap checkpoint真实macOS目录fsync验证（56.233）
- .github/workflows/servo-fracas-taxonomy-validation.yml：新增`checkpoint-directory-fsync-macos` job，真实macOS 26 arm64 runner执行平台探测及checkpoint专项测试；Linux全量job不变。
- 专题报告：`01.01_补充研究_56.233_伺服电机热模型Bootstrap_checkpoint真实macOS目录fsync验证.md`。
- webpages/servo-thermal-bootstrap-macos-ci-sources-2026.md：SRC-01-1082 macOS 26.7 fsync(2)设备缓存语义，SRC-01-1083 GitHub-hosted runner labels。
- term-audits/2026-12-10-servo-thermal-checkpoint-macos-ci-review.md、diagrams/servo-thermal-bootstrap-macos-ci-validation.mmd、templates/servo-thermal-bootstrap-macos-ci-validation-template.csv：专项审查、CI拓扑及验收矩阵。
- Run [48555741897](https://github.com/rexyll/RobotServoSystem/actions/runs/48555741897) overall success：macOS 8/8作业步骤、checkpoint 48项中45通过/3项Linux专用skip；Linux 176/176、checkpoint48/48、21/21 CLI smoke、49/49步骤。


## 2026-12-10 Bootstrap checkpoint macOS F_FULLFSYNC持久性等级（56.234）
- tools/servo_motor_thermal_profile_bootstrap_precision.py：新增`os-fsync`默认与macOS专用`macos-fullfsync`策略；后者对checkpoint临时文件及replace后父目录描述符调用F_FULLFSYNC，常量缺失/平台不符/调用失败均显式报错。
- tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py：新增强刷新平台/常量限制、文件/目录fd dispatch、默认模式metadata、历史v2兼容与metadata integrity保护测试。
- schemas/servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json：增加可选`durability_policy`属性，不增加required字段、不改变v2版本。
- .github/workflows/servo-fracas-taxonomy-validation.yml：macOS探测输出F_FULLFSYNC能力，对文件、目录和replace后目录描述符进行真实调用；加入强刷新CLI smoke test。
- 专题报告：`01.01_补充研究_56.234_伺服电机热模型Bootstrap_checkpoint的macOS_F_FULLFSYNC持久性等级.md`。
- 来源摘要：webpages/servo-thermal-bootstrap-fsync-durability-levels-sources-2026.md，登记SRC-01-1084～1086。
- term-audits/2026-12-10-servo-thermal-checkpoint-fsync-durability-levels-review.md、diagrams/servo-thermal-bootstrap-fsync-durability-levels.mmd、templates/servo-thermal-bootstrap-fsync-durability-validation-template.csv。
- Run [48558731218](https://github.com/rexyll/RobotServoSystem/actions/runs/48558731218) success：Linux180/180、checkpoint52/52、21/21 CLI smoke、49/49；macOS52项49通过/3项Linux专用skip、9/9步骤与强刷新CLI smoke成功。


## 2026-12-10 Bootstrap checkpoint F_FULLFSYNC失败恢复与延迟观测（56.235）
- `tools/benchmark_servo_checkpoint_durability.py`：macOS临时卷普通fsync与F_FULLFSYNC文件/目录同步调用延迟观测脚本。
- `webpages/servo-checkpoint-fsync-durability-benchmark-methods-2026.md`：采样范围、计时边界、分位数和外推限制。
- `term-audits/2026-12-10-servo-checkpoint-fullfsync-failure-and-latency-review.md`：replace前/后故障窗口审查与验收清单。
- `diagrams/servo-checkpoint-fsync-failure-and-benchmark-flow.mmd`、`templates/servo-checkpoint-fsync-latency-observation-template.csv`：流程图源与观测台账模板。
- 结果JSON由GitHub Actions artifact归档；文件系统/设备身份不作推断。

- `datasets/servo-checkpoint-durability-benchmark-run-227.json`：Run #227 macOS 26.7.2 arm64 / CPython 3.15.2基准原始JSON，普通fsync与F_FULLFSYNC各100个文件fd/目录fd计时样本；Artifact ID 16414285521。
- 专题报告：`01.01_补充研究_56.235_伺服电机热模型Bootstrap_checkpoint的macOS_F_FULLFSYNC失败恢复与延迟观测.md`；来源登记SRC-01-1087。


## 56.246 checkpoint 顶层随机种子一致性

- 研究报告：`../01.01_补充研究_56.246_Bootstrap_checkpoint随机种子与当前运行定义一致性.md`
- 数据矩阵：`datasets/servo-checkpoint-random-seeds-run-definition-56-246.csv`
- 恢复流程：`diagrams/servo-checkpoint-random-seeds-restore-flow-56-246.mmd`
- 运行时与测试：`tools/servo_motor_thermal_profile_bootstrap_precision.py`、`tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`
- Schema：`schemas/servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json`
- 来源复用：SRC-01-1092。
- 最终CI：FRACAS/Taxonomy Run [#290](https://github.com/rexyll/RobotServoSystem/actions/runs/48728371685)双平台成功；Servo safety audit Run [#510](https://github.com/rexyll/RobotServoSystem/actions/runs/48728465570)两job成功。


## 56.247 checkpoint 计划数组恢复校验

- 研究报告：`../01.01_补充研究_56.247_Bootstrap_checkpoint计划数组Schema约束与恢复前缀校验.md`
- 数据矩阵：`datasets/servo-checkpoint-schedule-prefix-semantics-56-247.csv`
- 恢复流程：`diagrams/servo-checkpoint-schedule-prefix-restore-flow-56-247.mmd`
- 运行时与测试：`tools/servo_motor_thermal_profile_bootstrap_precision.py`、`tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`
- Schema：`schemas/servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json`
- 来源复用：SRC-01-1092。


## 56.248 checkpoint replicate_cache全量校验
- 研究报告：`../01.01_补充研究_56.248_Bootstrap_checkpoint缓存条目全量Schema与运行时语义校验.md`
- 数据矩阵：`datasets/servo-checkpoint-replicate-cache-validation-56-248.csv`
- 恢复流程：`diagrams/servo-checkpoint-replicate-cache-validation-flow-56-248.mmd`
- 来源摘要：`webpages/servo-checkpoint-replicate-cache-sources-2026-12-11.md`
- 运行时与测试：`tools/servo_motor_thermal_profile_bootstrap_precision.py`、`tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`
- Schema：`schemas/servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json`
- 来源登记：SRC-01-1093、SRC-01-1094。
- 最终CI：FRACAS/Taxonomy Run [#286](https://github.com/rexyll/RobotServoSystem/actions/runs/48727069047) 双平台成功；Servo safety audit Run [#504](https://github.com/rexyll/RobotServoSystem/actions/runs/48727147168) 两job成功。


## 56.249 checkpoint完成态元数据
- 研究报告：`../01.01_补充研究_56.249_Bootstrap_checkpoint完成态结果元数据与状态一致性.md`
- 数据矩阵：`datasets/servo-checkpoint-completed-overall-status-56-249.csv`
- 状态流程：`diagrams/servo-checkpoint-completed-overall-status-flow-56-249.mmd`
- 运行时/测试：`tools/servo_motor_thermal_profile_bootstrap_precision.py`、`tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`
- Schema：`schemas/servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json`
- 来源复用：SRC-01-1092。


## 56.250 checkpoint锁sidecar Schema实例验证
- 研究报告：`../01.01_补充研究_56.250_Bootstrap_checkpoint锁sidecar运行时元数据Schema实例一致性验证.md`
- 数据矩阵：`datasets/servo-checkpoint-lock-sidecar-schema-validation-56-250.csv`
- 验证流程：`diagrams/servo-checkpoint-lock-sidecar-schema-validation-flow-56-250.mmd`
- 测试：`tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`
- 运行时：`tools/servo_motor_thermal_profile_bootstrap_precision.py`（本轮未修改）
- Schema：`schemas/servo-motor-thermal-profile-bootstrap-lock-v1.schema.json`（本轮未修改）
- 外部来源：本轮为仓库内部Schema/代码/测试一致性审查，无新增外部来源编号。
- FRACAS/Taxonomy Run [#48730113047](https://github.com/rexyll/RobotServoSystem/actions/runs/48730113047) success：Linux validate与macOS portability两个job均success；Linux checkpoint专项80/80通过，macOS 80项中77项通过、3项Linux SIGSTOP/SIGCONT/SIGKILL专用测试按设计skip。新增sidecar实例/Schema断言和Schema结构断言均通过；macOS原生目录/文件同步探测、故障恢复和4 KiB benchmark成功，artifact [16493053884](https://github.com/rexyll/RobotServoSystem/actions/runs/48730113047/artifacts/16493053884)上传成功。
- Servo safety timing and arbitration audit Run [#48730113108](https://github.com/rexyll/RobotServoSystem/actions/runs/48730113108) success：test job `149797109046`与collector-integration-smoke job `149797109553`均success。


## 56.251 CLI结果原子发布POSIX目录同步回退
- 研究报告：`../01.01_补充研究_56.251_CLI结果原子发布的POSIX父目录fsync回退与失败语义.md`
- 数据矩阵：`datasets/servo-checkpoint-output-directory-fsync-fallback-56-251.csv`
- 流程图：`diagrams/servo-checkpoint-output-directory-fsync-fallback-flow-56-251.mmd`
- 运行时/测试：`tools/servo_motor_thermal_profile_bootstrap_precision.py`、`tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`
- 来源：仓库内部代码与故障注入审查，无新增外部来源。
- FRACAS/Taxonomy Run [#48733096956](https://github.com/rexyll/RobotServoSystem/actions/runs/48733096956) success：Linux validate job `149806873547` checkpoint/CLI专项82/82通过；macOS portability job `149806873196`专项82项中79通过、3项Linux SIGSTOP/SIGCONT/SIGKILL专用测试按设计skip。两项POSIX输出目录fsync fallback测试均通过。
- macOS原生目录fsync、文件/目录F_FULLFSYNC探测、checkpoint故障恢复、opt-in CLI smoke及4 KiB durability benchmark成功；artifact [16495711542](https://github.com/rexyll/RobotServoSystem/actions/runs/48733096956/artifacts/16495711542)上传成功。


## 56.252 CLI结果父目录fsync失败后的恢复闭环
- 研究报告：../01.01_补充研究_56.252_CLI结果父目录fsync失败后的checkpoint恢复闭环.md
- 数据矩阵：datasets/servo-cli-output-directory-fsync-recovery-56-252.csv
- 流程图：diagrams/servo-cli-output-directory-fsync-recovery-56-252.mmd
- 测试：tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py（本轮未修改生产运行时）。
- FRACAS/Taxonomy Run [#48734773007](https://github.com/rexyll/RobotServoSystem/actions/runs/48734773007) success：Linux checkpoint/CLI 83/83；macOS 83项中80通过、3项Linux进程控制专用测试按设计skip。
- macOS benchmark artifact [16496690517](https://github.com/rexyll/RobotServoSystem/actions/runs/48734773007/artifacts/16496690517)。本轮无新增外部来源；不代表实物掉电、HIL或伺服实机验证。


## 56.253 CLI结果父目录打开失败后的恢复闭环
- 研究报告：../01.01_补充研究_56.253_CLI结果父目录打开失败后的checkpoint恢复闭环.md
- 数据矩阵：datasets/servo-cli-output-parent-open-recovery-56-253.csv
- 流程图：diagrams/servo-cli-output-parent-open-recovery-56-253.mmd
- 测试：tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py（本轮未修改生产运行时）。
- FRACAS/Taxonomy Run [#48735871940](https://github.com/rexyll/RobotServoSystem/actions/runs/48735871940) success：Linux 84/84；macOS 81通过/3项Linux专用skip。
- macOS benchmark artifact [16496861013]；本轮无新增外部来源，不代表实物掉电、HIL或伺服实机验证。


## 56.254 CLI结果父目录fstat失败后的恢复闭环
- 研究报告：../01.01_补充研究_56.254_CLI结果父目录fstat失败后的checkpoint恢复闭环.md
- 数据矩阵：datasets/servo-cli-output-parent-fstat-recovery-56-254.csv
- 流程图：diagrams/servo-cli-output-parent-fstat-recovery-56-254.mmd
- 测试：tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py（本轮未修改生产运行时）。
- FRACAS/Taxonomy Run [#48739854297](https://github.com/rexyll/RobotServoSystem/actions/runs/48739854297) success：Linux 85/85；macOS 82通过/3项Linux专用skip。
- macOS benchmark artifact [16497639578]；无新增外部来源；不代表真实文件系统元数据故障、掉电、HIL或伺服实机验证。


## 56.255 CLI结果父目录close边界错误后的恢复闭环
- 研究报告：../01.01_补充研究_56.255_CLI结果父目录close失败后的checkpoint恢复闭环.md
- 数据矩阵：datasets/servo-cli-output-parent-close-recovery-56-255.csv
- 流程图：diagrams/servo-cli-output-parent-close-recovery-56-255.mmd
- 测试：tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py（本轮未修改生产运行时）。
- FRACAS/Taxonomy Run [#48741403277](https://github.com/rexyll/RobotServoSystem/actions/runs/48741403277) success：Linux 86/86；macOS 83通过/3项Linux专用skip。
- macOS benchmark artifact [16498931835]；本轮无新增外部来源；测试模拟close成功后报告EIO，不代表真实close syscall失败、掉电、HIL或伺服实机验证。


## 56.256 完成态checkpoint父目录close边界错误后的恢复闭环
- 研究报告：../01.01_补充研究_56.256_完成态checkpoint父目录close失败后的CLI恢复闭环.md
- 数据矩阵：datasets/servo-cli-completed-checkpoint-parent-close-recovery-56-256.csv
- 流程图：diagrams/servo-cli-completed-checkpoint-parent-close-recovery-56-256.mmd
- 测试：tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py（本轮未修改生产运行时）。
- FRACAS/Taxonomy Run [#48742413701](https://github.com/rexyll/RobotServoSystem/actions/runs/48742413701) success：Linux 87/87；macOS 84通过/3项Linux专用skip。
- macOS benchmark artifact [16499986938]；本轮无新增外部来源；测试模拟close成功后报告EIO，不代表真实close syscall失败、掉电、HIL或伺服实机验证。


## 56.257 IN_PROGRESS checkpoint目录close边界错误后的attempt恢复
- 研究报告：../01.01_补充研究_56.257_IN_PROGRESS_checkpoint进度记录目录close错误后的恢复与attempt复用.md
- 数据矩阵：datasets/servo-cli-in-progress-checkpoint-parent-close-recovery-56-257.csv
- 流程图：diagrams/servo-cli-in-progress-checkpoint-parent-close-recovery-56-257.mmd
- 测试：tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py（本轮未修改生产运行时）。
- FRACAS/Taxonomy Run [#48744545304](https://github.com/rexyll/RobotServoSystem/actions/runs/48744545304) success：Linux 88/88；macOS 85通过/3项Linux专用skip。
- macOS benchmark artifact [16500971333]；本轮无新增外部来源；故障注入不代表真实close syscall失败、掉电、HIL或伺服实机验证。


## 56.258 IN_PROGRESS checkpoint临时文件fsync失败后的attempt恢复
- 研究报告：../01.01_补充研究_56.258_IN_PROGRESS_checkpoint临时文件fsync失败后的attempt保留与恢复闭环.md
- 数据矩阵：datasets/servo-cli-in-progress-checkpoint-file-fsync-recovery-56-258.csv
- 流程图：diagrams/servo-cli-in-progress-checkpoint-file-fsync-recovery-56-258.mmd
- 测试：tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py（本轮未修改生产运行时）。
- FRACAS/Taxonomy Run [#48756897583](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583)：Linux validate job [149886548704](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583/job/149886548704) success，checkpoint/CLI专项89/89通过；macOS portability job [149886549085](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583/job/149886549085) success，专项89项中86项通过、3项Linux专用进程控制测试按设计skip。新增临时文件fsync故障测试两平台均为ok；macOS原生目录同步探测、F_FULLFSYNC smoke和4 KiB benchmark成功，artifact [16508161745](https://github.com/rexyll/RobotServoSystem/actions/runs/48756897583/artifacts/16508161745)已上传。
- EIO在临时文件fsync前由测试注入；不代表真实fsync硬件/文件系统错误或掉电验证。


## 2026-12-11 checkpoint临时文件close边界恢复验证
- `datasets/servo-cli-in-progress-checkpoint-file-close-recovery-56-259.csv`：IN_PROGRESS checkpoint临时文件close边界错误、临时文件清理、异常处理器补写和重启attempt复用验收矩阵。
- `diagrams/servo-cli-in-progress-checkpoint-file-close-recovery-56-259.mmd`：临时文件close边界错误后的CLI恢复流程。
- 研究报告位于章节目录：`01.01_补充研究_56.259_IN_PROGRESS_checkpoint临时文件close边界错误后的attempt保留与恢复闭环.md`。


## 2026-12-11 checkpoint临时文件os.replace失败恢复验证
- `datasets/servo-cli-in-progress-checkpoint-replace-recovery-56-260.csv`：IN_PROGRESS checkpoint临时文件原子替换失败、临时文件清理、异常处理器补写和重启attempt复用验收矩阵。
- `diagrams/servo-cli-in-progress-checkpoint-replace-recovery-56-260.mmd`：临时文件os.replace失败后的CLI恢复流程。
- 研究报告位于章节目录：`01.01_补充研究_56.260_IN_PROGRESS_checkpoint临时文件os.replace失败后的attempt保留与恢复闭环.md`。


## 2026-12-11 checkpoint临时文件清理失败异常链验证
- `datasets/servo-checkpoint-temp-cleanup-failure-56-261.csv`：主同步EIO与临时文件清理EACCES组合故障的异常/文件状态矩阵。
- `diagrams/servo-checkpoint-temp-cleanup-failure-flow-56-261.mmd`：清理失败、异常上下文保留、旧checkpoint保护与残留清理流程。
- 研究报告位于章节目录：`01.01_补充研究_56.261_checkpoint临时文件清理失败时的原始同步异常保留与残留可观测性.md`。
- 测试提交：`ab1b3357bb44183a2219de04dde49a5e014555a7`；跨平台CI待确认。


## 2026-12-11 checkpoint写入期间硬链接别名竞态验证
- `datasets/servo-checkpoint-late-hardlink-race-56-262.csv`：临时文件同步期间出现硬链接别名时，原子保存拒绝、原文件保护与恢复矩阵。
- `diagrams/servo-checkpoint-late-hardlink-race-56-262.mmd`：二次单链接检查拒绝保存及清理流程。
- 研究报告位于章节目录：`01.01_补充研究_56.262_checkpoint临时文件写入期间出现硬链接别名时的原子保存拒绝与清理.md`。
- 测试提交：`c614b396119b41d05a317ce641bbe4693fa002f2`；CI待确认。


## 2026-12-12 checkpoint目标inode替换竞态验证
- datasets/servo-checkpoint-target-inode-replacement-56-263.csv：目标路径inode替换时的拒绝保存与文件保全矩阵。
- diagrams/servo-checkpoint-target-inode-replacement-flow-56-263.mmd：目标身份记录、复核、失败关闭及原子发布流程。
- 研究报告位于章节目录：01.01_补充研究_56.263_checkpoint原子保存期间目标inode替换检测与旧文件保全.md。
- 生产代码提交 ff97822addfc691c9a05c01e204893d3d456a1a8；测试提交 75294c93283ab91976b7e031d85e926328a83de3；CI待确认。
