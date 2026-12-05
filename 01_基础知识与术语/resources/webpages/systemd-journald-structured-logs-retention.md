# systemd-journald：结构化日志、时间与限流

- 官方资料：https://www.freedesktop.org/software/systemd/man/latest/journalctl.html；https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html
- 版本：systemd在线手册；访问日期：2026-12-05。
- 核心内容：journalctl支持按字段过滤、JSON/verbose/export等输出形式，并提供wall-clock、Unix和monotonic等时间显示；journald配置涉及存储方式、空间限制和按服务限流。日志限流会丢弃超出阈值的消息，并产生丢弃提示。
- 伺服系统映射：Linux控制器可将服务启动/停止、配置加载、驱动连接、通信状态变化、故障恢复和系统事件写入journal；通过结构化字段关联service、PID、设备、轴、run_id和错误类别。
- 边界：journald的持久化、轮转、限流和字段行为取决于systemd版本与配置。限流可能丢失关键故障上下文，必须监控丢弃情况；wall-clock可能受校时影响，跨事件排序宜同时保留单调时钟/序列号。日志写入不能阻塞实时线程。
- 核验等级：E1（freedesktop/systemd官方手册）。
