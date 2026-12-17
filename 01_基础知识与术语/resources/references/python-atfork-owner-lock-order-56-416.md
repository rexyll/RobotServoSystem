# Python at-fork 多 owner 锁顺序参考（56.416）

访问日期：2026-12-17。

本专题复用已登记来源：
- **SRC-01-1208** — Python `os.register_at_fork` callback registration and execution order。官方文档：https://docs.python.org/3.15/library/os.html#os.register_at_fork。before 回调逆序执行；after_in_parent/after_in_child 正序执行；典型 subprocess 不触发。
- **SRC-01-1209** — Python/CPython multithreaded fork lock cautions and Linux fork behavior。官方文档：https://docs.python.org/3.15/c-api/threads.html#cautions-about-fork；Linux man-pages：https://man7.org/linux/man-pages/man2/fork.2.html。多线程 fork 后只有调用线程存活；CPython 修复解释器自身锁，应用自有锁需单独协调。

本专题没有引入新的外部事实来源或新的 SRC ID；通过确定性双锁测试把上述调用顺序映射到普通 A→B 锁序及 at-fork before/after 锁序。
