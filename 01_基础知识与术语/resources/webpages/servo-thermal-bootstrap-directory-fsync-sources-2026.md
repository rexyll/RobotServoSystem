# Bootstrap checkpoint目录fsync故障与恢复来源摘要

> 归档日期：2026-12-10；对应研究游标：56.231
>
> 本文件保存官方来源元数据与项目采用范围，不替代原始官方文档。

## SRC-01-1078 — Linux man-pages：fsync(2)

- 发布者：Linux man-pages project
- 文档：Linux man-pages，`fsync(2)`
- URL：https://man7.org/linux/man-pages/man2/fsync.2.html
- 访问日期：2026-12-10
- 关键定义：`fsync(fd)`将指定文件的修改数据和元数据同步到存储设备；但仅对文件调用fsync不一定同步包含该文件的目录项，需要另行对目录描述符执行fsync。
- 本项目采用：checkpoint临时文件先flush+fsync，执行os.replace后再对父目录文件描述符fsync。
- 风险边界：目录fsync失败意味着程序不能确认目录项持久性；应用层EIO注入不能替代真实掉电或硬件缓存测试。

## SRC-01-1079 — Python官方文档：os.fsync

- 发布者：Python Software Foundation
- 文档：Python Library Reference，`os.fsync(fd)`
- URL：https://docs.python.org/3/library/os.html#os.fsync
- 访问日期：2026-12-10
- 关键定义：强制将文件描述符关联文件写入磁盘；Unix上调用本机`fsync()`；缓冲文件对象需要先flush再调用。
- 本项目采用：解释Python checkpoint实现中`os.fsync`与底层同步调用的关系，并区分临时文件描述符和目录描述符。

## 证据与归档说明

本轮未下载/复制完整网页。保存官方URL、发布者、文档名称、访问日期、关键定义、项目用途和不能外推的边界，供后续核对。
