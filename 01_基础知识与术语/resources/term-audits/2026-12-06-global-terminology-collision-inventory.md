# 全局术语词库首轮碰撞候选与来源缺口盘点（2026-12-06）

## 1. 检查范围与方法

- 输入：`resources/datasets/robot-servo-terminology.csv` 当前 `main` 版本。
- 记录数：1205；字段数：14；ID范围：RBS-TERM-0001～RBS-TERM-1205。
- 自动检查字段：中文首选词、英文首选词、来源ID；本报告只建立人工复核候选，不执行术语合并、删除、改号或自动改写。
- 同名不等于同义：不同技术层级、协议语境、标准版本、测量口径或产品边界可能合法共享名称；必须结合定义、scope、source_id、related_terms和正文上下文判定。

## 2. 盘点摘要

- 中文首选词精确重复组：82 组，涉及 178 条记录。
- 英文首选词精确重复组：71 组（大小写敏感比较）；该数量与中文组交叉，不可相加作为独立问题数。
- 缺少 source_id 的记录：34 条。缺少来源字段是追溯缺口候选，不代表定义必然错误；需判断其是否为明确的项目工程定义、通用常识或遗漏登记。
- ID唯一性、连续性、定义非空和14列结构已在本轮自动检查中通过；本报告不替代定义质量、证据等级或来源内容的语义审查。

## 3. 中文首选词碰撞候选（按ID人工判定）

