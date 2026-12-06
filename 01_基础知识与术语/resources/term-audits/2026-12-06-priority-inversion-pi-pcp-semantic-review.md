# 优先级反转、优先级继承与优先级天花板协议术语审查（2026-12-06）

## 1. 审查范围

本报告复核RBS-TERM-0963、RBS-TERM-1120（优先级反转）和RBS-TERM-1130（优先级继承），补充优先级天花板协议（PCP）定义，明确Linux RT-mutex与POSIX mutex protocol的实现边界。

## 2. 0963与1120重复判定

两条记录的中英文名称均为“优先级反转 / Priority Inversion”，定义都描述高优先级任务因低优先级任务持有共享资源而等待。现有scope不同但不足以形成两个独立技术概念，判定为同义重复。

- 保留RBS-TERM-0963为活动主条目，沿用较早ID。
- RBS-TERM-1120保留原ID、原定义、scope、来源字段和历史说明，状态改为历史映射，映射1120→0963。
- 活动related_terms及正文引用统一指向0963；历史记录中保留1120，避免破坏追溯。
- 0963定义补充锁持有者、等待者优先级关系和可能出现的无界反转条件。

## 3. 优先级反转机制

典型三任务场景：

1. 低优先级任务L先取得互斥锁M。
2. 高优先级任务H请求M并阻塞。
3. 中优先级任务X抢占L。
4. H虽然优先级最高，却因锁被L持有而无法执行；X又使L无法及时运行释放锁，造成无界优先级反转风险。

PI使锁持有者L临时继承最高等待者H的有效优先级，降低中优先级任务X持续抢占L的机会。PI不消除H对临界区剩余时间的直接等待，也不限制临界区自身长度。

## 4. 优先级继承（PI）

Linux RT-mutex在高优先级任务阻塞于低优先级owner时，临时提升owner的有效优先级；若owner继续阻塞在另一个RT-mutex上，继承可沿PI chain传播。等待者变化、超时、撤销等待和unlock会触发优先级重算/恢复。Linux PI-futex支持配置为PTHREAD_PRIO_INHERIT的pthread mutex。

关键边界：
- PI必须由相应同步原语实际提供并启用；普通PTHREAD_PRIO_NONE mutex不会自动获得PI。
- PREEMPT_RT内核的PI-capable内核锁不等于用户态所有mutex均为PI。
- PI不能消除死锁、锁顺序错误、长临界区、无界I/O、缺页或资源耗尽。
- 估算阻塞上界必须纳入临界区最长执行时间、竞争次数、嵌套锁/PI chain深度及平台实现开销。

## 5. 优先级天花板协议（PCP）与POSIX PROTECT

“Priority Ceiling Protocol”在实时调度文献中包含不同变体。POSIX mutex属性PTHREAD_PRIO_PROTECT定义了priority-protection/ceiling行为：线程持有一个或多个protect mutex时，其执行优先级至少提升至所持mutex中最高配置ceiling；这不要求当前已有更高优先级等待者。

不得把POSIX PROTECT与经典PCP、Immediate Ceiling Priority Protocol（ICPP）或Stack Resource Policy（SRP）不加区分地当作完全相同的算法。不同变体的准入规则、阻塞上界和死锁性质依其具体定义而定。若工程文档要引用“至多一次阻塞”等性质，必须引用准确协议版本并核对其所有假设。

## 6. 机器人伺服工程设计要求

- 实时周期线程尽量不获取需要等待的共享锁；优先采用单写者/多读者、预分配缓冲、双缓冲、无锁SPSC队列或不可变快照等可验证设计。
- 若必须共享互斥资源，选择目标OS实际支持的PI或适用ceiling protocol，并检查API错误码。
- 禁止在实时临界区执行日志I/O、文件/网络访问、动态内存分配、等待设备响应或不可控系统调用。
- 对每把锁登记owner线程、waiter线程、优先级、获取顺序、最长持有时间、最大竞争者数量、嵌套关系、超时/取消路径和错误恢复策略。
- 多核部署还要记录锁跨核竞争、cache-line bouncing、CPU迁移及共享内存/总线影响；PI本身不消除这些成本。
- 对EtherCAT主站循环和多轴控制线程，应明确数据交换的快照时刻、数据年龄和锁持有边界，避免控制周期内被诊断/日志线程长时间阻塞。

## 7. 验证清单

- [ ] 目标libc/kernel支持所选mutex protocol。
- [ ] mutex属性明确设置为PI/PROTECT，并检查所有返回码。
- [ ] 默认mutex未被误认为自动具备PI。
- [ ] 每个锁的最长临界区有可信上界。
- [ ] 嵌套锁顺序无环，PI chain深度有界。
- [ ] 对锁竞争、优先级提升/恢复、超时和取消路径进行trace验证。
- [ ] 在目标CPU拓扑、IRQ分配和负载下测量阻塞时间。
- [ ] 将锁阻塞上界计入任务RTA，避免与WCET/干扰项重复计数。
- [ ] 未把有限压力测试的最大阻塞值宣称为形式化上界。

## 8. 证据边界

- SRC-01-0570：Linux官方RT-mutex/PI chain实现说明。
- SRC-01-0571：POSIX mutex NONE/INHERIT/PROTECT协议接口说明。
- 本报告为官方文档研究与工程方法归纳；没有在目标机器人平台运行PI/PCP对照实验，没有验证目标libc对PTHREAD_PRIO_PROTECT的支持情况，也未进行HIL或实机验收。


## 补充：Basic PIP与经典PCP阻塞界（2026-12-06）

- 新增SRC-01-0572，引用Sha、Rajkumar、Lehoczky 1990年原始论文。经典PCP的单临界区阻塞界只适用于其原始单处理器固定优先级模型及完整资源天花板准入规则；Basic PIP不能套用该界。
- 详细内容见01.01正文56.104及resources/term-audits/2026-12-06-resource-sharing-blocking-bound-analysis.md。


## 补充：Basic PIP独立术语（2026-12-06）

- 新增RBS-TERM-1207“基本优先级继承协议 / Basic Priority Inheritance Protocol”，来源SRC-01-0572及Linux RT-mutex实现资料SRC-01-0570。
- 1130继续表示优先级继承机制/接口的通用概念；1207表示Sha等人论文中形式化定义的Basic PIP协议，二者不是重复词条。
- 1206表示经典PCP/优先级天花板协议族。Basic PIP可能出现多个资源/临界区阻塞；经典PCP的单临界区阻塞界仅在原论文单处理器模型及完整天花板准入规则下成立。
