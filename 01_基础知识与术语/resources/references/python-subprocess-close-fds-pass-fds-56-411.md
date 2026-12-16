# Python subprocess close_fds/pass_fds 与 flock fd 生命周期（56.411）

访问日期：2026-12-16。仅摘录本专题必要语义，不复制官方文档全文。

## SRC-01-1205 — Python 3.15 subprocess.Popen

官方文档：https://docs.python.org/3/library/subprocess.html#subprocess.Popen

POSIX 下：
- `close_fds=True` 时，在 child program 执行前关闭除标准输入/输出/错误之外的 fd；这是现代 Python Popen 默认行为。
- `close_fds=False` 时，fd 根据自身 inheritable 标志决定是否跨 exec 保留。
- `pass_fds` 是需在 child 保留的 fd 序列；只在 POSIX 支持，且任意非空 pass_fds 会强制 close_fds=True。
- Popen 允许通过 stdin/stdout/stderr 管道完成 parent/child 同步，本专题用标准流 pipe 作控制信号，不用额外 pass_fds 辅助 fd，避免干扰被测选项。

## SRC-01-1204 — Python fd inheritance / PEP 446 补充

Python 文档：https://docs.python.org/3.15/library/os.html#inheritance-of-file-descriptors
PEP 446：https://peps.python.org/pep-0446/

Python 自 3.4 起新建 fd 默认 non-inheritable。Unix fork 时仍复制文件描述符表；FD_CLOEXEC 在成功 exec 时生效。Popen 的 pass_fds 指定 fd 会在 child fork 后、exec 前设置为 inheritable，不改变 parent 的 fd inheritable 状态。

## 本专题边界

测试使用 Linux CPython 与本地 POSIX flock，只观察 exec 后程序可见的 fd 和同一 OFD 锁生命周期；不测试 Windows handle_list，不外推 macOS/其他 Python 实现，也不证明生产 CLI 的实际 Popen 参数。