| 中文首选词 | 术语ID | 英文首选词 | 适用范围 |
|---|---|---|---|
| 安全启动 | RBS-TERM-0225 | Secure Boot | 伺服驱动器、机器人控制器和嵌入式设备 |
| 安全启动 | RBS-TERM-0547 | Secure Boot | 伺服驱动器 MCU、机器人控制器和工业计算平台 |
| 安全转矩关闭 | RBS-TERM-0097 | Safe Torque Off | 功能安全与伺服驱动器安全功能 |
| 安全转矩关闭 | RBS-TERM-0206 | Safe Torque Off | 伺服驱动器安全功能 |
| 被动网络监测 | RBS-TERM-0582 | Passive Network Monitoring | EtherCAT/工业以太网流量基线、异常通信检测和资产发现 |
| 被动网络监测 | RBS-TERM-0640 | Passive Network Monitoring | EtherCAT 及机器人工业网络安全监测 |
| 参考时钟 | RBS-TERM-0957 | Reference clock | 实时Linux、EtherCAT主站与多轴同步 |
| 参考时钟 | RBS-TERM-1036 | Reference Clock | 机器人伺服实时通信、采样和多轴同步 |
| 参数持久化 | RBS-TERM-0279 | Parameter Persistence | 伺服驱动器参数管理和设备维护 |
| 参数持久化 | RBS-TERM-0920 | Parameter persistence | 伺服驱动器与控制器参数管理 |
| 测量不确定度 | RBS-TERM-0119 | Measurement uncertainty | 传感器校准与测量结果报告 |
| 测量不确定度 | RBS-TERM-1203 | Measurement Uncertainty | 计量学 |
| 测试运行标识 | RBS-TERM-0483 | Test Run ID | 伺服电机、驱动器、编码器、关节模组和整机自动化测试 |
| 测试运行标识 | RBS-TERM-0826 | Test Run ID | 自动化测试结果与需求/缺陷追踪 |
| 传播延迟补偿 | RBS-TERM-0958 | Propagation-delay compensation | 实时Linux、EtherCAT主站与多轴同步 |
| 传播延迟补偿 | RBS-TERM-1037 | Propagation Delay Compensation | 机器人伺服实时通信、采样和多轴同步 |
| 伺服驱动器 | RBS-TERM-0016 | Servo drive | 伺服驱动与功率电子 |
| 伺服驱动器 | RBS-TERM-0082 | Servo drive | 伺服系统功率与控制设备 |
| 导纳控制 | RBS-TERM-0027 | Admittance control | 机器人柔顺与交互控制 |
| 导纳控制 | RBS-TERM-0055 | Admittance control | 机器人柔顺控制与物理人机交互 |
| 电角度 | RBS-TERM-0070 | Electrical angle | FOC、换相与转子位置估计 |
| 电角度 | RBS-TERM-0105 | Electrical angle | 永磁电机换相与矢量控制 |
| 电气时间常数 | RBS-TERM-0060 | Electrical time constant | 电机电气动态与电流环带宽估算 |
| 电气时间常数 | RBS-TERM-0934 | Electrical time constant | 电机、传动机构与控制环辨识 |
| 端到端延迟 | RBS-TERM-0296 | End-to-end latency | 机器人伺服命令链、反馈链及通信时序分析 |
| 端到端延迟 | RBS-TERM-1029 | End-to-End Latency | 机器人伺服实时通信、采样和多轴同步 |
| 对象字典 | RBS-TERM-0272 | Object Dictionary | CANopen / EtherCAT CoE 设备数据模型 |
| 对象字典 | RBS-TERM-1006 | Object Dictionary (OD) | CANopen、EtherCAT CoE、PROFINET与CIP数据模型 |
| 发送PDO | RBS-TERM-0972 | TxPDO | EtherCAT主站、从站和实时过程数据 |
| 发送PDO | RBS-TERM-1012 | Transmit PDO (TPDO) | CANopen、EtherCAT CoE、PROFINET与CIP数据模型 |
| 分布式时钟 | RBS-TERM-0148 | Distributed Clocks | EtherCAT 多轴运动控制 |
| 分布式时钟 | RBS-TERM-0285 | Distributed Clocks | EtherCAT 多从站同步与实时过程数据锁存 |
| 分布式时钟 | RBS-TERM-0956 | Distributed Clocks | 实时Linux、EtherCAT主站与多轴同步 |
| 分支覆盖率 | RBS-TERM-0791 | Branch Coverage | 状态机、保护逻辑、协议处理和控制流程测试 |
| 分支覆盖率 | RBS-TERM-0836 | Branch Coverage | 伺服控制决策、保护逻辑和状态判断 |
| 服务数据对象 | RBS-TERM-0273 | Service Data Object | CANopen SDO 与 EtherCAT CoE mailbox 对象访问 |
| 服务数据对象 | RBS-TERM-0976 | Service Data Object, SDO | EtherCAT主站、从站和实时过程数据 |
| 服务数据对象 | RBS-TERM-1010 | Service Data Object (SDO) | CANopen、EtherCAT CoE、PROFINET与CIP数据模型 |
| 告警关联 | RBS-TERM-0521 | Alert Correlation | 多轴伺服系统、设备群监控和 OT 事件管理 |
| 告警关联 | RBS-TERM-0634 | Alert Correlation | 多源伺服设备、工业网络和身份日志关联 |
| 根因分析 | RBS-TERM-0659 | Root Cause Analysis | 伺服控制、工业通信、工程站、供应链和安全事件调查 |
| 根因分析 | RBS-TERM-0785 | Root Cause Analysis | 重复缺陷、现场故障和质量趋势改进 |
| 工作计数器 | RBS-TERM-0282 | Working Counter | EtherCAT 数据报处理与过程数据完整性监控 |
| 工作计数器 | RBS-TERM-0969 | Working Counter, WKC | EtherCAT主站、从站和实时过程数据 |
| 攻击面 | RBS-TERM-0222 | Attack Surface | 伺服设备与机器人 OT 环境 |
| 攻击面 | RBS-TERM-0587 | Attack Surface | 伺服驱动器管理口、工程站、远程维护、USB、固件更新和控制器 API |
| 共因失效 | RBS-TERM-0194 | Common-cause failure | 冗余伺服轴、供电和控制架构 |
| 共因失效 | RBS-TERM-0351 | Common Cause Failure | 多轴伺服、电源、时钟、网络、冷却、EMC 和安全控制冗余分析 |
| 构建来源证明 | RBS-TERM-0513 | Build Provenance | 伺服固件、FPGA 镜像、Bootloader 和发布工具链的供应链追溯 |
| 构建来源证明 | RBS-TERM-0759 | Build Provenance | 机器人控制器软件、驱动器固件、固件升级包和工程软件发布制品 |
| 关节零位偏置 | RBS-TERM-1181 | Joint Zero Offset | 运动学参数 |
| 关节零位偏置 | RBS-TERM-1189 | Joint Zero Offset | 机器人标定 |
| 过程数据对象 | RBS-TERM-0274 | Process Data Object | CANopen PDO 与 EtherCAT CoE 过程数据映射 |
| 过程数据对象 | RBS-TERM-0970 | Process Data Object, PDO | EtherCAT主站、从站和实时过程数据 |
| 过程数据对象 | RBS-TERM-1009 | Process Data Object (PDO) | CANopen、EtherCAT CoE、PROFINET与CIP数据模型 |
| 基于状态的维护 | RBS-TERM-0373 | Condition-Based Maintenance | 伺服系统状态监测与维护触发 |
| 基于状态的维护 | RBS-TERM-0424 | Condition-Based Maintenance | 机器人伺服系统状态监测和维护策略 |
| 加速寿命试验 | RBS-TERM-0381 | Accelerated Life Test | 伺服电机绝缘、功率器件、母线电容、轴承、制动器和减速器寿命评估 |
| 加速寿命试验 | RBS-TERM-0392 | Accelerated Life Testing | 机器人伺服电机、功率器件、编码器、制动器和减速器寿命评估 |
| 健康指标 | RBS-TERM-0170 | Health indicator | 伺服电机、驱动器、减速器和机器人关节状态评估 |
| 健康指标 | RBS-TERM-0418 | Health Indicator | 机器人伺服电机、功率模块、编码器、轴承、减速器和制动器退化监测 |
| 接收PDO | RBS-TERM-0971 | RxPDO | EtherCAT主站、从站和实时过程数据 |
| 接收PDO | RBS-TERM-1011 | Receive PDO (RPDO) | CANopen、EtherCAT CoE、PROFINET与CIP数据模型 |
| 截止时间违约 | RBS-TERM-0295 | Deadline miss | 伺服周期任务实时性验收 |
| 截止时间违约 | RBS-TERM-1124 | Deadline Miss | 实时控制监控 |
| 可辨识性 | RBS-TERM-0929 | Identifiability | 电机、传动机构与控制环辨识 |
| 可辨识性 | RBS-TERM-1191 | Identifiability | 参数估计 |
| 可更换单元 | RBS-TERM-0334 | Replaceable Item | 伺服驱动器、功率模块、控制板、反馈单元、制动器、线缆组件和关节模组 |
| 可更换单元 | RBS-TERM-0437 | Line Replaceable Unit | 伺服驱动器、电机、编码器、制动单元和关节模组模块化维护 |
| 可观测性 | RBS-TERM-0888 | Observability | 机器人伺服控制器与运动服务可观测性 |
| 可观测性 | RBS-TERM-1192 | Observability | 参数估计 |
| 控制字 | RBS-TERM-0093 | Controlword | 驱动器状态机与现场总线控制 |
| 控制字 | RBS-TERM-1056 | Controlword | CiA 402驱动器状态机、使能序列与运行状态语义 |
| 库仑摩擦 | RBS-TERM-0065 | Coulomb friction | 电机与关节摩擦模型 |
| 库仑摩擦 | RBS-TERM-0935 | Coulomb friction | 电机、传动机构与控制环辨识 |
| 命令新鲜度 | RBS-TERM-1079 | Command Freshness | 实时命令数据与网络控制 |
| 命令新鲜度 | RBS-TERM-1094 | Command Freshness | 实时命令数据与网络控制 |
| 配置管理 | RBS-TERM-0673 | Configuration Management | 机器人控制器、伺服驱动器、运动控制软件、工业网络和安全配置 |
| 配置管理 | RBS-TERM-0906 | Configuration management | 伺服驱动器与控制器参数管理 |
| 配置基线 | RBS-TERM-0370 | Configuration Baseline | 伺服系统可靠性分层、版本比较和模型校准 |
| 配置基线 | RBS-TERM-0655 | Configuration Baseline | 伺服电机/驱动器参数、控制器工程、EtherCAT 拓扑和安全配置 |
| 配置基线 | RBS-TERM-0675 | Configuration Baseline | 机器人控制器、驱动器、关节实例、EtherCAT 主站及安全控制系统 |
| 配置快照 | RBS-TERM-0395 | Configuration Snapshot | 机器人伺服系统可靠性试验配置管理 |
| 配置快照 | RBS-TERM-0484 | Configuration Snapshot | 生产一致性、测试复现、变更影响分析和质量放行 |
| 配置漂移 | RBS-TERM-0668 | Configuration Drift | 驱动器参数、控制器工程、EtherCAT 拓扑、固件版本和安全配置 |
| 配置漂移 | RBS-TERM-0914 | Configuration drift | 伺服驱动器与控制器参数管理 |
| 配置项 | RBS-TERM-0494 | Configuration Item | 机器人伺服系统研发、制造、测试、发布和维护配置管理 |
| 配置项 | RBS-TERM-0674 | Configuration Item | 控制器、驱动器、固件、工程文件、ESI/ENI、轴参数和安全配置 |
| 启动参数列表 | RBS-TERM-0278 | Startup List | EtherCAT CoE 主站启动配置 |
| 启动参数列表 | RBS-TERM-0921 | Startup parameter list | 伺服驱动器与控制器参数管理 |
| 区域 | RBS-TERM-0217 | Zone | IACS 分区风险评估 |
| 区域 | RBS-TERM-0571 | Zone | 机器人伺服系统的企业IT、工业DMZ、工程维护、实时控制、驱动现场和安全相关网络分区 |
| 驱动器运行模式 | RBS-TERM-0087 | Drive mode of operation | 驱动器控制模式与对象字典 |
| 驱动器运行模式 | RBS-TERM-0271 | Drive Operation Mode | 伺服驱动器接口、对象字典和运动控制架构 |
| 任务剖面 | RBS-TERM-0193 | Mission profile | 机器人伺服寿命设计与验证 |
| 任务剖面 | RBS-TERM-0363 | Mission Profile | 机器人伺服可靠性预测、寿命试验和应力换算 |
| 任务剖面 | RBS-TERM-0412 | Mission Profile | 机器人伺服系统现场可靠性、寿命试验和任务成功率分析 |
| 软件物料清单 | RBS-TERM-0512 | Software Bill of Materials | 伺服固件、Bootloader、RTOS、通信栈、配置工具和上位机软件 |
| 软件物料清单 | RBS-TERM-0599 | Software Bill of Materials | 机器人控制器软件、工程工具、驱动器固件配套工具和第三方库 |
| 软件物料清单 | RBS-TERM-0609 | Software Bill of Materials | 机器人控制器软件、工程工具、驱动固件配套组件和第三方库 |
| 软件物料清单 | RBS-TERM-0683 | Software Bill of Materials | 机器人控制器软件、工程站软件、嵌入式软件和依赖库 |
| 删失数据 | RBS-TERM-0192 | Censored data | 可靠性试验和现场寿命统计 |
| 删失数据 | RBS-TERM-0408 | Censored Data | 机器人伺服系统寿命试验、现场可靠性数据和维修数据分析 |
| 设定值 | RBS-TERM-0020 | Setpoint | 控制系统信号与接口 |
| 设定值 | RBS-TERM-0091 | Setpoint | 伺服命令链与闭环控制 |
| 剩余风险 | RBS-TERM-0598 | Residual Risk | 机器人伺服网络分区、工程站加固和远程维护控制实施后的风险 |
| 剩余风险 | RBS-TERM-0713 | Residual Risk | 伺服设备漏洞、遗留固件、远程访问和停止支持资产 |
| 剩余使用寿命 | RBS-TERM-0171 | Remaining useful life | 伺服部件退化预后和维护计划 |
| 剩余使用寿命 | RBS-TERM-0376 | Remaining Useful Life | 轴承、制动器、电容、风扇、减速器及伺服模块寿命预测 |
| 剩余使用寿命 | RBS-TERM-0420 | Remaining Useful Life | 机器人伺服电机、驱动器、制动器、轴承、减速器和关节模组预测性维护 |
| 事件遏制 | RBS-TERM-0524 | Incident Containment | 伺服设备、机器人控制网络、远程服务和固件发布 |
| 事件遏制 | RBS-TERM-0641 | Incident Containment | 伺服控制器、工程站、远程维护及 OT 网络事件响应 |
| 释放抖动 | RBS-TERM-0292 | Release jitter | 实时调度与周期控制任务时间分析 |
| 释放抖动 | RBS-TERM-1027 | Release Jitter | 机器人伺服实时通信、采样和多轴同步 |
| 释放抖动 | RBS-TERM-1112 | Release Jitter | 实时任务调度 |
| 数据年龄 | RBS-TERM-1042 | Age of Information | 机器人伺服实时通信、采样和多轴同步 |
| 数据年龄 | RBS-TERM-1095 | Data Age | 实时系统可观测性 |
| 数据新鲜度 | RBS-TERM-0628 | Data Freshness | 伺服设备版本、SBOM、资产清单和漏洞状态数据管理 |
| 数据新鲜度 | RBS-TERM-1025 | Data Freshness | CANopen、EtherCAT CoE、PROFINET与CIP数据模型 |
| 数据新鲜度 | RBS-TERM-1165 | Data Freshness | 数据质量 |
| 停止安全支持 | RBS-TERM-0540 | End of Security Support | 伺服驱动器、控制器、固件分支和机器人软件产品生命周期 |
| 停止安全支持 | RBS-TERM-0709 | End of Security Support | 已停止安全更新的伺服驱动器固件、控制器系统软件和工程工具 |
| 通道 | RBS-TERM-0218 | Conduit | IACS 区域间数据流 |
| 通道 | RBS-TERM-0572 | Conduit | 机器人控制器管理接口、工业DMZ、工程站和设备管理区之间的数据流 |
| 通用漏洞评分系统 | RBS-TERM-0531 | Common Vulnerability Scoring System | 伺服驱动器、机器人控制器、固件和产品软件漏洞严重性沟通 |
| 通用漏洞评分系统 | RBS-TERM-0605 | Common Vulnerability Scoring System | 伺服产品漏洞严重性、威胁状态和环境指标记录 |
| 通用弱点枚举 | RBS-TERM-0530 | Common Weakness Enumeration | 伺服固件、Bootloader、协议栈、上位机和云端服务安全缺陷分类 |
| 通用弱点枚举 | RBS-TERM-0603 | Common Weakness Enumeration | 伺服固件、控制软件、通信协议栈和更新机制的根因分类 |
| 同步管理器 | RBS-TERM-0283 | SyncManager | EtherCAT mailbox 与过程数据缓冲管理 |
| 同步管理器 | RBS-TERM-0973 | SyncManager, SM | EtherCAT主站、从站和实时过程数据 |
| 网络安全事件 | RBS-TERM-0522 | Cybersecurity Event | 伺服驱动器、机器人控制器、工程站、远程维护和 OT 网络 |
| 网络安全事件 | RBS-TERM-0631 | Cybersecurity Incident | 机器人伺服系统安全运营和事件响应 |
| 危险率 | RBS-TERM-0190 | Hazard rate | 寿命分布与可靠性建模 |
| 危险率 | RBS-TERM-0357 | Hazard Rate | 不可修复对象寿命分布和可靠度建模 |
| 线程化中断 | RBS-TERM-0962 | Threaded interrupt | 实时Linux、EtherCAT主站与多轴同步 |
| 线程化中断 | RBS-TERM-1129 | Threaded Interrupt | Linux PREEMPT_RT |
| 陷波滤波器 | RBS-TERM-0157 | Notch filter | 机械共振抑制与伺服反馈整形 |
| 陷波滤波器 | RBS-TERM-0941 | Notch filter | 电机、传动机构与控制环辨识 |
| 响应时间 | RBS-TERM-0294 | Response time | 实时调度、控制周期和 deadline 分析 |
| 响应时间 | RBS-TERM-0950 | Response time | 实时Linux、EtherCAT主站与多轴同步 |
| 协调漏洞披露 | RBS-TERM-0528 | Coordinated Vulnerability Disclosure | 伺服驱动器、固件、控制器和第三方组件漏洞披露 |
| 协调漏洞披露 | RBS-TERM-0615 | Coordinated Vulnerability Disclosure | 机器人伺服产品制造商 PSIRT、集成商与安全研究人员协作 |
| 已知被利用漏洞目录 | RBS-TERM-0534 | Known Exploited Vulnerabilities Catalog | 伺服产品依赖组件、固件、控制器和 IT/OT 暴露面漏洞情报 |
| 已知被利用漏洞目录 | RBS-TERM-0608 | Known Exploited Vulnerabilities Catalog | 机器人伺服相关工业控制产品、控制器和依赖组件的漏洞优先级输入 |
| 优先级反转 | RBS-TERM-0963 | Priority inversion | 实时Linux、EtherCAT主站与多轴同步 |
| 优先级反转 | RBS-TERM-1120 | Priority Inversion | 实时并发与资源管理 |
| 预测性维护 | RBS-TERM-0172 | Predictive maintenance | 机器人伺服系统运维 |
| 预测性维护 | RBS-TERM-0374 | Predictive Maintenance | 伺服系统健康预测、寿命估计和维护资源规划 |
| 预测性维护 | RBS-TERM-0425 | Predictive Maintenance | 机器人伺服系统部件、轴组、整机及车队维护决策 |
| 预防性维护 | RBS-TERM-0372 | Preventive Maintenance | 伺服驱动器、电机、制动器、冷却、传动及线缆维护 |
| 预防性维护 | RBS-TERM-0423 | Preventive Maintenance | 机器人伺服电机、驱动器、制动器、传动和整机维护策略 |
| 粘性摩擦 | RBS-TERM-0064 | Viscous friction | 电机与传动机械损耗模型 |
| 粘性摩擦 | RBS-TERM-0936 | Viscous friction | 电机、传动机构与控制环辨识 |
| 周期抖动 | RBS-TERM-0149 | Cycle jitter | 伺服控制周期、采样和网络同步 |
| 周期抖动 | RBS-TERM-0260 | Cycle Jitter | 实时控制任务、现场总线周期和驱动器采样事件 |
| 周期抖动 | RBS-TERM-0948 | Period jitter | 实时Linux、EtherCAT主站与多轴同步 |
| 周期抖动 | RBS-TERM-1026 | Cycle Jitter | 机器人伺服实时通信、采样和多轴同步 |
| 转矩常数 | RBS-TERM-0056 | Torque constant | 永磁电机电磁参数与转矩估算 |
| 转矩常数 | RBS-TERM-0932 | Torque constant | 电机、传动机构与控制环辨识 |
| 状态监测 | RBS-TERM-0168 | Condition monitoring | 伺服系统及机器人设备健康监测 |
| 状态监测 | RBS-TERM-0417 | Condition Monitoring | 机器人伺服电机、驱动器、关节模组、传动与整机状态监测 |
| 状态字 | RBS-TERM-0094 | Statusword | 驱动器状态监测与诊断 |
| 状态字 | RBS-TERM-1057 | Statusword | CiA 402驱动器状态机、使能序列与运行状态语义 |
| 最坏情况执行时间 | RBS-TERM-0300 | Worst-case execution time | 实时系统可调度性分析与执行时间预算 |
| 最坏情况执行时间 | RBS-TERM-1106 | Worst-Case Execution Time | 实时系统任务分析 |
| 最坏执行时间 | RBS-TERM-0885 | Worst-case execution time (WCET) | C/C++伺服软件调试与性能剖析 |
| 最坏执行时间 | RBS-TERM-0951 | Worst-case execution time | 实时Linux、EtherCAT主站与多轴同步 |
| CPU隔离 | RBS-TERM-1033 | CPU Isolation | 机器人伺服实时通信、采样和多轴同步 |
| CPU隔离 | RBS-TERM-1127 | CPU Isolation | Linux实时部署 |
| CPU亲和性 | RBS-TERM-0964 | CPU affinity | 实时Linux、EtherCAT主站与多轴同步 |
| CPU亲和性 | RBS-TERM-1032 | CPU Affinity | 机器人伺服实时通信、采样和多轴同步 |
| CPU亲和性 | RBS-TERM-1126 | CPU Affinity | Linux线程调度 |
| PREEMPT_RT | RBS-TERM-0961 | PREEMPT_RT | 实时Linux、EtherCAT主站与多轴同步 |
| PREEMPT_RT | RBS-TERM-1031 | PREEMPT_RT | 机器人伺服实时通信、采样和多轴同步 |
| SYNC0 | RBS-TERM-0959 | SYNC0 | 实时Linux、EtherCAT主站与多轴同步 |
| SYNC0 | RBS-TERM-1039 | SYNC0 | 机器人伺服实时通信、采样和多轴同步 |
| SYNC1 | RBS-TERM-0960 | SYNC1 | 实时Linux、EtherCAT主站与多轴同步 |
| SYNC1 | RBS-TERM-1040 | SYNC1 | 机器人伺服实时通信、采样和多轴同步 |

