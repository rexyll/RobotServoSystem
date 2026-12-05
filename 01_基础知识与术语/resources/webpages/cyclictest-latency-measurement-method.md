# cyclictest：Linux周期唤醒延迟测量方法

- 参考资料：https://manpages.debian.org/trixie/rt-tests/cyclictest.8.en.html；https://wiki.linuxfoundation.org/realtime/documentation/howto/tools/cyclictest/start
- 访问日期：2026-12-05。
- 核心内容：cyclictest测量周期线程定时唤醒延迟，支持线程优先级、周期、CPU亲和性、内存锁定、直方图和结果文件等选项。最大观测延迟有助于发现尖峰，但结果依赖测试时长、负载和配置。
- 工程映射：作为OS基础延迟基线工具；需同时保存命令行、内核版本、CPU/IRQ布局、负载脚本、温度/电源策略和直方图。之后还需在真实控制应用中测量控制线程deadline、执行时间、EtherCAT收发和端到端反馈。
- 限制：cyclictest不是EtherCAT主站性能测试，也不是控制算法WCET证明；单次最大值不是严格数学最坏执行时间。
- 核验等级：E1（Linux Foundation实时文档及rt-tests man page）。
