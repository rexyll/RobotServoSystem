# Python forkserver preload 与文件描述符继承（56.413）

访问日期：2026-12-16。

## SRC-01-1207 — Python multiprocessing forkserver preload 与 CPython 实现

官方文档：https://docs.python.org/3/library/multiprocessing.html#multiprocessing.set_forkserver_preload

CPython 实现源码：https://github.com/python/cpython/blob/main/Lib/multiprocessing/forkserver.py

官方文档说明 `set_forkserver_preload()` 会让 forkserver 主进程预先导入模块，并使这些模块已经导入的状态由 forkserver fork 出来的进程继承；调用必须发生在 forkserver 启动之前。该机制只对 forkserver 有意义。

实现核对（CPython forkserver.py，访问日期 2026-12-16）：
- `_handle_preload()` 对 preload 列表逐项执行 `__import__()`，完成后 forkserver 进入服务循环。
- 收到创建 worker 的请求时，forkserver 调用 `os.fork()`。
- child 路径调用 `_serve_one()`，关闭显式列出的 unused_fds，然后把经 Unix fd 传递接口收到的 fd 登记为 `_inherited_fds`；preload 导入时自行打开的 fd 不属于从原始 parent 传入的 fd，也不在该 unused_fds 清单内。
- 因 worker 从 forkserver 直接 fork，预加载模块打开的普通 fd 会随 fd 表复制；non-inheritable / FD_CLOEXEC 不阻止 fork 时复制。

来源等级：E1（Python 官方文档及 CPython 官方实现源码）。实现级细节仅针对核对到的 CPython 版本/代码路径；部署环境应再次对照实际 Python 版本。

## 测试与限制

测试文件：`resources/tools/test_servo_checkpoint_lock_forkserver_preload_fd_inheritance.py`。

测试在独立 Python 子解释器内运行两组场景：
1. preload 模块打开 sidecar 并取得 flock；worker fork 后仍持有相同 inode fd。杀死 forkserver 后锁仍 busy，worker 关闭 fd 后才 available。
2. preload 模块注册 `os.register_at_fork(after_in_child=...)`；worker fork 时关闭该 fd。杀死 forkserver 后锁可立即取得。

本地：Linux / CPython 3.13.5，1 个 unittest case 通过（case 内部两个独立 helper 子进程均成功）。Ubuntu FRACAS CI 结果待验收。此测试使用 CPython 私有 forkserver 状态清理隔离，不构成生产 API 建议。
