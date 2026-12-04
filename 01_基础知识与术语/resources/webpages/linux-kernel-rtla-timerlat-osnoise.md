# Linux rtla：timerlat、osnoise 与 hwnoise

- 来源：Linux kernel documentation
- URLs：
  - https://docs.kernel.org/tools/rtla/rtla.html
  - https://docs.kernel.org/trace/timerlat-tracer.html
  - https://docs.kernel.org/tools/rtla/rtla-osnoise.html
- 获取日期：2026-12-04
- 关键内容：rtla 提供 hwnoise、osnoise 和 timerlat；timerlat 分析 IRQ 上下文和线程上下文定时延迟，osnoise 记录操作系统干扰来源。
- 工程解释：timerlat 用于定位定时器/线程延迟，osnoise/hwnoise 用于追查噪声；应与真实伺服任务 trace 交叉验证。
- 适用边界：工具输出不能替代应用执行时间、总线传输时间或从站消费时刻测量；启用 tracing 也可能改变系统行为。
- 关联来源：SRC-01-0182。
