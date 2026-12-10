# Bootstrap checkpoint跨平台目录fsync回退来源摘要

> 归档日期：2026-12-10；对应研究游标：56.232  
> 本文件保存官方来源元数据与项目采用范围，不替代原始官方文档。

## SRC-01-1080 — Python官方文档：os.O_DIRECTORY及os.open

- 发布者：Python Software Foundation
- 文档：Python Library Reference，`os.O_DIRECTORY`、`os.open(path, flags, mode)`
- URL：https://docs.python.org/3/library/os.html#os.O_DIRECTORY
- 访问日期：2026-12-10
- 关键定义：`O_DIRECTORY`属于扩展常量，并非所有C库都提供；`os.open`使用平台提供的文件打开标志并返回文件描述符。
- 本项目采用：将`O_DIRECTORY`当作可选增强标志，通过`getattr(os, "O_DIRECTORY", 0)`回退，避免把常量存在与否当作是否执行目录fsync的开关。
- 不能外推：该API文档不证明所有文件系统和挂载配置均接受对目录描述符执行fsync。

## SRC-01-1081 — Python官方文档：os.fstat与stat.S_ISDIR

- 发布者：Python Software Foundation
- 文档：Python Library Reference，`os.fstat(fd)`；`stat.S_ISDIR(mode)`
- URL：https://docs.python.org/3/library/stat.html#stat.S_ISDIR
- 相关API：https://docs.python.org/3/library/os.html#os.fstat
- 访问日期：2026-12-10
- 关键定义：`os.fstat`获取指定文件描述符关联对象的状态；`stat.S_ISDIR`根据mode判断对象是否为目录。
- 本项目采用：在没有`O_DIRECTORY`的回退路径中，对实际打开的描述符做类型检查；若非目录则抛出`ENOTDIR`，不调用目录fsync。
- 不能外推：描述符类型核验只验证其对象为目录，不证明存储设备或文件系统提供掉电持久性。

## 项目判断

- `O_DIRECTORY`是可选平台扩展，不应控制是否执行父目录fsync。
- `O_RDONLY`打开后再通过`fstat`检查目录类型，是本项目对缺少可选标志时的保守实现回退。
- 目录`fsync`本身如返回错误，仍然失败退出；不静默忽略。
- 56.232仅在GitHub-hosted Linux runner上用模拟缺少标志的方法验证回退；其他Unix平台和文件系统能力待实测。

## 归档说明

未下载/复制完整Python文档。保存官方URL、发布者、API名称、访问日期、关键定义、项目采用理由和不可外推边界供后续核对。
