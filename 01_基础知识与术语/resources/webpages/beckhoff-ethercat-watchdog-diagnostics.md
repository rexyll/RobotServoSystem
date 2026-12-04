# Beckhoff EtherCAT System Description：Watchdog 诊断示例

- 来源 ID：SRC-01-0172
- 官方资料：https://download.beckhoff.com/download/Document/io/ethercat-terminals/ethercatsystem_en.pdf
- 访问日期：2026-12-04
- 文档版本：Version 5.6（来源页面/检索文本标示）

## 本项目核验摘录

- 诊断条目 0x001B 为 Sync manager watchdog：从站在指定 watchdog 时间内未收到过程数据。
- 手册描述典型约 100 ms 的案例，并指出通常由输出 SyncManager 更新触发重启计时。
- 该错误示例的状态结果为 SAFEOP + ERROR。

## 工程边界

100 ms 仅是该产品资料中的示例，不可当作 EtherCAT 通用默认值。watchdog 超时后的输出/驱动反应须按具体设备和参数实测；不得为了消除报警而无分析地延长或关闭 watchdog。
