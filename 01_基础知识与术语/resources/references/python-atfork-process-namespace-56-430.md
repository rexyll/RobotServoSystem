# 56.430 — 来源摘要：Python at-fork 与多线程 fork 边界

获取日期：2026-12-17

## 官方资料

1. Python 3.15.3 — os.fork / os.register_at_fork  
   https://docs.python.org/3/library/os.html#os.register_at_fork  
   官方文档定义 before、after_in_parent、after_in_child 回调；普通 subprocess 不触发这些回调；第三方 C 代码直接 fork 若不调用 PyOS_* hooks，不能保证 Python 回调执行；没有公开注销接口。文档还警告 Python 3.12 起，在可检测到多线程时 os.fork() 会触发 DeprecationWarning，并指出 POSIX 多线程 fork 可能导致解释器/分配器锁问题。

2. Python 3.15.3 — threading.Lock  
   https://docs.python.org/3/library/threading.html#lock-objects  
   primitive Lock 的互斥和 acquire/release 语义用于本模型 before / after_in_parent 的锁管理；child 不复用继承锁，而是建立新锁。该策略仅保护模型自己的状态，不证明解释器或第三方扩展 fork-safe。

## 实验边界

- 真实 os.fork() 测试在 Linux/POSIX runner 上执行；子进程通过 pipe 回传状态并由 waitpid 回收。
- (pid, fork_generation, operation_id) 是进程内诊断身份，不是全局持久唯一 ID。
- child 清空活动操作与 replay cache 是本模型策略，不会回滚 fork 前父进程已产生的外部副作用。
- 不把 at-fork callback 语义外推到 subprocess、exec 后进程、第三方 C 扩展或机器重启。
- 本专题不测量性能，不验证生产伺服、checkpoint lock、TPM witness、HIL 或实时性。
