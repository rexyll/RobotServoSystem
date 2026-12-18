# 56.435 来源摘要：持久化检查点与控制器恢复

## SRC-01-1247 — ROS 2 Design: Managed nodes / lifecycle
https://design.ros2.org/articles/node_lifecycle.html
管理节点采用 Unconfigured、Inactive、Active、Finalized 主状态及显式 transition；外部 supervisor 负责管理与错误恢复。本文借用其“进程生命周期与应用执行状态分离”的设计思想，不把 ROS lifecycle 当作运动状态或硬件安全机制。

## SRC-01-1248 — ROS 2 Documentation: Managed nodes
https://docs.ros.org/en/rolling/Tutorials/Demos/Managed-Nodes.html
用于 lifecycle node 初始化、配置、激活、停用与错误恢复的官方使用说明。其 hardware node 场景说明资源生命周期可受控，但不提供通用运动恢复协议。

## SRC-01-1249 — SQLite Write-Ahead Logging
https://www.sqlite.org/wal.html
WAL 通过追加 commit record 提交事务，checkpoint 将 WAL 内容回写数据库主文件；WAL 需要同机共享内存，不能用于网络文件系统。数据库 checkpoint 与伺服轨迹 checkpoint 是不同概念。

## SRC-01-1250 — SQLite PRAGMA synchronous
https://www.sqlite.org/pragma.html#pragma_synchronous
WAL + FULL 在每个事务提交后执行额外 WAL sync，增强断电后事务持久性；NORMAL 可能丢失最近提交的事务持久性。实际保证仍依赖 VFS、操作系统、文件系统和存储硬件诚实履行同步语义。

## SRC-01-1251 — SQLite Atomic Commit
https://www.sqlite.org/atomiccommit.html
说明数据库内部事务的原子提交机制。其保证范围是 SQLite 管理的数据库文件，不涵盖外部设备动作、总线消息或物理运动。

## SRC-01-1252 — PLCopen Motion Control Part 1, Version 2.0
https://plcopen.org/system/files/downloads/plcopen_motion_control_part_1_version_2.0.pdf
用于轴状态机与运动功能块抽象的标准背景。轴状态抽象不能直接推断底层驱动器实现、掉电位置保留或跨轴恢复语义。

访问日期：2026-12-18。上述来源摘要归档于本文件；未下载/复制受版权保护的完整文档。
