# Python at-fork 弱引用 dispatcher 来源（56.421）

访问日期：2026-12-17。

## SRC-01-1214 — Python weakref API 与 WeakSet

官方文档：

https://docs.python.org/3.15/library/weakref.html

核对内容：
- weak reference 不会仅因被引用而保持 referent 存活。
- `weakref.WeakSet` 保存对象的弱引用，referent 不再被其他强引用持有时可被回收。
- 解引用应使用一次性 `obj = ref(); if obj is not None: ...` 模式，避免先检查存活、后再次解引用的竞态。

来源等级：E1（Python 官方文档）。

## SRC-01-1214-A — CPython v3.15.2 WeakSet iterator 实现

源码：

https://github.com/python/cpython/blob/v3.15.2/Lib/_weakrefset.py

核对 `WeakSet.__iter__()`：
- 遍历前执行 `self.data.copy()`，而非直接遍历会被 weakref cleanup 修改的原始 set。
- 每个 itemref 只解引用一次；若 referent 仍存在则 yield owner。
- 源码注释明确：iterator 会在暂停或关闭前对当前 yield 的 item 保持强引用。

该实现解释本专题中 `tuple(WeakSet)` 的强引用快照行为。它是 CPython 版本固定的实现证据，不是跨解释器 API 规范。

来源等级：E1（CPython 官方源码）。

## SRC-01-1214-B — Python 3.15 thread safety guarantees

官方文档：

https://docs.python.org/3.15/builtins/threadsafety.html

核对内容：
- set 的单项 add/remove/discard 操作在文档定义的实现中有并发安全保证。
- 集合迭代及由多个步骤组成的操作不是原子操作；并发读写共享集合应使用外部同步。
- 本专题因此在显式 owner register/unregister/snapshot 周围使用同一 dispatcher lock，但不能声称这把锁拦截了 WeakSet 自身的 weakref cleanup callback。

来源等级：E1（Python 官方文档）。

## SRC-01-1214-C — os.register_at_fork callback 范围与注销限制

官方文档：

https://docs.python.org/3.15/library/os.html#os.register_at_fork

核对内容：before 按注册逆序执行，parent/child after 按注册顺序执行；只在控制流预期返回 Python interpreter 时执行；第三方 C fork 只有显式调用相应 CPython fork hooks 才会运行；没有注销函数的方法。

来源等级：E1（Python 官方文档）。

## SRC-01-1214-D — Linux fork parent/child memory isolation

Linux man-pages：

https://man7.org/linux/man-pages/man2/fork.2.html

核对内容：fork 后 parent 与 child 运行在独立内存空间，初始内容相同；一方对内存的写入不影响另一方。与本地测试中 child-only owner 不回写 parent registry 的结果一致。

来源等级：E1（Linux man-pages）。

## 本地实验

- 脚本：`01_基础知识与术语/resources/tools/test_servo_checkpoint_lock_atfork_weakref_dispatcher.py`
- 环境：Linux x86_64 / CPython 3.13.5。
- py_compile 通过；unittest 4/4 通过，无 skip。
- 测试脚本 SHA-256：`55a392cc17cb864d1b6df242eecac41117ae55f1383c8cd1b1c2a5741334468a`。
- Git blob SHA：`bd4e20f31d47ce5bbaf903b3ff4ef188716e5afb`。
