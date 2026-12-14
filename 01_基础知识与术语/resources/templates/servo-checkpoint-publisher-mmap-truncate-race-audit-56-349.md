# Checkpoint mmap 并发 truncate 竞态审计模板（56.349）

## 环境
- Linux kernel:
- 文件系统 / mount options:
- 页大小:
- Python 版本:
- CI runner / CPU:
- 测试开始时间:

## 并发 truncate 试验
- 映射文件长度（页数）:
- 映射类型:
- 子进程试验次数:
- 每轮最大 truncate/restore 次数:
- 每轮读访问方式:
- timeout:
- 子进程 SIGBUS 次数:
- 正常完成次数:
- 每个正常轮次的 truncate_cycles / read_attempts:
- 其他退出码或异常:

| Trial | Return code | Observed result | Cycles | Read attempts | Parent classification |
|---|---:|---|---:|---:|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |

## 原子替换对照
- 替换次数:
- reader 是否持有旧 inode mapping:
- 读线程采样次数:
- 旧 mapping 最终完整内容是否一致:
- 新路径是否指向最后一代完整文件:

## 结论限制
- SIGBUS 只在隔离子进程观察。
- 正常完成不证明竞态安全，也不能作为生产实现的安全证据。
- 不将原子路径替换与原位 truncate 混为一谈。
- 不从测试结果推断生产 reader 已使用 mmap 或具备生命周期保护。
