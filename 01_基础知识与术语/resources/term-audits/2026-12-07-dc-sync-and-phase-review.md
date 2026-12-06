# 2026-12-07 56.132 DC同步与多轴相位误差术语/证据审查

## 审查结论
- 参考时钟、传播延迟、offset、drift、SYNC shift、Cyclic Operation Start Time、DC monitor和SYNC event jitter作为不同术语维护。
- RBS-TERM-0957（参考时钟）不与RBS-TERM-1368（DC参考时钟）合并：前者是通用时钟基准概念，后者是EtherCAT DC网络角色。
- RBS-TERM-0261（分布式时钟同步）不与1369～1371合并：前者描述同步过程，后者分别描述传播延迟与两类补偿机制。
- RBS-TERM-0959/0960（SYNC0/SYNC1）不与1372/1373合并：事件本体、相位参数和启动时间属于不同概念。
- RBS-TERM-1367（时钟域映射）与DC同步监控（1374）不同：前者转换时间坐标，后者评估从站间同步质量。
- IgH 1.6.13接口的monitor返回值是从站System Time Difference最大值的上界估计，不能将其标注为轴间PWM相位误差。
- Beckhoff ESC传播延迟算法中的对称线缆/相同ESC延迟等是示例计算假设；异构拓扑需按具体ESC和端口延迟数据处理。

## 需要后续设备级核验
1. 各轴ESC型号、DC功能等级、64-bit/32-bit时间实现。
2. ESI中的AssignActivate与PDO/SyncManager同步模式。
3. SYNC0/1 cycle/shift、Cyclic Operation Start Time。
4. 驱动器内部采样、目标PDO消费、反馈锁存和PWM更新事件定义。
5. 目标拓扑传播延迟、monitor采样周期与失锁阈值。
6. Linux单调时钟到IgH application time的映射误差。

## 验证边界
本次仅做公开文档研究、术语和模板审查；无真实驱动器、ESC波形、HIL或机器人实机测量。