## 4. 缺少来源ID的记录

| 术语ID | 中文首选词 | 英文首选词 | 适用范围 | 证据等级 | 当前状态 |
|---|---|---|---|---|---|
| RBS-TERM-1148 | 冷启动 | Cold Start | 启动类型 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1149 | 热启动 | Warm Start | 启动类型 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1150 | 恢复启动 | Recovery Startup | 故障恢复 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1152 | 就绪判定 | Readiness Determination | 生命周期状态 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1153 | 进程就绪 | Process Ready | 就绪分级 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1155 | 反馈就绪 | Feedback Ready | 就绪分级 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1156 | 驱动器就绪 | Drive Ready | 就绪分级 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1157 | 轴就绪 | Axis Ready | 就绪分级 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1158 | 运动就绪 | Motion Ready | 就绪分级 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1159 | 首个有效控制周期 | First Valid Control Cycle | 控制循环启动 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1160 | 启动超时预算 | Startup Timeout Budget | 生命周期时序 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1161 | 输出初值策略 | Output Initialization Policy | 命令输出 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1163 | 受控停机 | Controlled Shutdown | 停机管理 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1164 | 部分轴就绪 | Partial-Axis Readiness | 多轴生命周期 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1165 | 数据新鲜度 | Data Freshness | 数据质量 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1167 | 机械参考点 | Mechanical Reference Point | 位置参考建立 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1172 | 原点开关 | Home Switch | 回零传感器 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1174 | 单圈绝对编码器 | Single-turn Absolute Encoder | 编码器类型 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1175 | 多圈绝对编码器 | Multi-turn Absolute Encoder | 编码器类型 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1180 | 机器坐标零点 | Machine Zero | 坐标系 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1181 | 关节零位偏置 | Joint Zero Offset | 运动学参数 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1182 | 多圈位置展开 | Multi-turn Position Unwrapping | 位置处理 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1183 | 回零重复性 | Homing Repeatability | 位置性能 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1191 | 可辨识性 | Identifiability | 参数估计 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1192 | 可观测性 | Observability | 参数估计 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1193 | 标定构型 | Calibration Configuration | 机器人标定 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1196 | 标定残差 | Calibration Residual | 误差分析 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1197 | 加权最小二乘 | Weighted Least Squares | 参数估计 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1198 | 鲁棒损失函数 | Robust Loss Function | 参数估计 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1199 | 参数协方差 | Parameter Covariance | 误差分析 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1200 | 工具中心点标定 | Tool Center Point Calibration | 坐标标定 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1201 | 基座坐标标定 | Base Frame Calibration | 坐标标定 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1204 | 标定数据集 | Calibration Dataset | 数据管理 | E2 | 已合并（待交叉审查） |
| RBS-TERM-1205 | 独立验证集 | Independent Validation Set | 验证与验收 | E2 | 已合并（待交叉审查） |

