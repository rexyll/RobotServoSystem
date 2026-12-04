# IgH EtherCAT Master 1.6.13：WKC、DC 与 watchdog API

- 来源 ID：SRC-01-0173
- 官方文档：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- 访问日期：2026-12-04

## 本项目核验摘录

- domain WKC 状态：EC_WC_ZERO（没有注册过程数据交换）、EC_WC_INCOMPLETE（部分注册过程数据交换）、EC_WC_COMPLETE（全部注册过程数据交换）。
- application time 需要应用周期性提供；API 文档建议在实时周期中保持调用位置一致。
- ecrt_master_sync_slave_clocks() 用于从站时钟对参考时钟漂移补偿；同步监控接口可读取 DC 同步差的上界估计。
- ecrt_slave_config_watchdog() 在 master activate 前配置 watchdog divider 和 intervals。

## 工程边界

此处仅记录 IgH 1.6 API 语义，不把某个 API 调用等同于主站实时调度已满足 deadline。项目必须对齐实际使用的 IgH 版本、内核和周期线程实现。
