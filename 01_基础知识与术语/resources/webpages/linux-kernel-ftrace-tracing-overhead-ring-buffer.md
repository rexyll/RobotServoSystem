# Linux Kernel：ftrace、tracefs 与观测开销

- 来源：Linux kernel documentation, ftrace - Function Tracer。
- URL：https://docs.kernel.org/trace/ftrace.html
- 访问日期：2026-12-04
- 核验要点：tracefs 提供事件和函数追踪、per-CPU ring buffer、buffer size/cpumask 等控制；文档指出停止 ring buffer 写入不代表 tracer 的全部开销停止。
- 本项目应用：在低开销常态监测之外，按需启用短时调度/IRQ/函数路径追踪以调查长尾和趋势异常。
- 适用边界：追踪配置会影响系统行为；需记录事件集、缓冲区、丢失计数，并对比启用/禁用时性能。