## 5. 处理规则与下一步

1. 对每组碰撞先比较定义、scope、source_id/source_clause/source_version、evidence_level、related_terms及正文出现位置。
2. 分类为：A 同义重复（建议保留一个首选条目并将其余ID转为别名/关联，须保留历史ID映射）；B 近义但边界不同（保留多个条目并明确差异）；C 同名异义（保留并补充限定词/范围）；D 证据不足（标记待核验）。
3. 对缺少source_id的条目逐条判定是否应补充可核验来源；若为项目工程约定，明确标注E0及定义责任边界，不得为填字段虚构来源。
4. 本报告未修改CSV和正文，也未将82组碰撞候选认定为82个重复错误；所有合并/改名/删除操作须经过逐条语义复核。
5. 下一轮从跨章节复用频率高且存在明显重复录入迹象的术语组开始，优先核验周期抖动、分布式时钟、CPU亲和性、PDO/SDO、伺服驱动器、设定值、状态字/控制字等候选。


## 6. 后续状态更新（2026-12-06，SBOM组治理后）

- 本报告第2节的82组中文、71组英文重复候选是首次盘点时的历史快照，不代表当前全部为待处理状态。
- 已完成“软件物料清单”组的人工复核与映射：RBS-TERM-0512保留为唯一首选条目；RBS-TERM-0599、0609、0683保留旧ID并标记“历史映射（非首选条目）”，映射至0512。未删除记录、未重新编号。
- 新增历史ID台账：`resources/datasets/terminology-id-mapping.csv`；专项复核及实施结果：`resources/term-audits/2026-12-06-sbom-collision-semantic-review.md`。
- 以当前CSV重新统计时，将状态包含“历史映射”的3条记录排除，并对首选词去除首尾空格后精确比较：活动记录1202条；中文首选词重复组81组；英文首选词重复组70组（大小写敏感）。相较初始盘点分别减少1组，变化来自SBOM组归并到历史映射状态；其余候选仍须人工审查。
- 全局CSV仍为1205条记录、14列、ID连续且唯一。该后续统计不应覆盖本报告第2节的首次盘点快照。

## 7. 后续状态更新（2026-12-06，分布式时钟组治理后）

- 已完成“分布式时钟”组人工复核与映射：RBS-TERM-0148保留为唯一活动主条目；RBS-TERM-0285、0956保留旧ID并标记“历史映射（非首选条目）”，映射至0148。
- 0148定义扩展了ESC本地DC时钟、参考时钟、时钟偏移、传播延迟补偿、漂移校正和SYNC0/SYNC1事件，并明确DC不自动保证主站任务截止期、PDO到达窗口、驱动器内部ADC/控制/PWM相位或机械响应。
- 0285原ETG.2200/IgH来源并入0148的实现层依据；0956中SRC-01-0460/0461作为DC直接依据并入0148，SRC-01-0458/0459/0462/0463仅保留为Linux实时调度、定时器和唤醒延迟背景。来源登记未删除。
- 已更新SRC-01-0156的ETG.2200 V3.2.3版本状态：官方目录标记Release，发布日期2026-03-06；SRC-01-0169的V3.2.2保留为历史版本。
- 新增/更新专项报告：`resources/term-audits/2026-12-06-distributed-clocks-collision-semantic-review.md`；历史ID映射写入`resources/datasets/terminology-id-mapping.csv`。
- 累计历史映射记录5条（SBOM 3条 + 分布式时钟2条）。全局CSV仍1205条、14列；排除历史映射后活动记录1200条，中文首选词重复组80组、英文首选词重复组69组（大小写敏感）。这些活动重复候选仍需逐组语义审查。
- 本轮处置不涉及RBS-TERM-0261“分布式时钟同步”及RBS-TERM-0957/1036“参考时钟”；它们与DC系统有关联但语义层级不同，留待单独复核。

## 8. 后续状态更新（2026-12-06，参考时钟/同步过程组治理后）

- 完成RBS-TERM-0957/1036“参考时钟”碰撞组复核：0957保留为唯一活动主条目；1036保留历史ID并映射至0957。主定义明确其为EtherCAT DC域中被选定的单个参考DC时钟，通常由拓扑中首个DC-capable SubDevice担任；具体选举仍需按主站设置、外部同步和设备能力确认。
- RBS-TERM-0261“分布式时钟同步”保留为独立过程术语，英文名调整为Distributed Clock Synchronization，定义聚焦传播延迟测量、时钟偏移补偿和运行期漂移补偿；不与0148“分布式时钟”体系或0957参考时钟实体合并。
- 0148/0957/0261已建立关联关系；0957的重复旧ID 1036已从所有related_terms引用中清除。历史ID台账新增1036 → 0957，累计6条。
- 新增专项报告：`resources/term-audits/2026-12-06-reference-clock-and-dc-synchronization-semantic-review.md`；新增本地资料摘要：`resources/webpages/ethercat-reference-clock-selection-and-dc-sync-process.md`；更新SRC-01-0489对参考时钟选举和主站/UTC时间域区别的摘要。
- 当前CSV仍1205条、14列、ID唯一连续；排除6条历史映射后活动记录1199条；活动中文首选词重复组79组、英文首选词重复组69组（大小写敏感）。source_id引用缺失0，related_terms引用缺失0。首次盘点的历史快照不覆盖。
- 活动碰撞组后续优先复核“参考时钟/分布式时钟同步”之外剩余组；01.01仍未验收，不进入01.02。

## 9. 后续状态更新（2026-12-06，伺服驱动器组治理后）

