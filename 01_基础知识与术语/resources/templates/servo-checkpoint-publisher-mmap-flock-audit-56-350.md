# Checkpoint mmap / flock 生命周期审计模板（56.350）

## 环境
- Linux kernel:
- 文件系统 / mount options:
- Python:
- flock API:
- 页大小:
- Runner / CPU:

## 合作式锁协议
- reader fd 的 dev/ino:
- reader 共享锁获得时间:
- mmap 建立/关闭时间:
- publisher 独占锁首次尝试结果:
- reader 释放锁时间:
- publisher 实际获得独占锁时间:
- truncate 执行时间及前后 st_size:
- 进程退出状态:

## 绕过锁协议
- reader 是否持 LOCK_SH:
- publisher 是否调用 flock:
- publisher truncate 前后 st_size:
- reader 子进程退出码:
- 是否观察到 SIGBUS:
- stdout / stderr 证据:

## 路径原子替换和 inode 锁身份
- 旧 inode dev/ino:
- 新 inode dev/ino:
- 旧 inode 别名上的 LOCK_EX | LOCK_NB 结果:
- 新路径上的 LOCK_EX | LOCK_NB 结果:
- os.replace 是否改变旧 inode 长度:

## 结论限制
- Advisory lock 只约束遵守同一约定的参与者。
- 锁对象身份不能仅用 pathname 描述；记录 dev/ino。
- flock 不等同于 fcntl record lock / OFD lock。
- 不据本测试声称生产 reader 已实现锁生命周期保护。
