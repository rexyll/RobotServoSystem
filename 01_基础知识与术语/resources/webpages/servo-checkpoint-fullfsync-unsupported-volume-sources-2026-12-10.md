# F_FULLFSYNC 不支持卷/设备边界：来源摘要

获取日期：2026-12-10  
适用研究：56.236，RobotServoSystem / 01.01 基本概念与定义  
用途：确认平台常量预检与目标描述符实际执行之间的差异，并限定 F_FULLFSYNC 的持久性表述。

## SRC-01-1084 — macOS 26.7 System Calls Manual: fcntl(2)

官方系统调用手册公开镜像：  
https://man.freebsd.org/cgi/man.cgi?manpath=macOS+26.7&query=fcntl&sektion=2

本次复核重点为 F_FULLFSYNC 条目（macOS 26.7 手册约第 192–202 行）：
- 定义为执行 fsync 语义后，再请求驱动器把缓冲数据刷新至永久存储设备。
- 说明其排空设备队列并充当 barrier；同设备上此前已 fsync 的数据在调用成功返回时应已持久化。
- 手册列出的文件系统实现包括 HFS、MS-DOS (FAT)、UDF 和 APFS。
- 手册同时指出操作可能耗时较长，某些 FireWire 设备曾忽略 flush 请求。

解释边界：
- “手册列出实现”不等同于对任意文件系统、网络共享、虚拟磁盘、USB/Thunderbolt 桥接或控制器的兼容性承诺。
- 系统调用成功是内核/驱动接口层证据，不是独立测得设备真实缓存行为。
- 对目标卷实际是否接受该操作，仍需由对具体描述符执行调用并检查返回结果。

## SRC-01-1085 — Python Software Foundation: fcntl

官方文档：  
https://docs.python.org/3/library/fcntl.html

`fcntl.fcntl(fd, cmd, arg=0)` 是 Unix fcntl 接口；可用命令取决于操作系统及其头文件定义；系统调用错误通过 `OSError` 报告。CPython 是否导出某个平台常量取决于构建时平台头文件。

本项目策略：
- 平台和常量预检只确认调用入口可用。
- 目标文件/父目录上的实际 `fcntl.fcntl(fd, F_FULLFSYNC)` 是运行时能力检查。
- 显式 `macos-fullfsync` 请求失败时不吞掉异常、不回退到普通 `fsync`。
- 普通 `os-fsync` 仍是默认策略；强刷新仍为显式 opt-in。

## 核验等级与归档说明

以上均为官方文档的摘要转述，未保存或再分发手册全文。SRC-01-1084、SRC-01-1085 已在章节 `resources/sources.md` 登记，本轮复用既有来源 ID，不重复分配编号。
