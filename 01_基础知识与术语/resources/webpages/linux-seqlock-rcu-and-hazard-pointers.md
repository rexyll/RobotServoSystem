# Linux序列计数器、RCU与Hazard Pointer资料摘要

## SRC-01-0576 — Linux sequence counters and sequential locks
URL：https://www.kernel.org/doc/html/latest/locking/seqlock.html

Linux内核文档说明seqcount读者读取开始版本、复制数据、再检查版本；写者在更新前后递增序列计数。读者若观察到写入进行中或版本变化则重试。seqcount本身不串行化多个写者，写侧需外部锁；写侧临界区还必须满足不可抢占/中断的上下文约束。读者可能反复重试，写者被实时读者打断可造成长时间自旋甚至活锁。普通seqcount不保护被读取指针指向对象的生命周期。文档还区分seqcount_t、关联锁seqcount变体、latch sequence counter和seqlock_t。

特别注意：Linux内核API基于Linux内核内存模型。不能直接将普通payload并发读写的内核seqcount示例翻译成普通C++对象访问；在标准C++中这可能构成data race/未定义行为。用户态需另行构造符合C++内存模型的原子/缓冲区/快照实现。

## SRC-01-0577 — Linux RCU Concepts
URL：https://docs.kernel.org/RCU/rcu.html

RCU将破坏性更新拆分为移除可见引用与延迟回收两阶段。删除/替换引用后，必须经过grace period，确保在旧引用仍可能被访问的读侧临界区结束后才能回收对象。RCU适合read-mostly数据结构，读侧开销较低；更新方仍需正确发布新版本、移除旧引用、等待宽限期并处理回收。宽限期完成时间受读者和内核实现影响，不能假设在伺服周期线程内有固定时限。内核RCU API语义不能不加验证地移植到用户态。

## SRC-01-0578 — Maged M. Michael, “Hazard Pointers: Safe Memory Reclamation for Lock-Free Objects”
IEEE Transactions on Parallel and Distributed Systems, Vol. 15, No. 6, June 2004, pp. 491–504.
IBM Research记录：https://research.ibm.com/publications/hazard-pointers-safe-memory-reclamation-for-lock-free-objects
开放论文副本：https://www.cs.otago.ac.nz/cosc440/readings/hazard-pointers.pdf

论文提出hazard pointer作为lock-free动态对象的安全内存回收方法：读者发布正在访问的指针并验证其仍然有效；移除节点的线程先将节点退休，只有确认没有hazard引用后才能回收。论文同时讨论hazard pointer对ABA问题的缓解。该方法仍有线程槽注册、hazard扫描、退休列表和内存占用等成本；论文中的算法进展保证不自动意味着特定工程库在目标平台的端到端实时保证。

## 工程边界

seqcount/seqlock解决一致性快照问题，不自动解决对象生命周期；RCU/hazard pointer/epoch解决延迟回收问题，但各自有读者登记、宽限期/扫描、停顿和内存积压边界。选择方案时必须同时验证数据一致性、内存安全、进展属性、容量上界和周期时限。
