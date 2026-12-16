# Python at-fork 回调顺序与文件描述符复用（56.414）

访问日期：2026-12-16。

## SRC-01-1208 — Python os.register_at_fork 与 Linux FD open/close 语义

Python 官方文档：
https://docs.python.org/3.15/library/os.html#os.register_at_fork

Linux man-pages：
https://man7.org/linux/man-pages/man2/open.2.html
https://man7.org/linux/man-pages/man2/close.2.html

官方语义摘要：
- `os.register_at_fork` 的 `before` 回调逆序调用；`after_in_parent` 与 `after_in_child` 按注册顺序调用。
- 该 API 没有注销回调的公开接口。
- 典型 subprocess 启动不会执行这些 Python 回调，因为子进程不会返回 Python 解释器。
- Linux `open()` 成功返回的 FD 是当前进程最小的未使用整数。
- Linux `close(fd)` 使该 FD 不再引用原文件，并且该编号可被后续 open/dup 等操作复用。

来源等级：E1（Python 官方文档、Linux man-pages）。
本专题测试仅验证 Linux / CPython 3.13.5；不将单一系统结果外推为所有 POSIX 平台的全部实现细节。
