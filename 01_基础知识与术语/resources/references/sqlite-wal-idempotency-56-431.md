# SQLite/WAL 持久化幂等账本来源摘要（56.431）

获取日期：2026-12-17

## 1. SQLite Write-Ahead Logging
- 官方文档：https://www.sqlite.org/wal.html
- 本地引用用途：WAL 提交记录、checkpoint、并发读写、WAL 文件与共享内存文件；WAL 要求同一主机进程协作，不支持网络文件系统。
- 关键边界：checkpoint 是将 WAL 内容回写主数据库的维护过程，不应被误认为业务事务提交本身。

## 2. SQLite PRAGMA synchronous
- 官方文档：https://www.sqlite.org/pragma.html#pragma_synchronous
- 本地引用用途：FULL/NORMAL/OFF 在 WAL 下的同步与持久性差异。WAL + FULL 在每次事务提交时额外同步 WAL；NORMAL 仍保持一致性，但系统崩溃或断电后最近提交可能回滚。
- 关键边界：数据库配置不能替代对 VFS、文件系统、存储设备 flush 实现的验证。

## 3. SQLite Atomic Commit
- 官方文档：https://www.sqlite.org/atomiccommit.html
- 本地引用用途：SQLite 原子提交机制与同步屏障的背景解释。
- 关键边界：原子提交仅适用于 SQLite 所管理的事务范围，不覆盖电机、现场总线、RPC 或其他数据库中的外部副作用。

本摘要保留官方链接与研究要点，不复制 SQLite 文档全文。
