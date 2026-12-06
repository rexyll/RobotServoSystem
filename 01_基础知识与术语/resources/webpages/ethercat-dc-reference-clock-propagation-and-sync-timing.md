# 56.132 参考资料摘要：EtherCAT DC参考时钟、传播延迟与SYNC时序

研究日期：2026-12-07。仅保留官方网页链接与技术摘要；Beckhoff ESC数据手册声明未经授权不得复制/分发全文，因此不将PDF全文复制进仓库。

## 1. IgH EtherCAT Master 1.6.13 Application Interface
URL: https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- application_time需周期调用，建议在实时周期固定位置（通常计算开始）调用；时间单位为2000-01-01起的ns。
- sync_reference_clock排队参考时钟同步datagram，目标为最近一次application_time。
- sync_slave_clocks排队向从站同步参考时钟/漂移补偿datagram。
- sync_monitor读取各从站0x092C System Time Difference，返回最大时间差的上界估计(ns)，错误返回(uint32_t)-1。
- ecrt_slave_config_dc配置AssignActivate、SYNC0/SYNC1 cycle和shift；配置需在activate前完成。
- ecrt_master_select_reference_clock在该API中可显式选择；不调用或NULL时由第一个DC从站提供参考时钟。
- reference_clock_time仅返回参考时钟system time低32位，使用时必须考虑回绕和传输延迟。

## 2. IgH EtherCAT Master 1.7 API差异提示
URL: https://docs.etherlab.org/ethercat/1.7/doxygen/group__ApplicationInterface.html
- 核对1.7对application_time、sync_reference_clock、sync_slave_clocks、sync_reference_clock_to的语义。
- 1.7文档明确提醒：参考时钟之前的DC从站不会通过time-distribution datagram被写入sync_reference_clock_to给定值，而继续跟随master application time。
- 不将1.7说明直接套用于1.6.13部署，须核对本机头文件、版本宏和源代码。

## 3. Beckhoff ESC Technology v2.5 (2025-07-28)
URL: https://download.beckhoff.com/download/Document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_v2.5.pdf
相关页：I-61至I-78（按PDF页脚页码）。
- DC同步流程包括传播延迟测量、offset补偿、时钟控制环复位/初始化及运行期drift补偿。
- 每个ESC分别记录不同端口接收同一测量帧的本地时间戳；主站基于同一从站的端口时间差和网络拓扑计算传播延迟。
- 未同步的不同从站本地时间戳之间没有直接时间关系，不能直接相减。
- 传播延迟包含电缆及ESC处理/转发路径；不同方向延迟可能不同。
- SYNC0/1周期关系、生成行为和输出映射须核对具体ESC实现。
- 文档版权声明限制复制/分发；本仓库只保存URL、摘要和自行编写的工程说明。

## 4. EtherCAT Technology Group公开技术介绍
URL: https://www.ethercat.org/en/technology.html
- DC用于空间分布过程的硬件同步，支持多伺服轴协调动作。
- ETG页面给出EtherCAT DC总体技术介绍与传播延迟补偿概念；其概括性精度描述不是任一具体机器人设备的验收指标。

## 5. Beckhoff官方DC概述与配置说明
- https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html
- https://infosys.beckhoff.com/content/1033/tc3_io_intro/1358002571.html
- https://infosys.beckhoff.com/content/1033/ethercatsystem/2469102219.html
说明reference clock选择、DC功能、SYNC0/1周期与shift time、输入采样提前量及系统级偏移配置。TwinCAT特定行为不能直接视为IgH默认行为或所有从站通则。

## 6. 证据使用边界
- E1：IgH官方API、Beckhoff官方ESC技术资料、ETG官方技术页。
- 设备级结论必须由具体ESC型号/修订版、ESI、驱动器手册、主站版本和实测共同支持。
- “DC同步上界估计”“SYNC引脚相位”“PDO消费时刻”“驱动器采样时刻”“PWM生效时刻”属于不同测量量。
