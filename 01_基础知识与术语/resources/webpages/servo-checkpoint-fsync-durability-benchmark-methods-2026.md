# Checkpoint fsync / F_FULLFSYNC 延迟观测方法

研究游标：56.235  
适用对象：伺服电机热模型 Bootstrap checkpoint 的持久化策略  
运行平台：GitHub-hosted macOS 26 runner（结果必须记录实际 macOS 版本、架构和 Python 版本）

## 目的

比较同一临时目录内普通 `os.fsync` 与 macOS `fcntl.F_FULLFSYNC` 两种同步调用的观测延迟。该基准用于量化本次 runner 上启用强刷新请求的额外时间成本，不用于证明实际设备缓存已刷新或断电后数据必然保留。

## 操作定义

| 指标 | 操作顺序 | 计时范围 |
|---|---|---|
| 文件同步 | 创建 0600 临时文件、写入 4 KiB payload、调用同步接口 | 仅 `fsync(fd)` 或 `fcntl(fd, F_FULLFSYNC)` 调用 |
| 父目录同步 | 对临时文件执行 `os.replace`，随后同步父目录描述符 | 仅父目录描述符上的同步调用 |

两种模式按轮次交错，避免固定先后次序；每种模式先执行预热轮次，预热样本不计入统计。CI 默认每种模式、每种操作各采集 100 个有效样本，报告 p50、p95、p99、均值、最小值与最大值。百分位数按排序样本上的线性插值计算。

## 采样输出与解释

原始 JSON 由 macOS CI 作为 Actions artifact 保存，包含运行环境、预热数、有效样本数、payload大小、计时边界和各项统计。可使用 `servo-checkpoint-fsync-latency-observation-template.csv` 转录不同运行的摘要并保留环境标签。

报告应分别呈现文件同步与目录同步；不得将二者合并为一个“checkpoint latency”，也不得把单次 runner 结果推广为某一文件系统、SSD、控制器、驱动器或用户设备的普遍性能结论。p99 在样本数有限时仍有较大统计不确定性。

## 持久性语义依据

- SRC-01-1084：macOS 26.7 `fcntl(2)`，`F_FULLFSYNC`请求设备刷新缓存并排空队列；手册同时提示操作可能较慢、部分硬件可能忽略刷新请求。
- SRC-01-1085：Python `fcntl`接口，系统命令以平台头文件能力为准，调用失败抛出 `OSError`。

资源索引：`../sources.md`。本文件是项目基准方法摘要，不替代系统手册或设备厂商资料。
