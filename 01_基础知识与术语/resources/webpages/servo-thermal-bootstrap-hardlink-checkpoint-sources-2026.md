# Bootstrap checkpoint硬链接身份校验来源摘要

> 归档日期：2026-12-10；对应研究游标：56.230
>
> 本文件保存官方来源元数据与本项目采用范围，不替代原始官方文档；未复制整页。

## SRC-01-1076 — Python官方文档

- 发布者：Python Software Foundation
- 文档：Python Library Reference，`os.stat_result` 属性 `st_nlink`
- URL：https://docs.python.org/3/library/os.html#os.stat_result.st_nlink
- 访问日期：2026-12-10
- 相关定义：`st_nlink` 是文件的硬链接数量；`os.stat()` 返回 `stat_result`。
- 本项目使用：对规范化后的checkpoint路径执行 `os.stat(..., follow_symlinks=False)`，只接受普通文件且 `st_nlink == 1`。
- 适用边界：此字段是读取时的文件系统元数据快照，不提供跨检查时段的锁定或防篡改保证。

## SRC-01-1077 — Linux man-pages

- 发布者：Linux man-pages project
- 文档：`stat(3type)`
- URL：https://man7.org/linux/man-pages/man3/stat.3type.html
- 访问日期：2026-12-10
- 相关定义：`.st_nlink` 字段包含指向该文件的硬链接数量。
- 本项目使用：为Linux/POSIX checkpoint单写者路径的硬链接别名拒绝策略提供文件状态字段依据。
- 适用边界：不据此声称NFS、SMB/CIFS、多主机共享卷或其他文件系统具有相同锁一致性；这些场景需要单独测试。

## 证据说明

本轮没有下载或复制整份文档。保留官方URL、发布者、文档名称、访问日期、关键定义、适用范围和本地摘要路径，符合来源登记规则。
