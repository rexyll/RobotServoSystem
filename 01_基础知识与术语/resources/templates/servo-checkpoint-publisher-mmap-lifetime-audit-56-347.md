# Checkpoint mmap 生命周期审计模板（56.347）

## 环境
- OS / kernel:
- 文件系统 / mount options:
- Python implementation / version:
- procfs availability:
- 测试对象与文件大小:

## 对象身份与引用
- 旧 inode `st_dev/st_ino`:
- 替换前 `st_nlink`:
- 替换后 `st_nlink`:
- 映射建立时原始 fd:
- fd 关闭后 procfs fd 项:
- 存活 mapping 数量:

## 观测矩阵
| 阶段 | 旧 fd | 旧路径 | 新路径 | 旧 mapping | 证据 |
|---|---|---|---|---|---|
| 初始 | open | old inode | — | readable | |
| replace 后 | open | removed | new inode | old bytes | |
| 原 fd close 后 | closed | removed | new inode | old bytes | |
| 部分 mapping close | closed | removed | new inode | remaining mapping readable | |
| 最后 mapping close | closed | removed | new inode | closed / inaccessible | |

## 回收边界
- 是否有其他 hard link / fd / mapping / 内核引用:
- 是否测量了物理块回收（默认不作即时回收断言）:
- 文件系统特定证据:
- 不能由本次测试推出的结论:

## 结论
仅记录已观察的 OS、文件系统、映射类型和 API 语义；不要将 fd close、link count 为零或 procfs 项消失直接等同于物理空间已回收。
