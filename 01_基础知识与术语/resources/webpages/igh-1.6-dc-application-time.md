# IgH EtherCAT Master 1.6 DC应用时间API摘要

- 官方来源：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html

## 核对要点
- ecrt_master_application_time()由应用周期性提供应用时间；主站不会自行递增。
- 官方文档建议在实时周期的固定位置调用，通常在周期计算开始处，降低调用位置变化带来的相位偏差。
- 时间单位为自2000-01-01 00:00起的纳秒。
- ecrt_master_sync_reference_clock()将参考时钟漂移补偿数据报加入发送队列。
- ecrt_master_sync_slave_clocks()将从站时钟同步到参考时钟。
- ecrt_master_sync_monitor_queue()/process()提供DC同步监测数据，返回的是同步差异的上界估计，不代表整机控制同步误差。

## 使用边界
接口必须按IgH 1.6版本文档和API使用上下文调用。函数成功返回不代表设备时钟误差瞬时归零。