- 完成“伺服驱动器”重复组RBS-TERM-0016/0082的语义复核。0016保留为唯一活动主条目；0082保留历史ID并映射到0016。
- 0016定义被限定为伺服电机/执行器的产品/设备层电力驱动设备；控制环、反馈、通信、监测、保护及安全功能的集成程度均按型号/配置确认。Servo amplifier作为弱别名保留，SERVOPACK仅为Yaskawa产品命名，Servo controller不作为同义词。
- IEC 61800-2:2021和IEC 61800-5-1:2022（含2025-12 COR2）用于AC PDS及BDM/CDM/PDS模块系统边界比较，不作为Servo drive直接规范定义。新增来源SRC-01-0541及本地资料摘要。
- 0082的TI参考设计/Yaskawa手册来源和其引用的直流母线、三相逆变桥臂、栅极驱动器、预充电回路关联均迁移到0016；原ID和原定义/范围/来源元数据保留。
- 新增报告：`resources/term-audits/2026-12-06-servo-drive-collision-semantic-review.md`；历史ID台账累计7条。
- 当前CSV仍1205条、14列、ID唯一连续；排除7条历史映射后活动记录1198条；活动中文首选词重复组78组、英文首选词重复组68组（大小写敏感）；source_id和related_terms无无效引用。
- 首轮碰撞清单82/71组仍作为历史快照保留，不覆盖；活动重复组计数随后续各组治理继续更新。


## 10. 后续状态更新（2026-12-06，驱动器运行模式组治理后）

- 完成RBS-TERM-0087/0271“驱动器运行模式”重复记录复核：0087保留为唯一活动主条目，0271保留历史ID并映射至0087。两条定义均指向CiA 402运行模式及0x6060/0x6061接口，没有形成不同控制层级。
- 主条目0087补充模式请求对象0x6060、当前模式显示对象0x6061及其与0x6040/0x6041驱动状态机对象的区别；说明运行模式不规定内部位置/速度/电流环部署，也不构成性能保证。
- 0270“运行模式显示”继续独立保留；0088/0089模式类别和0263～0269具体PP/PV/PT/IP/CSP/CSV/CST模式继续独立保留。具体模式词条统一增加到0087的关联；0271原入向引用重定向至0087。
- 新增来源SRC-01-0542（TI AM263PX Industrial Communications SDK 2026 CiA 402示例）及本地摘要；该示例将常见模式列作建议支持项，不应解释为所有设备必须实现全部模式。专项报告：`resources/term-audits/2026-12-06-drive-mode-of-operation-collision-semantic-review.md`。
- 历史ID映射台账累计8条。CSV仍1205条/14列、ID唯一连续；排除历史映射后活动记录1197条，中文首选词重复组77组，英文首选词重复组68组（英文大小写敏感）；source_id与related_terms目标均无缺失。
- 01.01正文56.24补充0x6060/0x6061与0x6040/0x6041对象语义、CiA 402 FSA和EtherCAT ESM边界说明；56.92.18原有模式/使能状态正交说明保持一致。
- 本轮研究游标仍为56.101，01.01未验收，不进入01.02。


## 11. 后续状态更新（2026-12-06，释放抖动组治理后）

- 完成RBS-TERM-0292/1027/1112碰撞组人工复核。1112保留为唯一活动“任务释放抖动 / Task release jitter”主条目，定义job实际release/READY时刻相对预期release时刻的偏差；1027保留历史ID并映射至1112。
- 0292与释放抖动不完全同义：其原定义以预期释放时刻到线程首次实际运行时刻为测点，包含job实际release偏差及READY后的调度等待。故保留0292为独立条目并改名“计划释放至首次执行延迟 / Scheduled-release-to-first-run latency”，定义L_k=s_k−e_k；只有同时测量READY时刻a_k才可拆分两部分。
- 来源边界：SRC-01-0548（Lin et al., arXiv:2409.09061v1）支撑expected/actual job release偏差及最大界限；SRC-01-0547（ABB/CODESYS）给出其运行时监控采用的延迟峰峰值L_max−L_min统计口径。SRC-01-0504/0505及0178/0180/0182属于操作系统定时器/IRQ/线程唤醒和调度诊断方法；SRC-01-0486～0492保留为1027历史来源及网络同步背景，不直接定义job release jitter。
- 未发现其他词条通过related_terms引用1027，无需入向引用迁移；已为0292、1112及0260建立交叉关系。
- 新增专项报告：`resources/term-audits/2026-12-06-release-jitter-collision-semantic-review.md`；资料摘要：`resources/webpages/task-release-jitter-and-release-to-run-latency.md`；ID映射台账新增1027 → 1112。
- 初始碰撞快照82组中文/71组英文保持不变；当前活动首选词重复组统计（去除首尾空格，英文大小写敏感）：中文75组、英文66组。
- 01.01研究游标仍为56.101，01.01未验收，不进入01.02。


## 12. 后续状态更新（2026-12-06，CPU亲和性组治理后）

- 完成RBS-TERM-0964/1032/1126 CPU affinity碰撞组审查。0964保留为唯一活动任务/线程CPU affinity主条目；1032、1126保留历史ID并映射到0964。
- 1032原定义把线程和硬件中断的可运行CPU集合合并；线程部分归入CPU affinity，IRQ部分明确分流到独立的RBS-TERM-1136 IRQ affinity。补充Linux官方sched_setaffinity(2)及SMP IRQ affinity来源，避免将中断投递掩码误写为任务线程亲和性。
- 0964的定义补充线程级mask、online CPU和cpuset/cgroup有效集合约束，并明确亲和性不等于CPU独占或CPU isolation。1127 CPU isolation、1131 scheduler-domain isolation、1132 CPU partition/cpuset、1128 housekeeping CPU均继续独立。
- 新增专项报告：resources/term-audits/2026-12-06-cpu-affinity-collision-semantic-review.md；资料摘要：resources/webpages/linux-thread-cpu-affinity-vs-irq-affinity-cpu-isolation.md；历史映射台账追加1032→0964、1126→0964。
- 本轮未对目标实时控制器做CPU/IRQ绑定或隔离A/B测试；本轮属于文档定义及来源核验。
- 当前活动首选词重复组统计（去除首尾空格，英文大小写敏感）：中文74组、英文65组。
- 01.01研究游标仍为56.101，01.01未验收，不进入01.02。

## 13. 后续状态更新（2026-12-06，CPU Isolation组治理后）

- 完成RBS-TERM-1033/1127“CPU隔离 / CPU Isolation”语义碰撞审查。1127保留为唯一活动主条目并扩展为Linux多层系统级干扰治理定义；1033保留原始ID、定义、scope和来源记录，标记历史映射并映射至1127。
- 1033原定义侧重将CPU移出普通调度负载，其描述与RBS-TERM-1131“隔离调度域”这一窄概念重叠；1131继续独立保留，不与CPU Isolation总概念合并。1128 Housekeeping CPU、1132 CPU Partition、1136 IRQ affinity及0964 CPU affinity同样保持独立。
- 逐项复核1033的SRC-01-0486～0492：这些来源分别涉及EtherCAT DC、ETG实施指南、IgH API、Beckhoff DC、PREEMPT_RT和PROFINET IRT等通信同步/调度背景，不直接定义CPU isolation；旧来源保留历史追溯，不迁移为1127直接证据。
- 更新SRC-01-0509至Linux Kernel当前CPU Isolation官方文档；新增SRC-01-0551（cgroup v2 cpuset isolated partition/effective CPU集合）和SRC-01-0552（Housekeeping CPU/内核工作迁移）。SRC-01-0550仅作为IRQ affinity子机制依据。
- 新增专项报告`resources/term-audits/2026-12-06-cpu-isolation-collision-semantic-review.md`及扩充资料摘要`resources/webpages/linux-cpu-isolation-cpuset.md`。
- 当前CSV仍为1,205条记录、14列、ID唯一连续；历史映射累计14条，活动记录1,191条；活动首选词重复组（中文去首尾空格、英文大小写敏感）为中文73组、英文64组。source_id及related_terms目标无缺失。
- 未发现其他术语对1033的入向related_terms引用。未执行真实伺服控制器/机器人/HIL CPU隔离或IRQ迁移测试；01.01研究游标56.101保持不变，不进入01.02。

## 14. 后续状态更新（2026-12-06，PDO/SDO/SyncManager组治理后）

