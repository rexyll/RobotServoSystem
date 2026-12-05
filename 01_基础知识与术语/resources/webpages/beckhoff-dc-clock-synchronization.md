# Beckhoff Distributed Clocks资料摘要

- 官方来源：https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html

## 核对要点
- DC网络选择参考时钟，其余从站时钟向参考时钟同步。
- 传播延迟测量和各从站偏移补偿用于处理拓扑路径差异。
- 漂移补偿用于修正各设备本地振荡器频率差异。
- DC还可用于同步输出、同步输入采样、精确时间戳和同步中断。

## 使用边界
这是厂商对DC机制的技术说明，具体主站算法和可达到误差应按实际设备组合测量。
