# EtherCAT Distributed Clocks与多轴同步资料摘要

## SRC-01-0579 — Beckhoff Information System: EtherCAT Distributed Clocks
URL：https://infosys.beckhoff.com/content/1033/ethercatsystem/2469118347.html

资料说明EtherCAT DC的参考时钟、本地时钟、拓扑传播延迟测量与补偿、时钟偏移/漂移校正，以及同步采样、输出、事件锁存和同步中断等能力。DC时间是现场总线设备间的时间域；主机PC/操作系统时间可能与DC时间存在偏移和频率差异。该资料也提醒部分设备的DC时间宽度可能不同，32位本地计数器会发生较快回绕，软件必须按设备实现处理。不能由DC时钟同步推导出主站任务一定按时执行，也不能推导出驱动器内部所有采样/控制/PWM事件都与SYNC事件同相。

## SRC-01-0580 — Beckhoff Information System: Distributed Clocks
URL：https://infosys.beckhoff.com/content/1033/tc3_io_intro/1446575627.html

资料从设备和系统集成角度说明DC设备本地时钟、参考时钟、传播延迟测量、offset compensation和drift correction的关系，并区分具备完整DC时钟的设备、仅测量传播延迟的设备和不具备DC功能的设备。用于核验设备能力差异与多轴同步设计边界。

## 多轴控制应用边界

- 同一主站循环读取多个PDO，不等于驱动器物理采样时刻完全一致。
- 需分别记录DC时间、主机时间、设备采样/锁存时刻和主站接收时刻。
- 只有支持DC并正确配置的设备才能参与对应DC同步功能；SYNC事件与主站调度、驱动器内部ADC/编码器锁存和PWM更新仍须分层验证。
- 跨时钟域延迟需要有效的时间映射和误差上界，不能直接对两个时钟域的原始数值做减法。