- 完成8组重复术语治理：RBS-TERM-1006→0272（Object Dictionary）；0970/1009→0274（PDO）；1011→0971（RxPDO）；1012→0972（TxPDO）；0976/1010→0273（SDO）；0973→0283（SyncManager）；0974→0284（FMMU）；1018→0975（CoE）。共新增10条历史ID映射。
- 1006原scope把CIP与PROFINET也归入CANopen/CoE Object Dictionary，已在0272主条目中明确边界：CIP Class/Instance/Attribute及PROFINET Record Data须分别建模。
- 明确保留PDO Mapping 0275、PDO Assignment 0276、PDO通信参数1013、PDO映射参数1014、SDO expedited/segmented/block 1015～1017、Mailbox Communication 0982和Domain Process Image 1019；它们相关但不是同义重复。
- 术语正文已区分CANopen CC PDO/SDO与EtherCAT CoE的对象映射、Mailbox和实际过程数据通道；区分Rx/Tx从站方向、SM与FMMU作用，并增加IgH 1.6 PDO API与普通SDO配置的使用边界。
- 新增来源SRC-01-0553（CiA PDO protocol）、0554（CiA SDO protocol）、0555（Beckhoff Process Data/SM文档），并细化SRC-01-0481；相关摘要和专项报告存放于本章resources。
- CSV仍为1,205条/14列且ID唯一连续；历史映射累计24条、活动记录1,181条；活动首选词重复组中文67组、英文64组（英文大小写敏感）；source_id和related_terms无缺失。
- 本轮未对真实驱动器进行PDO动态映射、SDO压力测试或PDO同步锁存HIL/实机测试；01.01研究游标56.101保持不变，不进入01.02。

## 15. 后续状态更新（2026-12-06，Controlword / Statusword组治理后）

- 完成RBS-TERM-0093/1056“控制字 / Controlword”及0094/1057“状态字 / Statusword”两组语义复核。0093、0094分别保留为唯一活动主条目；1056→0093、1057→0094保留旧ID并标记历史映射。
- 两对重复项均属同一CiA 402对象语义：0x6040由主站写入，作为PDS FSA状态转换/控制请求；0x6041由驱动器回报当前FSA状态及附加标志。Controlword和Statusword彼此为互补而非同义概念。
- 明确FSA、EtherCAT ESM、CiA 402运行模式0x6060/0x6061和位置/速度/转矩实际值对象边界。控制字写入不保证状态转换；应读取状态字确认。Quick stop不等同STO或急停。
- TI AM263PX SDK 2026与Beckhoff AX8xxx/EL72x1产品资料显示0x6040/0x6041若干位的具体用途存在设备实现差异；严禁将单一厂商位表作为跨型号统一定义。
- 新增来源SRC-01-0556（TI AM263PX SDK 2026）和SRC-01-0557（Beckhoff AX8xxx/EL72x1对象资料）；新增两份网页摘要和专项报告resources/term-audits/2026-12-06-controlword-statusword-collision-semantic-review.md。
- CSV：1,205条/14列、ID连续唯一；历史映射累计26条，活动记录1,179条；活动中文首选词重复组65组，英文重复组62组（英文大小写敏感）；source_id和related_terms无缺失。
- 本轮仅完成公开资料核验与文档治理；未连接实物驱动器执行0x6040/0x6041在线读写、FSA状态转换、故障复位、PDO实测或HIL/实机测试。01.01研究游标56.101保持不变，不进入01.02。

## 16. 后续状态更新（2026-12-06，设定值/目标值/实际值与新鲜度组治理后）

- 将RBS-TERM-0020“设定值 / Setpoint”明确为具体控制环的参考输入；RBS-TERM-0091更名“驱动目标值 / Drive target value”，限定为主站/控制器提交给驱动器接口的目标对象/字段。两个ID均保留，避免将环路参考与驱动命令层目标混为一谈。
- RBS-TERM-0092“实际值 / Actual value”补充来源层次，明确其可能来自传感器、编码器解算、驱动器观测器或模型换算，不能仅凭Actual标签认定为负载端直接实测。
- RBS-TERM-1098目标值回显继续独立，补充其必须标明接收/仲裁/限幅/插补等回显节点；不能作为机械实际反馈。
- 0297命令年龄细化为指定观察点上的命令生成至观察时刻差；与0296端到端延迟保留不同定义。两个值在特定起止点选择下可能数值一致，但适用语义不同。
- 0628保留通用Data Freshness；1025改为Feedback Data Freshness；0978作为EtherCAT周期过程数据新鲜度单独保留。1165与0628同义且无入向引用，保留ID并映射至0628。
- 新增来源SRC-01-0558（OPC UA SourceTimestamp）、0559（ROS 2 Control Rolling read/update/write接口）、0560（Beckhoff EL72x1 TxPDO Data Invalid与DS402过程数据）；新增三份来源摘要和专项报告resources/term-audits/2026-12-06-setpoint-target-actual-freshness-command-age-semantic-review.md。
- CSV：1,205条/14列、ID唯一连续；历史映射27条、活动记录1,178条；活动首选词重复组中文63组、英文60组；source_id和related_terms引用无缺失。
- 未执行真实驱动器目标/实际对象采集、数据冻结故障注入、命令延迟测量、PDO超时实测或HIL；01.01研究游标56.101保持不变，不进入01.02。


## 17. 后续状态更新（2026-12-06，电机参数与机械摩擦组治理后）

- 完成六组重复记录治理：RBS-TERM-0931→0063（负载/电机惯量比）、0932→0056（转矩常数）、0933→0057（反电动势常数）、0934→0060（电气时间常数）、0935→0065（库仑摩擦）、0936→0064（粘性摩擦）。六个旧 ID 均保留历史行，未删除、未改号。
- Kt 与 Ke 保留为不同物理量；只有在相/线、峰值/RMS、Arms/Iq 和 SI 能量共轭定义一致时才能使用互易换算关系。电气时间常数 \(L/R\) 限定为参数一致的简化 RL 模型，不等同电流环闭环带宽。
- 惯量比 0063 明确统一电机轴参考系，输出侧惯量按理想刚性固定传动比平方反比折算；新增 Mitsubishi MR-J5 SRC-01-0454、Yaskawa SigmaWin+ SRC-01-0457 作为产品辨识示例，不把厂商上限推广为行业阈值。
- 粘性摩擦 0064 与库仑摩擦 0065 分开保留。maxon SRC-01-0030 的恒定静态阻尼项不直接等于 Coulomb 滑动摩擦；新增 SRC-01-0561（Elhami & Brookfield, 1996）作为机器人驱动 Coulomb/viscous 模型及辨识背景，全文受限，仅登记元数据和摘要，不保存受限全文。
- 专项报告：resources/term-audits/2026-12-06-motor-parameters-friction-collision-semantic-review.md；摩擦论文摘要：resources/webpages/robot-drive-coulomb-viscous-friction-identification-1996.md。
- CSV 1,205条/14列、ID唯一连续；历史映射累计35条、活动术语1,170条；活动中文重复组58、英文重复组53（大小写敏感）；source_id/related_terms无效引用均0，活动行残留0931～0936历史ID引用0，映射目标缺失0。
- 本轮为公开资料与术语治理，不是电机台架实测、摩擦辨识、惯量比实机标定或HIL验收。01.01仍进行中，研究游标56.101不变，不进入01.02。

## 18. 后续状态更新（2026-12-06，测量不确定度术语治理后）

- 完成RBS-TERM-0119/1203“测量不确定度 / Measurement uncertainty”碰撞复核。0119保留为唯一活动主条目，1203保留原始ID并映射至0119；首次扫描第3节中的两行仍作为历史候选快照保留。
- 0119定义直接依据为SRC-01-0124（JCGM 200:2012 VIM 2.26）；Type A/Type B仅为标准不确定度分量评定路径分类，不等同于随机误差/系统误差分类。补充BIPM 2026 GUM非线性测量模型修正案SRC-01-0562，限定为方法学版本提示。
- 纠正1203历史来源字段错配：SRC-01-0523实际为ISO/TR 13309:1995（机器人性能评价测试设备/计量方法的技术报告），不是ISO 9283标准，也不是测量不确定度术语的直接定义来源。历史来源ID保留并改正名称/版本说明，不迁移至0119主定义证据。
- 0119既有入向关联（0118、0301、0302、0304、0400）保持；未发现其他活动词条引用1203，无需入向迁移。
- 术语CSV仍为1,205条/14列、ID唯一连续；历史映射累计36条、活动术语1,169条；活动中文首选词重复组57、英文首选词重复组53（英文大小写敏感）；来源和related_terms引用无效数均为0。
- 专项报告：resources/term-audits/2026-12-06-measurement-uncertainty-collision-semantic-review.md。新增VIM 2.26、GUM 2026修正案摘要，更新ISO/TR 13309摘要、sources.md、正文48.6/56.29.5/56.45.3、章节README、根Taskplan和当日日志。
- 本轮未开展伺服实物校准、机器人ISO 9283性能试验、测量不确定度预算实测、HIL或现场验收；01.01研究游标56.101不变，不进入01.02。
- 全量来源登记解析检查发现SRC-01-0226原行Markdown强调标记多一个空格；已规范登记行并更新IEC 61709:2017 Annex D摘要，复核后source_id和related_terms无效引用均为0。

