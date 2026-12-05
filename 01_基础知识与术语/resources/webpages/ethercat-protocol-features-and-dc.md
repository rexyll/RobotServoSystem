# EtherCAT协议特征与DC摘要

- 官方资料：https://www.ethercat.org/en/technology.html
- 来源编号：SRC-01-0467；访问日期：2026-12-05。

## 主要机制

EtherCAT帧经过SubDevice时由ESC硬件按需读取/插入数据（on-the-fly processing），主站在启动阶段配置过程数据映射。协议直接使用Ethernet帧承载EtherCAT数据，EtherType为0x88A4；Mailbox可承载CoE等非周期服务。

## 同步

Distributed Clocks通过硬件时钟同步和传播延迟补偿实现节点时钟对齐。运动控制还需考虑本地采样周期、SYNC事件、控制器发送窗口和驱动器内部环路。ETG给出的性能描述是特定机制/条件下的技术说明，不构成任意设备组合的保证。

## 适用边界

适合多轴周期过程数据和同步运动场景。具体设备需核验DC、PDO、CiA 402模式、拓扑、主站实现及认证。