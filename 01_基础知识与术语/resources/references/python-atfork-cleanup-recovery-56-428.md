# 56.428 — 来源摘要：分段清理异常恢复与队列状态提交

获取日期：2026-12-17

## 官方资料

1. **Python 3.15 collections.OrderedDict**  
   https://docs.python.org/3.15/library/collections.html#collections.OrderedDict  
   OrderedDict.popitem(last=False)按 FIFO 顺序返回并删除键值对；move_to_end()可调整既有键顺序。本专题沿用有序 token 队列，但在故障安全路径采用“先 peek、发布 in-flight、再按 token pop”的次序，不依赖一次 pop 后再临时分配恢复节点。

2. **Python 3.15 threading.Lock**  
   https://docs.python.org/3.15/library/threading.html#lock-objects  
   primitive lock 的 acquire/release 语义用于解释 registry 状态转换需要外部同步。本专题在 lock context 内完成队列、entry、in-flight 和 cursor 的多步变更；异常退出由上下文管理器释放锁。

3. **Python 3.15 Thread Safety Guarantees**  
   https://docs.python.org/3.15/builtins/threadsafety.html  
   官方线程安全文档区分单次容器操作与包含多次访问的复合操作；后者不能仅凭单次 dict 操作的安全性获得原子性。本专题将多个队列和 registry 的联合不变量放在同一把显式锁下维护。

4. **Python 3.15 MemoryError**  
   https://docs.python.org/3.15/builtins/exceptions.html#MemoryError  
   官方文档指出内存耗尽后解释器未必能够完全恢复。因此本专题故障注入证明的是所列检查点发生可恢复异常时的状态机行为，不构成真实 OOM、分配器损坏或不可恢复进程状态的保证。

5. **Python 3.15 C API：Cautions about fork()**  
   https://docs.python.org/3.15/c-api/threads.html#cautions-about-fork  
   fork 后只有调用线程继续存在，应用自有锁和状态必须自行协调。该来源限定适用边界：本专题测试的是进程内 registry lock / queue recovery，不等于真实 fork callback、child lock reset 或多线程 fork 安全验证。

## 研究与实验边界

- 使用 Python 标准库 OrderedDict、threading.Lock、weakref 的官方说明，不复制受版权保护的其他资料。
- 本地使用 one-shot fault hook 在清晰的状态转换边界抛出 InjectedFault；没有强制耗尽真实内存，也没有模拟解释器/分配器损坏。
- 故障矩阵是确定性恢复矩阵，不是性能基准；不据此推断墙钟延迟、硬实时能力或生产锁持有时间。
- 没有进行真实 os.fork()、HIL 或物理伺服验证。