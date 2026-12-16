# Python multiprocessing start methods 与 fd/flock 生命周期（56.412）

访问日期：2026-12-16。

## SRC-01-1206 — Python 3.15 multiprocessing contexts

官方文档：https://docs.python.org/3.15/library/multiprocessing.html#contexts-and-start-methods

- **fork**：调用 os.fork；子进程在启动时近似父进程副本，所有 parent resources 被继承。FD_CLOEXEC 不改变 fork 时复制文件描述符表的事实。
- **spawn**：启动新的 Python 解释器；只继承运行 process.run 所需的资源，无关 fd/handle 不继承。
- **forkserver**：由独立 forkserver 按请求 fork worker；官方说明不会继承无关资源。
- Python 3.14 起 POSIX 默认 start method 改为 forkserver；应用应使用 multiprocessing.get_context() 明确需求，而非依赖默认。
- multiprocessing 与 ProcessPoolExecutor 用户应允许调用者提供 context；不同 context 的同步对象可能不兼容。

## 本专题验证边界

测试显式调用 get_context('fork'/'spawn'/'forkserver')，仅对 Linux/CPython 结果作验收；不把 Python 文档的跨平台描述直接当作所有 Python/OS 组合的实测结果，也不测试手工传递 fd 的情况。
