# Checkpoint mmap 原位截断审计模板（56.348）

## 环境
- Linux kernel:
- 文件系统 / mount options:
- 页大小:
- Python / mmap API:
- 映射类型与长度:

## 文件与映射
- 初始文件长度:
- 初始 inode (dev, ino):
- mmap 建立时间:
- 截断后的文件长度:
- 新 EOF 相对页边界的位置:

## 观测
| 访问区域 | 相对新 EOF | 预期/实测结果 | 证据 |
|---|---|---|---|
| EOF 前有效字节 | before EOF | 原内容可读 | |
| 最后一个部分页尾部 | after EOF, same page | Linux regular-file mmap zero-fill behavior | |
| 完全位于 EOF 后的整页 | beyond final partial page | SIGBUS, isolate in child | |
| 旧 inode mapping + path replace | inode unchanged, pathname changes | mapping sees old bytes; new path sees new bytes | |

## 结论限制
- 不将映射建立成功等同于 backing file 可被安全截断。
- 不将路径原子替换与原位 truncate 混为一谈。
- 记录 SIGBUS 的真实子进程退出状态；不得在主测试进程触发故障访问。
- 不从本测试推断生产 reader 已有 mmap 防护或物理空间回收时点。
