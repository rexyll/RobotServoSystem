# FD_CLOEXEC 与 Python fork/exec 文件描述符继承官方资料摘要（56.410）

访问日期：2026-12-16。仅记录本专题所需规则，不复制手册或文档全文。

## SRC-01-1203 — Linux F_GETFD/F_SETFD and FD_CLOEXEC

https://man7.org/linux/man-pages/man2/f_getfd.2const.html

Linux fcntl F_GETFD/F_SETFD 操作读取/设置 descriptor flags。FD_CLOEXEC 置位时，成功 execve 会自动关闭该文件描述符；清除时文件描述符会在 execve 后保持打开。若 execve 失败，fd 不会因此关闭。本专题使用 F_GETFD 检查该标志，并用成功 execv 后的新解释器验证 fd 是否继续引用原 sidecar inode。

## SRC-01-1204 — Python os file descriptor inheritance

https://docs.python.org/3.15/library/os.html#inheritance-of-file-descriptors
https://peps.python.org/pep-0446/

Python 文档说明：自 Python 3.4 起，Python 创建的 fd 默认 non-inheritable；Unix 上 non-inheritable fd 仍会在 os.fork() 时继承，但会在 exec 新程序时关闭。subprocess 的 close_fds/pass_fds 是独立的关闭/传递策略。本专题采用 os.fork()+os.execv()，隔离验证操作系统的 FD_CLOEXEC 行为，不把 subprocess 的额外 fd 清理误认为 CLOEXEC 效果。

## 使用边界

本资料说明 Linux/POSIX 与 Python Unix fd 生命周期；不推论 Windows HANDLE inheritance、macOS 锁语义，也不表明生产 checkpoint CLI 使用特定 fork/exec 模式。结合 SRC-01-1197 flock(2) 理解：exec 关闭一个继承 fd 只是释放引用；若同 OFD 仍有其他引用，flock 仍保持。
