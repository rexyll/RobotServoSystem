# Python os.fork、at-fork hooks 与多线程锁状态（56.415）

访问日期：2026-12-17。

## SRC-01-1209 — Python os.register_at_fork / CPython threading after-fork / Linux fork semantics

Python 官方文档：
https://docs.python.org/3.15/library/os.html#os.register_at_fork
https://docs.python.org/3.15/c-api/threads.html#cautions-about-fork

Linux man-pages：
https://man7.org/linux/man-pages/man2/fork.2.html

相关语义：
- Python at-fork callbacks 的调用点和顺序：before 逆序；after_in_parent/after_in_child 正序；典型 subprocess 不触发。
- Linux fork 后子进程仅保留调用 fork 的线程；地址空间中的 mutex/condition variable 等对象状态被复制，其他线程已消失。
- Linux man-pages 提醒：多线程进程 fork 后、execve 前，子进程受 async-signal-safe 调用范围约束；FD 在 fork 后由父子进程各持一份引用，引用同一 open-file description。
- CPython 文档说明 os.fork 会重置解释器内部必要的锁；应用/扩展自有锁仍需自行处理，直接 fork 后返回 Python 的第三方路径尤其危险。
- CPython 文档建议只在主解释器的主线程调用 fork（除非立即 exec）。

来源等级：E1（Python 3.15 官方文档、CPython 官方 C API 文档、Linux man-pages）。
本专题的锁协调测试限于 CPython os.fork + 单一应用 owner lock；不代表多库/多资源整体 fork safety。
