# Linux flock reader / publisher 竞争与公平性审计模板

## 环境
- Kernel：
- Distribution / filesystem：
- Python：
- Commit：

## 并发矩阵

| 实验 | Reader 数量 | Writer 数量 | 阻塞队列证据 | 实际顺序 | 结果 |
|---|---:|---:|---|---|---|
| 多 reader 后一个 publisher | 3 | 1 | /proc/locks blocked WRITE | | |
| 排队 writer 后来的 reader | 1 | 1 + late reader | /proc/locks blocked WRITE | | |
| 终止排队 writer | 1 | 1 killed + 1 reader | /proc/locks blocked WRITE | | |

## 审计结论
- [ ] 区分共享锁并存和独占锁互斥。
- [ ] 验证 publisher 等待的是全部当前共享锁，而不是某一个 reader。
- [ ] 对后来 reader / 已排队 writer 的顺序只记录，不假定 FIFO。
- [ ] 将公平性、最大等待时间和 starvation 风险分别表述。
- [ ] 区分单次 / 有限轮次观察和跨内核保证。
- [ ] 不修改生产锁协议，除非获得明确决策。

## 证据
附 CI job、/proc/locks 观察、内核版本、文件系统类型和测试日志。
