# rt-tests cyclictest：周期唤醒延迟测量

- 来源：Linux Foundation Real-Time Linux Wiki, “Cyclictest”；rt-tests upstream source
- URLs：
  - https://wiki.linuxfoundation.org/realtime/documentation/howto/tools/cyclictest/start
  - https://github.com/jlelli/rt-tests/blob/master/src/cyclictest/cyclictest.c
- 获取日期：2026-12-04
- 关键内容：cyclictest 比较预定定时唤醒时刻与实际线程唤醒时刻，支持 affinity、持续时间、直方图、mlockall 和 breaktrace 等参数。
- 工程解释：必须针对目标周期、CPU、实时优先级、线程数量、测试时长和负载设计参数；最大观测延迟不自动等于系统 WCET。
- 重要限制：cyclictest 的 nanosleep 路径可能比真实应用更乐观；它不测 EtherCAT 传输、从站锁存或完整伺服端到端延迟。
- 关联来源：SRC-01-0181。
