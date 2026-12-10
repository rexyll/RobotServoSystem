# Bootstrap checkpoint macOS fsync/F_FULLFSYNC持久性等级来源摘要

> 归档日期：2026-12-10；对应研究游标：56.234

## SRC-01-1084 — macOS 26.7 System Calls Manual：fcntl(2)

- URL：https://man.freebsd.org/cgi/man.cgi?manpath=macOS+26.7&query=fcntl&sektion=2
- 访问日期：2026-12-10
- 关键内容：
  - `F_FULLFSYNC`执行`fsync`语义并请求驱动器将缓存数据刷新到永久存储。
  - 手册称它排空设备队列并作为barrier；同设备此前已fsync数据在成功返回时应已持久化。
  - 手册列出的实现文件系统包括HFS、MS-DOS(FAT)、UDF及APFS。
  - 操作可能耗时较长；某些FireWire驱动器曾忽略flush请求。
  - `F_BARRIERFSYNC`提供排序barrier，但不提供等价的持久性目标。
- 本项目采用：仅macOS opt-in模式，对checkpoint临时文件描述符和rename后的父目录描述符执行`fcntl.F_FULLFSYNC`。
- 边界：不把系统调用返回成功扩大为任意驱动器/桥接器均遵守命令或真实掉电实验成功。

## SRC-01-1085 — Python Software Foundation：fcntl模块文档（Python 3.15）

- URL：https://docs.python.org/3/library/fcntl.html
- 访问日期：2026-12-10
- 关键内容：Python `fcntl.fcntl(fd, cmd, arg=0)`封装Unix fcntl系统调用；命令值依操作系统而定，若调用失败抛出`OSError`。Python常量按构建平台头文件暴露。
- 本项目采用：运行时读取`fcntl.F_FULLFSYNC`，通过`fcntl.fcntl(fd, fcntl.F_FULLFSYNC)`执行；命令缺失或调用失败均明确报错。
- 边界：标准库抽象不意味着F_FULLFSYNC可用于非macOS系统或任意Python实现。

## SRC-01-1086 — CPython source：Modules/fcntlmodule.c

- URL：https://github.com/python/cpython/blob/main/Modules/fcntlmodule.c
- 发布者：Python Software Foundation / CPython项目
- 访问日期：2026-12-10
- 关键内容：OS X-specific部分在C头文件定义`F_FULLFSYNC`时通过`PyModule_AddIntMacro`将其加入`fcntl`模块；属于条件编译暴露，而不是Python语言层面保证在所有平台存在的常量。
- 本项目采用：不硬编码命令数字；运行时仅在Darwin且`fcntl.F_FULLFSYNC`存在时开放该模式。
- 实测：本项目macOS 26.7.2 arm64 / CPython 3.15.2 runner中`fcntl.F_FULLFSYNC`可用，文件fd、目录fd及replace后的目录fd调用均返回成功，Run 48558731218。

## 项目判断

- 默认`os-fsync`保留现有行为；强刷需要调用方显式选择。
- `macos-fullfsync`覆盖checkpoint临时文件与父目录；不覆盖lock sidecar诊断元数据及CLI最终结果文件输出。
- `durability_policy`是请求方式与平台声明，受checkpoint integrity hash保护；不等于独立证据证明存储设备/掉电行为。
- 强刷新失败不回退到普通fsync。replace之前失败保留旧checkpoint；replace之后目录强刷失败沿用56.231“新文件可能可见、持久性未确认”的恢复语义。

## 归档说明

未下载或复制完整系统手册或Python文档。保存官方/项目源URL、访问日期、使用范围和不作外推的边界。
