# IgH EtherCAT Master 1.6.13：多轴 DC 时间基准与相位协调

- 来源 ID：SRC-01-0175
- 官方文档：https://docs.etherlab.org/ethercat/1.6/doxygen/group__ApplicationInterface.html
- 访问日期：2026-12-04

## 核验摘录

- ecrt_master_application_time() 必须周期调用；传入时间用于计算从站 SYNC0/SYNC1 中断相位。
- API 建议在实时周期中固定位置调用，文档建议放在周期计算开始处，避免执行时间变化引入相位偏差。
- ecrt_master_sync_reference_clock() 将 DC 参考时钟同步到最近一次 application time；ecrt_master_sync_slave_clocks() 将从站时钟同步到参考时钟。
- ecrt_slave_config_dc() 在 master activate 前调用；SYNC0/SYNC1 周期以 ns 传入。若 ESI 使用 CycleTimeSync0Factor，则需按应用周期 T 换算：正因子为 T 的倍数，负因子为 T 除以其绝对值（oversampling）。
- ShiftTimeSync0 可来自 ESI；PLL 错误时应核对 application time 调用相位、周期和 shift，而不是盲目更改主站频率。

## 工程边界

该 API 描述主站接口行为，不能证明操作系统实时任务按期执行，也不保证每个驱动器内部应用任务与 SYNC0 完全同相。需结合目标设备手册和测量结果验证。
