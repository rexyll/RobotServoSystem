# Linux clock_nanosleep：绝对时间与周期漂移控制

- 官方资料：https://man7.org/linux/man-pages/man2/clock_nanosleep.2.html；https://www.kernel.org/pub/linux/docs/man-pages/
- 访问日期：2026-12-05。
- 核心内容：clock_nanosleep支持CLOCK_MONOTONIC等时钟以及TIMER_ABSTIME绝对截止时间。绝对时间等待适合周期任务按deadline推进，可避免重复相对sleep导致的累积漂移；系统调用返回后仍可能存在调度延迟，信号可导致EINTR。
- 工程映射：以单调时钟建立next_deadline += period的周期基准；处理EINTR；统计实际唤醒时刻与deadline的偏差；若错过deadline，应按明确策略跳过/追赶/进入降级，不能把周期基准重置为now而掩盖长期漂移。
- 限制：绝对定时只减少相对等待累积漂移，不保证精确唤醒，也不能替代实时调度和执行时间预算。
- 核验等级：E1（Linux man-pages项目）。
