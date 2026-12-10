# Bootstrap checkpoint真实macOS目录fsync验证来源摘要

> 归档日期：2026-12-10；对应研究游标：56.233

## SRC-01-1082 — macOS 26.7 Manual Pages：fsync(2)

- 文档：macOS 26.7 System Calls Manual，`fsync(2)`
- URL：https://man.freebsd.org/cgi/man.cgi?apropos=0&manpath=macOS+26.7&query=fsync&sektion=2
- 访问日期：2026-12-10
- 文档内容：macOS系统调用手册说明`fsync`同步文件描述符关联对象的内存修改与属性，并提醒设备可能继续缓存或重排写入；对于需要更强设备刷新保证的应用，macOS提供`F_FULLFSYNC`请求驱动器刷新缓冲数据。
- 项目用途：区分macOS目录fsync syscall可执行性与更强的设备/掉电持久性保证。当前实现只使用Python`os.fsync`，没有使用`F_FULLFSYNC`。
- 边界：本次真实runner上的fsync成功只证明被测环境系统调用成功，不是突然断电或SSD控制器缓存验证。

## SRC-01-1083 — GitHub Docs：GitHub-hosted runners reference

- 发布者：GitHub
- URL：https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- 访问日期：2026-12-10
- 文档内容：公开仓库可使用的标准runner表列出`macos-26`，其为Apple Silicon arm64 runner；该文档亦说明公开仓库标准GitHub-hosted runner使用免费且不限量。
- 项目用途：选择`macos-26`作为真实Darwin平台专项CI runner，而不是用Linux模拟或依赖浮动的latest标签。
- 本次运行观测：macOS 26.7.2、arm64、Python 3.15.2、O_DIRECTORY可用、fcntl.flock可用；临时目录描述符的目录fsync成功。
- 边界：GitHub runner规格不等于每次作业固定物理硬件；本次测试不能代表用户部署机器或其他文件系统。

## 归档说明

未下载或复制完整手册页面。保存文档名称、提供方、URL、访问日期、关键事实、适用范围及项目采用边界。
