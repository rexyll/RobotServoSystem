# 机器人 OT Collector file_storage 集成资料摘要

获取/核对日期：2026-12-08。此文件为资料摘要和 URL 索引，不伪装成已保存的上游手册原件。上游在线页面可能随 Collector 版本更新；实施时须固定发行版并对照 tagged source。

## 1. OpenTelemetry Collector Contrib — File Storage Extension README
URL: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/extension/storage/filestorage/README.md

- 官方组件文档标记 File Storage Extension 为 Beta，支持 Contrib 和 Kubernetes distribution。
- 当前实现通过 bbolt 在本地 filesystem 持久化状态，storage 目录需要可读写权限。
- max_size 限制每个 bbolt DB 文件；超出增长上限会产生 storage-full 写错误，不是 volume 总容量限制。
- fsync 对每次写入执行 fsync，存在持久化与性能权衡。
- create_directory 控制 storage/compaction 目录自动创建。
- recreate 在某些 bbolt panic 时重命名损坏 DB 并新建空库；这可能导致原组件状态丢失，不能称作无损自动恢复。
- compaction.on_start/on_rebound 影响磁盘空间回收、临时空间和运行期资源。
- 临时容器/Pod 文件系统重建时会丢失状态；持久卷也不能替代备份或保证耐久性。

## 2. OpenTelemetry Collector — Exporter Helper Queue Configuration
URL: https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md

- persistent sending queue 通过 sending_queue.storage 引用 storage extension。
- 配置 storage 后使用持久化队列，不是普通内存 queue。
- queue_size 的单位由 sizer 决定：requests、items 或 bytes。
- 入队遇到容量、存储空间或 I/O 错误时，数据可能无法入队并被拒绝/丢弃；需按目标版本验证 receiver/backpressure行为。
- 字段、默认值和组件稳定性必须按目标发行版重新核验。

## 3. OpenTelemetry Collector Resiliency
URL: https://opentelemetry.io/docs/collector/resiliency/

- persistent queue/file_storage 处理 Collector 崩溃/重启，但不是无限容量或跨故障域复制。
- 队列容量耗尽、磁盘故障/空间不足、下游不可用超过重试时长、错误配置等仍会造成数据丢失。
- 建议监控 exporter queue size/capacity、send failures 等指标。
- 专用消息队列具有不同的跨网络/Collector 解耦属性，但增加运维复杂度。

## 4. OpenTelemetry Collector Contrib Release v0.166.0
URL: https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.166.0

- 2026-11-24 发布；2026-12-08 发行页面将 v0.166.0 标为 Latest。
- 仓库 CI 固定此发行版，不跟随浮动 latest 标签。
- CI 下载 Linux amd64 官方归档和同名 .sha256 sidecar 并校验 SHA-256。
- 发行二进制版本检查、配置 validate 和 SIGKILL smoke 不等于生产兼容性或生产支持承诺；目标环境须独立验证架构、OS、分发版、配置和文件系统。

## 5. 上游来源 ID
- SRC-01-0949：File Storage Extension README。
- SRC-01-0950：Exporter Helper Queue Configuration。
- SRC-01-0951：Collector Resiliency。
- SRC-01-0952：Collector Contrib v0.166.0 release page。

详细摘要和获取日期同时登记于 resources/sources.md。