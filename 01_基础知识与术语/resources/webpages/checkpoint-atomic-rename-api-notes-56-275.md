# Checkpoint 原子替换 API 摘要（56.275）

- 主题：跨平台文件名替换、独占重命名与路径解析原语。
- 获取/核验日期：2026-12-12。
- 说明：本文件是对官方在线 API 文档的本地技术摘要，不是官方手册全文副本；具体行为、支持的文件系统和版本应以原始文档及目标平台实测为准。

## Linux

### renameat2(2)

原始资料：https://man7.org/linux/man-pages/man2/renameat2.2.html

- `RENAME_NOREPLACE`：当目标路径已存在时失败；它表达的是“目标必须不存在”，不是“目标必须仍是给定 device/inode”。
- `RENAME_EXCHANGE`：原子交换两个目录项；API没有调用者预期的目标 inode 参数。
- 部分文件系统对特定标志的支持存在版本差异。

### openat2(2)

原始资料：https://man7.org/linux/man-pages/man2/openat2.2.html

- `RESOLVE_BENEATH`与`RESOLVE_NO_SYMLINKS`可约束相对目录FD的路径解析，适用于限制路径越界和符号链接跟随。
- 这类标志约束路径解析阶段，不为后续另一个 rename 操作提供目标 inode compare-and-swap。

## macOS

Apple capability references：

- https://developer.apple.com/documentation/foundation/urlresourcekey/volumesupportsexclusiverenamingkey
- https://developer.apple.com/documentation/foundation/urlresourcekey/volumesupportsswaprenamingkey

`renameatx_np(2)` semantics reference：

- https://www.manpagez.com/man/2/renamex_np/osx-10.12.3.php

- `RENAME_EXCL`：在支持的卷上，目标已存在时返回 EEXIST。
- `RENAME_SWAP`：在支持的卷上交换源和目标目录项。
- Apple 的 Foundation 文档提供卷能力键以查询 exclusive rename / swap rename 支持情况；不能假定所有文件系统都支持这些操作。
- 上述操作不含调用者期望旧 File ID 的条件参数。

## Windows

原始资料：https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-replacefilew

- `ReplaceFileW`通过被替换文件名与 replacement 文件名完成替换，并支持备份文件及部分属性/ACL合并行为。
- 文档说明结果文件的 File ID 与 replacement 文件相同。
- 函数签名没有调用者期望旧 File ID 的前置条件参数。

## 对 RobotServoSystem checkpoint 的含义

- POSIX sidecar `flock`仍是协作写入者之间的互斥机制。
- pinned dirfd保护目录对象绑定，不能把 basename 最后 stat 与 replace 组合成 inode CAS。
- 如需抵御绕过 advisory lock 的写入者，必须依靠写入者隔离/单写入者服务或具备条件更新能力的存储系统；不要把 `RENAME_EXCHANGE`加一次回滚误认为通用解决方案。
- 本摘要仅支持 API 契约分析；没有实现 Windows 原生锁，也没有验证 NFS/SMB、所有文件系统或目标部署机器。
