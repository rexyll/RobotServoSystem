# rt-tests upstream：cyclictest 测试设计要点

- 来源：Linux Foundation / rt-tests upstream README.markdown
- URL：https://kernel.googlesource.com/pub/scm/utils/rt-tests/rt-tests.git/%2B/refs/heads/main/README.markdown
- 访问日期：2026-12-04
- 用途：说明 rt-tests 工具集及 cyclictest 测量定时唤醒延迟的基本方法。
- 核验要点：cyclictest 记录预定唤醒与实际唤醒之间的延迟；输出最大值只是当前测试窗口的最大观测值。
- 重要边界：上游说明明确指出，短时间运行且没有适当实时压力条件的测试意义有限。空闲状态下的良好结果不能代表高负载、异步事件和复杂内核路径下的表现。
- 本项目应用：将 cyclictest 作为 OS 定时唤醒基线工具，与伺服应用层 trace、EtherCAT/DC 测量分开报告。
- 不支持的结论：不能用 cyclictest 单独证明 EtherCAT 帧时延、从站锁存、驱动器内部控制环或完整机器人伺服链满足 deadline。
- 版权说明：仅保存来源信息与技术摘要，不复制上游 README 全文。