## 19. 后续状态更新（2026-12-06，电角度与导纳控制组治理后）

- 完成电角度 RBS-TERM-0070/0105 归一，以及导纳控制 RBS-TERM-0027/0055 归一；主条目分别保留 0070、0027，历史 ID 分别为 0105→0070、0055→0027。
- 电角度组将 0105 原出向关联合并至 0070，将 0103/0104/0106/0108 的入向引用重定向；0106 换相偏置保持独立。导纳控制组将 0055 的出向关联 0025/0026/0033/0047 合并至 0027；未发现对 0055 的入向引用。阻抗控制与导纳控制、力控制均保留独立。
- 导纳控制以 Keemink et al. 2018（SRC-01-0018）为直接同行评审来源；论文第3.1节说明 force-to-desired-motion 的通用用语及文献命名变体，其详细稳定性分析限定在单自由度/单接口 LTI 框架。
- 当前CSV：1,205条/14列，历史映射38条、活动术语1,167条；活动中文首选词重复组55、英文首选词重复组51（英文大小写敏感）；source_id/related_terms无效引用0，活动行引用历史ID 0105/0055均0，映射目标缺失0。
- 两组专项报告分别为 `2026-12-06-electrical-angle-collision-semantic-review.md` 与 `2026-12-06-admittance-control-collision-semantic-review.md`。本报告第3节的首轮候选快照保持不变。
- 两轮工作均为公开来源研究和术语治理，未执行伺服/机器人实机、HIL或控制性能验收；01.01仍进行中，不进入01.02。

## 20. PREEMPT_RT 同义重复及来源去重（2026-12-06）

- RBS-TERM-0961 与 RBS-TERM-1031 均定义 Linux PREEMPT_RT 实时抢占机制/配置，属于同义重复，而非应用范围差异导致的两个概念。保留 0961 为唯一活动主条目；1031 原ID及历史定义、范围、来源版本均保留，映射 1031→0961。
- 0961 统一定义补充优先级继承睡眠锁（PREEMPT_RT 下 spinlock_t 使用 rtmutex 语义）、强制线程化大多数中断与内核可抢占点，并指出入口代码、调度器和低层中断处理等仍保留受限不可抢占路径；区分 Threaded Interrupt 1129、CPU affinity 0964、CPU isolation 1127，以及 SCHED_FIFO/SCHED_RR 调度策略。
- 来源去重发现 SRC-01-0490 与 SRC-01-0458 指向同一 Linux Kernel Documentation URL（theory.html），并非两份独立文档。sources.md 已将 0490 保留为历史重复来源登记；0961 的活动定义只引用 SRC-01-0458/0459。1031 原有 SRC-01-0486～0492 保留于历史映射，EtherCAT/PROFINET 背景来源不再作为 PREEMPT_RT 直接定义证据。
- 原 0961/1031 related_terms 均为空，全库未发现任何入向引用；本组无出向/入向关系迁移。未删除或重新编号术语 ID。
- 专项报告：resources/term-audits/2026-12-06-preempt-rt-collision-semantic-review.md。来源摘要：resources/webpages/linux-preempt-rt-scheduling-timers.md。
- 本轮属于 Linux 内核官方公开文档核验、来源去重及知识库文档治理；未执行目标硬件实时调度测试、deadline miss、EtherCAT HIL或机器人实机验收。01.01仍进行中，研究游标56.101不变，不进入01.02。

## 21. EtherCAT SYNC0 / SYNC1 两组独立同义重复治理（2026-12-06）

- SYNC0：RBS-TERM-0959 与 1039 为同一事件信号重复记录，保留 0959 为唯一活动主条目；1039 保留旧ID并映射至0959。
- SYNC1：RBS-TERM-0960 与 1040 为同一事件信号重复记录，保留 0960 为唯一活动主条目；1040 保留旧ID并映射至0960。
- SYNC0与SYNC1是彼此关联但不同的事件/输出信号，未将二者相互合并。0959/0960现互为related_terms，并关联DC 0148、DC同步0261和同步相位偏移0289。旧行1039/1040原related_terms为空；未发现入向引用，因此不需要关系迁移。
- 统一定义：SYNC0为支持EtherCAT DC的ESC基于DC时间及配置产生的同步事件/中断/输出，可作为从站应用的基础触发；SYNC1为第二路事件，其和SYNC0的具体关系依ESC实现。Beckhoff ESC Technology v2.5说明其SYNC1是依赖SYNC0的派生事件，可配置相对偏移，0值时SYNC1反映SYNC0；此行为限制在Beckhoff ESC实现，不作为所有从站的通用要求。
- 新增SRC-01-0563（Beckhoff ESC Hardware Data Sheet Section I – Technology v2.5，2025-07-28）和自有摘要 resources/webpages/beckhoff-esc-sync0-sync1-generation.md；使用SRC-01-0156（ETG.2200 V3.2.3）、0157、0175和0158补充通用事件及IgH/AX5000实现边界。旧记录SRC-01-0486～0492完整保留在历史映射，但不再整体作为SYNC0/1直接定义证据；其中PREEMPT_RT与PROFINET来源不属于EtherCAT事件定义。
- 更新术语CSV、历史映射台账、sources.md、01.01正文51.7/56.87.14、章节README、Taskplan、当日日志；专项报告 resources/term-audits/2026-12-06-sync0-sync1-collision-semantic-review.md。
- 本轮为公开来源研究和知识库治理；未做ESC寄存器在线操作、SYNC波形示波器测量、驱动器HIL或实机验收。01.01仍进行中，研究游标56.101不变，不进入01.02。
- 数据验证：术语CSV 1,205条/14列、ID唯一连续；映射台账41条、活动术语1,164条；活动中文/英文首选词重复组52/48；source_id和related_terms无效引用均0；活动行引用1039/1040均0，映射目标缺失0。


## 22. 后续状态更新（2026-12-06，EtherCAT传播延迟补偿组治理后）

- 完成RBS-TERM-0958/1037碰撞组审查：0958保留唯一活动“传播延迟补偿 / Propagation-delay compensation”主条目；1037保留原始ID和定义/范围/来源元数据，标记历史映射并映射至0958。
- 统一范围限定为EtherCAT DC参考时钟到支持DC的从站ESC之间的拓扑路径传播延迟，包括沿途ESC/PHY处理或转发延迟与线缆传播延迟。它不是Linux主站任务调度延迟、应用端到端响应时间、System Time Offset或漂移补偿。
- 复用SRC-01-0563（Beckhoff ESC Technology v2.5，2025-07-28）补充§9.1.1/§9.1.2；新增传播延迟摘要。活动主条目来源采用SRC-01-0460/0461/0563。1037历史来源SRC-01-0486～0492保留原记录，不再整体作为直接定义证据。
- Beckhoff示例：主站触发各ESC端口接收时间戳采样，按拓扑计算参考时钟到从站的delay，并写入0x0928:0x092B System Time Delay。重要限制是不同未同步从站的原始本地时间戳不可直接相减，须按同一ESC端口时间差和ESC/拓扑参数计算。寄存器、端口锁存和方向能力都需逐个ESC型号确认。
- 全库未发现其他术语related_terms引用1037；历史映射台账新增1037→0958，原1037 related_terms为空。0958与0148（DC体系）、0261（DC同步过程）、0957（参考时钟）建立关联，相关主条目同步增加反向引用。
- 专项报告：resources/term-audits/2026-12-06-propagation-delay-compensation-collision-semantic-review.md；资料摘要：resources/webpages/beckhoff-esc-propagation-delay-measurement.md。
- 本次不做ESC在线寄存器读写、传播延迟实测、HIL或机器人实机验收；01.01继续进行中，研究游标56.101不变，不进入01.02；V1.0基线不变。


