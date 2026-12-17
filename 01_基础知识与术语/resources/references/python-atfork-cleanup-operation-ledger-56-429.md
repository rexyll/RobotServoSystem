# 56.429 — 来源摘要：清理批次操作身份、锁与 replay 语义

获取日期：2026-12-17

## 官方资料

1. **Python 3.15.3 threading.Lock**  
   https://docs.python.org/3/library/threading.html#lock-objects  
   原始资料说明 primitive lock 的 acquire/release 状态转换，支持上下文管理协议；多个线程等待时，哪个线程先获得锁没有定义。本专题以单锁实现串行化，但不从互斥性推导等待公平性或实时延迟保证。

2. **Python 3.15.3 Thread Safety Guarantees**  
   https://docs.python.org/3/builtins/threadsafety.html  
   官方资料明确区分单次容器操作与多次访问组成的复合操作；check-then-act、读改写和迭代等复合逻辑不能仅依靠单个 dict/list 操作的线程安全性保证原子性。本专题将活动操作、progress、完成缓存和 cursor 作为联合状态，在应用锁下构造新状态并通过单次引用替换发布。

3. **Python 3.15.3 os.register_at_fork**  
   https://docs.python.org/3/library/os.html#os.register_at_fork  
   官方资料定义 before / after_in_parent / after_in_child 回调时序，说明典型 subprocess 不触发这些回调，且没有 unregister callback 的公开接口。本专题只定义进程内操作 ledger，不将其 replay 语义外推为 fork、exec 或进程崩溃后的持久语义。

## 研究与实验边界

- operation ID、active operation、bounded replay cache、high-water mark 和过期 ID 拒绝策略均为应用层模型设计，不是 Python 标准库提供的幂等 API。
- 官方资料只支撑互斥、容器复合操作同步及 at-fork 适用边界；状态机正确性由本地确定性单元测试支持。
- 15 项本地测试运行于 Linux x86_64 / kernel 6.18.64 / CPython 3.13.5；远程 CI 应单独核验对应 runner 的 Python 版本和测试结果。
- 本地模型不执行真实 OS fork，不模拟真实 OOM，不测量性能，也不修改生产伺服或 checkpoint 实现。
- 不镜像 Python 官方文档全文；保留官方 URL、获取日期和相关要点，供后续核验。
