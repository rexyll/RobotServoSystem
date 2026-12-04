# IgH EtherCAT Master 1.6.13：实时周期与 DC 测量接口

- 来源：IgH EtherCAT Master 1.6.13 Application Interface
- URL：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- 获取日期：2026-12-04
- 关键 API：ecrt_master_application_time、ecrt_master_sync_reference_clock、ecrt_master_sync_slave_clocks、ecrt_master_reference_clock_time、ecrt_master_sync_monitor_queue/process、ecrt_slave_config_dc。
- 关键约束：application time 需由应用周期性提供，建议在实时周期固定位置调用；DC synchrony monitor 反映从站时钟同步状态，不等于主站任务 release jitter 或驱动器内部消费时间。
- 工程解释：将应用层 release/start/end/send/receive trace 与 domain WKC、DC monitor、SYNC 配置关联；如需测 NIC 物理收发时刻，应另用网卡硬件时间戳或外部测量设备。
- 适用边界：IgH 1.6.13 API 参考；必须与实际编译版本、网卡驱动和从站实现匹配。
- 关联来源：SRC-01-0184。