## 23. 后续状态更新（2026-12-06，端到端延迟组治理后）

- 完成RBS-TERM-0296/1029碰撞组语义审查：0296保留为唯一活动“端到端延迟 / End-to-end latency”主条目，1029保留原始ID和定义/范围/来源元数据，标记历史映射并映射至0296。
- 定义限定为同一可追踪事件实例从预先指定源事件到对应目标事件的时间差。命令链、反馈链和明确事务定义的闭环往返路径分开测量；不将命令年龄、单任务响应时间、周期抖动或DC同步误差并入同一指标。
- 新增SRC-01-0564（Linux Kernel SO_TIMESTAMPING，区分TX_SCHED/TX_SOFTWARE/TX_HARDWARE/RX_HARDWARE/RX_SOFTWARE测点）和SRC-01-0565（ROS 2 ros2_tracing，支持消息关联、callback及executor测点）；新增端到端测量资料摘要。
- 明确每个样本按命令ID、消息序列号、trace ID或其他关联键配对；跨时钟域先建立偏移/频率映射并报告不确定度；流水线存在并行/重叠时不能把CPU执行时间简单相加作为墙钟端到端时间。
- 全库未发现其他词条通过related_terms引用1029；映射台账新增1029→0296，0296与0292、0294、0297建立相关关系，相关主条目反向关系同步更新。
- 专项报告：resources/term-audits/2026-12-06-end-to-end-latency-collision-semantic-review.md；资料摘要：resources/webpages/end-to-end-latency-trace-and-timestamping.md。
- 本轮为公开官方资料核验和知识库方法整理，没有在目标网卡/伺服驱动器执行硬件时间戳、端到端延迟测量、HIL或机器人实机验收；01.01继续进行中，研究游标56.101不变，不进入01.02，V1.0基线不变。


## 24. 响应时间（0294/0950）同义重复及边界纠偏（2026-12-06）

- RBS-TERM-0294与RBS-TERM-0950中英文首选词一致，均描述任务/作业从释放至完成，判定为同义重复。保留0294为活动主条目，0950保留原ID及原始定义、scope、来源元数据，映射0950→0294。
- 0294原“预定释放至完成”口径把释放抖动纳入响应时间。根据实时调度文献的job release-to-completion定义，修正为实际释放/到达且具备可调度资格至完成：R_k=f_k−a_k。预定释放e_k至实际释放a_k的偏差δ_k=a_k−e_k单独属于任务释放抖动1112。
- 计划释放至完成总时延f_k−e_k=δ_k+R_k可另行统计并明确命名。0292计划释放至首次执行延迟、0293执行时间、0295截止时间违约、0296端到端延迟继续独立。
- 全库扫描发现活动入向引用0950为0；0294现有入向引用保留：0292、0293、0295、0296、0299、0300、0305、1112。
- 新增SRC-01-0566（同行评审论文，DOI 10.1007/s11241-018-9305-z）及资料摘要、专项报告；更新CSV、映射台账、正文、README、Taskplan和当日日志。
- 本轮未进行目标系统实时trace、WCRT证明、HIL或实机验收。01.01继续进行中，研究游标56.101不变，不进入01.02，V1.0基线不变。


## 25. WCET同义词组与WCET/WCRT语义边界（2026-12-06）

- 审查RBS-TERM-0300、0885、0951、1034、1106。0300“最坏情况执行时间 / Worst-case execution time (WCET)”为唯一活动主条目；0885、0951、1034、1106分别保留原ID、定义、scope、来源元数据，历史映射至0300。
- WCET统一为声明程序/任务、目标硬件与微架构、编译器/二进制、输入及可达路径、初始/共享硬件状态和分析假设下的可信安全执行时间上界。定义必须说明计时边界和中断/抢占/系统级干扰是否纳入。
- WCET与interference analysis可分层：WCET分析任务/代码在所声明模型中的执行时间上界；干扰分析计算其他任务、ISR、共享缓存/内存/总线等引入的额外惩罚。若某些干扰已包含在WCET结果中，WCRT不得重复叠加。
- WCRT（0294）为实际作业释放至完成的响应时间上界；除WCET外还需考虑阻塞、抢占/中断、较高优先级任务干扰和RTOS开销。最大观测执行时间（1107）仅为给定样本集合中的极值；pWCET须报告统计假设和超越概率，不得冒充确定性WCET。
- 新增SRC-01-0567：Nélis et al., “The Challenge of Time-Predictability in Modern Many-Core Architectures,” WCET 2014, OASIcs 39, pp.63–72, DOI 10.4230/OASIcs.WCET.2014.63；新增资料摘要及专项审查报告。
- 全库扫描未发现活动词条通过related_terms引用0885/0951/1034/1106；0300关联0293/0294/0295/1107/1113。0293执行时间、0294响应时间和1107最大观测执行时间均保持独立。
- 本轮仅完成公开论文核验和术语/文档治理；未执行目标平台静态WCET、路径覆盖证明、pWCET估计、WCRT证明、HIL或机器人实机验收。01.01仍进行中，研究游标56.101不变，不进入01.02，V1.0基线不变。


## 26. 优先级反转、PI与PCP语义治理（2026-12-06）

- RBS-TERM-0963与RBS-TERM-1120判定同义重复，保留0963为活动主条目，1120保留ID和历史元数据并映射至0963。
- RBS-TERM-1130补充Linux RT-mutex/PI-futex、PI chain和POSIX PTHREAD_PRIO_INHERIT边界；新增RBS-TERM-1206优先级天花板协议，区分POSIX PTHREAD_PRIO_PROTECT、经典PCP、ICPP和SRP。
- 新增SRC-01-0570/0571及两份网页摘要、专项报告。PREEMPT_RT内核锁PI能力不代表所有用户态mutex自动PI；协议必须显式配置并检查返回码。
- 本轮无目标平台PI/PROTECT对照实验、锁竞争trace、阻塞上界证明或HIL/实机验收。研究游标56.103，01.01继续，不进入01.02。


## 27. Basic PIP与经典PCP阻塞界（2026-12-06）

- 新增56.104与SRC-01-0572，区分Basic PIP和经典PCP阻塞性质；经典PCP“最多一个低优先级临界区”结论严格绑定论文的单处理器固定优先级模型及完整资源天花板规则。
- 新增RBS-TERM-1207基本优先级继承协议；不将经典PCP定理推广到POSIX PTHREAD_PRIO_PROTECT或多核系统。


## 28. 无锁数据交换与并发同步术语（2026-12-06）

- 新增RBS-TERM-1208～1219共12条：Lock-free、Wait-free、Obstruction-free、SPSC、MPSC、SPMC、MPMC、Sequence Lock、RCU、ABA Problem、Hazard Pointer及C++ Atomic Memory Ordering。
- 对所有活动术语执行本轮新增词条的中文首选词、英文首选词精确碰撞检查（英文大小写不敏感）；未发现与既有活动条目的精确碰撞（0组）。本轮不创建历史映射，不改动旧ID。
- 新词条source_id引用SRC-01-0573～0578，均已在sources.md登记；全部related_terms引用均指向存在的术语ID。
- 术语CSV保持14列；全表1,219条记录，1,219个唯一term_id。本轮新增12条后无列数异常、无related_terms无效引用。
- 本次是新增术语初审，不代表全库所有中英文近义词/概念边界均已完成语义级审查；后续仍需按章节开展交叉复核。


## 29. 多轴数据一致性与时间戳概念复核（2026-12-06）

- 本轮不新增术语ID，避免重复创建已有概念。复用活动主条目：0141物理采样时刻、0144数据年龄、0145通道采样偏斜、0147时间戳、0148分布式时钟、0149周期长度偏差、0260周期事件时刻偏差、0288多轴同步、0290轴间反馈时间偏差、0295截止时间违约、0296端到端延迟、0978过程数据新鲜度、1025反馈数据新鲜度、1079命令新鲜度。
- 对0147/0148/0149/0260/0288/0290/0295/0296/0978补充SRC-01-0579～0583来源和备注；强调DC时间域与主机单调时钟域不可直接相减，采样时刻与PDO接收时刻不可混为一谈。
- 保留既有历史映射和ID，不将1042/1095等历史/合并条目重新激活；未创建新重复词条。
- CSV保持14列，术语总记录1219，ID唯一性和related_terms引用需在本轮最终校验中复核。
