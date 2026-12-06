# Linux RT-mutex and Priority Inheritance

- Source ID: SRC-01-0570
- Publisher: Linux kernel documentation
- Title: “RT-mutex subsystem with PI support”
- URL: https://docs.kernel.org/locking/rt-mutex.html
- Related design documentation: https://docs.kernel.org/locking/rt-mutex-design.html
- Accessed: 2026-12-06

## Verified behavior

Linux RT-mutexes implement priority inheritance. When a higher-priority task blocks on a mutex owned by a lower-priority task, the owner temporarily inherits the effective priority of the highest-priority waiter. If that owner is itself blocked on another RT-mutex, priority inheritance can propagate along the PI chain to the next owner. The inherited priority is adjusted when waiters enter, leave, time out, or the mutex is released.

RT-mutex waiter ordering and owner PI-waiter tracking are kernel implementation details. They explain how Linux tracks the highest-priority waiter and propagates priority changes; they are not an application-level guarantee that every pthread mutex uses PI.

Linux PI futexes provide the kernel mechanism used for pthread mutexes configured with PTHREAD_PRIO_INHERIT. An ordinary mutex configured with PTHREAD_PRIO_NONE does not gain PI merely because the application runs on PREEMPT_RT.

## PREEMPT_RT boundary

PREEMPT_RT uses PI-capable sleeping lock semantics for many spinlock_t paths and threads most interrupt handlers. raw_spinlock_t and selected low-level paths retain raw spinning/non-preemptible semantics. Exact behavior depends on kernel version, architecture, configuration and driver implementation.

## Engineering limitations

- PI mitigates unbounded priority inversion caused by medium-priority preemption of a low-priority lock owner; it does not remove the high-priority wait for the critical section itself.
- PI does not shorten an overlong critical section, make blocking I/O bounded, eliminate deadlock, or fix lock-order cycles.
- Nested locks can cause transitive priority inheritance; the full lock dependency chain and maximum chain depth must be bounded.
- A mutex must actually be configured with PI and the target libc/kernel must support it. Check API return codes and the deployed implementation.
- Do not infer a bounded WCRT solely from enabling PI. Bound lock hold times, contention count, nested lock chains and all other interference.

## References

- Linux kernel RT-mutex documentation: https://docs.kernel.org/locking/rt-mutex.html
- Linux kernel RT-mutex design: https://docs.kernel.org/locking/rt-mutex-design.html
