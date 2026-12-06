# 2026-12-06 实时无锁数据交换与并发同步机制审查

## 范围
审查56.105涉及的非阻塞算法进展保证、队列生产者/消费者模型、C++原子内存序、seqcount/seqlock、RCU、ABA及安全内存回收，并将其映射到机器人伺服/EtherCAT周期数据通道。

## 关键语义审查
1. Wait-free要求每个操作在有限自身步骤内完成；lock-free只保证系统整体有进展，不能保证特定线程不饥饿；obstruction-free要求无竞争干扰时完成。
2. SPSC/MPSC/SPMC/MPMC是并发端点数量模型，不是实时性等级。队列是否lock-free需结合具体实现、分配策略和目标原子类型判断。
3. C++ relaxed不建立payload同步；release/acquire必须通过同一原子同步对象形成有效读写关系。不能用硬件架构经验替代C++ happens-before证明。
4. std::atomic<T>可能使用锁；is_lock_free/is_always_lock_free只核验实现属性，不证明固定时延或deadline。
5. Linux seqcount/seqlock读者可重试；写侧串行化和不可抢占条件必须满足。高优先级读者打断写者可能造成活锁风险。
6. Linux内核seqcount不能直接复制为普通C++非原子payload并发读写；这可能构成C++ data race。
7. RCU、hazard pointer和epoch用于对象生命周期/延迟回收，不是普通原子指针的替代拼写；宽限期、线程停顿、扫描和retired对象积压必须纳入资源上界。
8. ABA可由tagged pointer、hazard pointer等方法缓解，但必须分析计数回绕、地址复用、内存回收和硬件宽原子支持。
9. lock-free不代表无缓存争用、无伪共享、固定WCET或无deadline miss。

## 术语数据治理
新增RBS-TERM-1208～1219共12条：lock-free、wait-free、obstruction-free、SPSC、MPSC、SPMC、MPMC、sequence lock、RCU、ABA问题、hazard pointer、C++内存序。经CSV关键词检索未发现现有活动条目与上述主术语构成明显同义重复；本轮不创建历史映射，不删除/重编号既有ID。epoch-based reclamation在正文中作为回收方案说明，暂不单独建词条，待取得更直接的权威定义来源后再决定。

## 资源与证据
- SRC-01-0573：Boost.Lockfree官方文档，进展保证与队列并发拓扑。
- SRC-01-0574：cppreference C++ memory_order解释。
- SRC-01-0575：cppreference atomic lock-free属性查询。
- SRC-01-0576：Linux内核sequence counters/seqlocks官方文档。
- SRC-01-0577：Linux内核RCU概念文档。
- SRC-01-0578：Michael 2004 hazard pointers同行评审论文及IBM研究记录。
- 资料摘要存放于resources/webpages/nonblocking-progress-and-cpp-atomics.md与resources/webpages/linux-seqlock-rcu-and-hazard-pointers.md。

## 机器人伺服应用审查
周期线程优先使用固定容量、预分配、所有权明确的数据通道；每个通道需定义满/空策略、最大数据年龄、过期命令处理和降级行为。状态快照应带cycle counter/时间戳；多轴数据一致性不能只靠各线程“读取成功”判断。后台配置更新应先构造完整快照，再在周期边界有界切换；旧快照回收不得进入周期关键路径。

## 验证状态与限制
本轮仅完成公开资料研究、术语治理和文档落盘。未在目标机器人控制器/目标CPU运行队列基准，未执行ThreadSanitizer、模型检查、WCET/WCRT证明、deadline压力测试、EtherCAT HIL或机器人实机验收。后续应按目标编译器/标准库/CPU和内核版本验证atomic lock-free属性、数据竞争、重试/队列上界、回收积压与周期deadline。
