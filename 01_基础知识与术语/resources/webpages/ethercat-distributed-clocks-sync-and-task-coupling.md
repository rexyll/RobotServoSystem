# EtherCAT Distributed Clocks：从站时钟同步与控制任务耦合

- 官方资料：https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html；https://infosys.beckhoff.com/content/1033/ethercatsystem/2481002251.html；https://www.ethercat.org/en/technology.html
- 访问日期：2026-12-05。
- 核心内容：DC在支持该功能的ESC中维护本地硬件时钟，通过参考时钟、传播延迟测量和漂移校正实现从站同步，并可产生同步事件、同步采样和时间戳。Beckhoff资料给出其系统目标精度和时钟实现细节；ETG说明DC有助于多轴同步且对通信抖动具备一定容忍度。
- 工程映射：分别验证主站任务周期、主站发送时刻、从站SYNC0/1事件、PDO采样/更新时刻和各轴反馈采样；核对DC参考时钟、传播延迟、拓扑变化后的重同步及Sync0移相配置。
- 限制：DC同步精度不等于主机调度延迟、控制计算延迟或端到端轴响应精度；不同ESC和从站支持的DC功能、分辨率及周期范围不同。
- 核验等级：E1（EtherCAT Technology Group及Beckhoff官方资料）。
