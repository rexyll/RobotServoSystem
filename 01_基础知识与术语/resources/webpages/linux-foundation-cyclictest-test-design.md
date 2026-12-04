# Linux Foundation：Cyclictest Test Design

- 来源：Linux Foundation Real-Time Linux Wiki, Cyclictest Test Design
- URL：https://wiki.linuxfoundation.org/realtime/documentation/howto/tools/cyclictest/start
- 访问日期：2026-12-04
- 用途：补充 cyclictest 的测试口径和参数选择。
- 核验要点：cyclictest 计算 programmed wake-up 与 effective wake-up 的差值；测试线程的优先级、CPU affinity、周期和运行时长都应与被测目标相匹配。
- 测试设计提示：先定义希望评估的调度延迟，再选择测试线程和 CPU 绑定方式；不要把某个示例命令视为所有平台的通用配置。
- 本项目应用：在 L1 基线、L2 标称负载和 L4 压力工况下运行 OS 唤醒延迟测试，并与实际伺服任务事件时间线关联。
- 重要边界：cyclictest 不是 EtherCAT 网络分析器，也不测量驱动器内部锁存/消费时间。
- 版权说明：仅保存来源元数据与技术摘要。
