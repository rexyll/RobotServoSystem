# 机器人伺服生命周期、分层就绪与受控停机来源摘要

获取日期：2026-12-09。本文仅整理官方公开文档的适用范围和关键边界，不复制标准或手册全文。

## 1. ROS 2 生命周期与硬件组件

### SRC-01-0512 — ROS 2 Managed Nodes
官方页面：https://design.ros2.org/articles/node_lifecycle.html

ROS 2 managed node设计描述UNCONFIGURED、INACTIVE、ACTIVE、FINALIZED主状态，以及CONFIGURING、ACTIVATING、DEACTIVATING、SHUTTINGDOWN、ERRORPROCESSING等转换状态；状态转换由外部监督进程请求并通过接口报告结果。它是ROS 2节点生命周期设计，不代表任意机器人系统的通用伺服状态机。

### SRC-01-0979 — ROS 2 Control Hardware Component Lifecycle（Lyrical）
官方页面：https://control.ros.org/lyrical/doc/ros2_control/hardware_interface/doc/lifecycle_of_a_hardware_component.html

该文档把硬件组件状态分为UNCONFIGURED、INACTIVE、ACTIVE、FINALIZED。文档说明INACTIVE阶段通信已建立并完成配置，可以读取状态，但运动命令接口的可用性存在具体实现说明；ACTIVE阶段对System/Actuator硬件可意味着功率电路活动、制动释放及命令接口开放。文档还明确提示部分安全关键接口存在实现限制/roadmap事项。因此：
- 不把ROS 2 Control ACTIVE当作安全功能许可或安全认证。
- 不把hardware component ACTIVE自动等同于驱动器CiA 402 Operation Enabled。
- 不把某个组件状态自动提升为全机器人Motion Ready。

## 2. 操作系统进程启动、依赖和就绪通知

### SRC-01-0980 — systemd 262 bootup
官方页面：https://www.freedesktop.org/software/systemd/man/latest/bootup.html

systemd 262描述固件、bootloader、kernel/initramfs、root filesystem、system manager及target units的启动链。服务由依赖关系拉入，启动过程高度并行，target之间仅存在有限ordering约束。因此，启动依赖图应包含明确的requires/after/condition等依赖语义，不应简单假设配置文件顺序等于确定的启动顺序。

该页没有定义机器人通用的Cold Start/Warm Start分类；本库冷启动、热启动和恢复启动继续视为项目工程工作定义，不冒充systemd或ISO术语。

### SRC-01-0981 — systemd 262 sd_notify
官方页面：https://www.freedesktop.org/software/systemd/man/latest/sd_notify.html

READY=1只是在Type=notify/notify-reload条件下，服务向systemd管理器报告启动或配置重载完成；STOPPING=1报告服务开始停机。它只证明某一服务管理接口的声明状态，不能单独证明伺服驱动器通信、反馈数据新鲜度、轴就绪、整机运动就绪或功能安全许可。

### SRC-01-0982 — systemd.service 261.2
官方页面：https://www.freedesktop.org/software/systemd/man/261/systemd.service.html

TimeoutStartSec和TimeoutStopSec为单个service定义启动和停止等待时间；超时后动作依TimeoutStartFailureMode/TimeoutStopFailureMode等配置。它可作启动/停机超时预算的OS层实例，但本库Startup Timeout Budget应独立定义阶段预算、总预算、依赖等待、重试/退避及超时后的受控处置；不得把systemd的服务超时直接当作机器人整机启动时间或安全停止时间。

## 3. 伺服驱动与EtherCAT通信状态

### SRC-01-0530 / SRC-01-0983 — CiA 402
CiA官方系列概述：https://www.can-cia.org/can-knowledge/cia-402-series-canopen-device-profile-for-drives-and-motion-control
TI AM64x示例：https://software-dl.ti.com/processor-industrial-sw/esd/ind_comms_sdk/am64x/latest/docs/am64x/ethercat_subdevice/example2.html

CiA 402使用驱动状态机、Controlword 0x6040和Statusword 0x6041等机制；TI的AM64x EtherCAT SubDevice SDK展示了某一实现中的状态机以及CSP/CSV/CST应用例子。注意：
- Ready to Switch On、Switched On和Operation Enabled是不同驱动状态，不能统称为同一许可。
- 状态字映射、可选对象和模式支持必须按对应协议版次与具体驱动器手册核验。
- 单个驱动器的状态不等于整轴或机器人整体Ready。
- 示例只证明TI特定SDK的实现，不证明其他厂商行为一致。

### SRC-01-0513 / SRC-01-0984 — EtherCAT SubDevice State Machine
ETG.2200 V3.1.1官方指南：https://www.ethercat.org/download/documents/ETG2200_V3i1i1_G_R_SlaveImplementationGuide.pdf

ETG.2200 V3.1.1区分INIT、PREOP、SAFEOP、OP及可选BOOT：PREOP支持Mailbox但不支持Process Data；SAFEOP可有Mailbox和输入过程数据，而输出保持安全状态；OP时过程数据输入/输出有效。主站为各从站维护独立状态机，进入状态前从站需校验对应寄存器与应用配置。该通信状态机不等于CiA 402驱动状态机，更不等于ROS节点生命周期或机器人Motion Ready。

## 4. 反馈新鲜度与控制周期有效性

复用SRC-01-0584～0587：
- ETG诊断资料与Beckhoff ESC资料说明WKC/过程数据通信诊断及其边界。
- Beckhoff watchdog资料区分EtherCAT侧SyncManager watchdog与PDI watchdog。
- ROS 2 DDS Deadline/Lifespan/Liveliness提供上层消息流质量与时效契约。

反馈就绪和首个有效控制周期必须进一步核验采样来源、数据年龄、时间戳、重复/冻结/乱序、合理性、PDO映射及具体控制环采样要求。WKC正确只证明特定datagram访问计数符合预期，不能单独证明反馈样本是新鲜且物理可信。

## 5. 工程术语采用边界

56.184涉及的Servo Lifecycle Management、Readiness Determination、Process Ready、Feedback Ready、Drive Ready、Axis Ready、Motion Ready、First Valid Control Cycle、Startup Timeout Budget、Output Initialization Policy、Partial-Axis Readiness等均为项目工程工作定义（E0）。官方资料只提供组件状态机、服务管理、通信/驱动实现示例，不代表这些名称是ISO/IEC/CiA/ETG统一术语。

本摘要没有执行目标机器人/伺服驱动器/现场总线的实物验证、HIL或安全认证；也没有访问用户设备或改变其软件配置。
