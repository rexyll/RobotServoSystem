# 跨主机 writer ownership、lease 与 fencing 官方资料摘要（56.406）

访问日期：2026-12-16。只保存官方 URL 和本专题所需摘要，未复制标准/论文全文。

## SRC-01-1197 — Linux flock(2)

https://man7.org/linux/man-pages/man2/flock.2.html

Linux man-pages 说明 flock 锁关联 open-file description，fork/dup 所得描述符共享锁；锁在任一 duplicate 上显式 LOCK_UN 或所有关联描述符关闭时释放。独立 open() 获得的描述符独立竞争。该页还记录 Linux NFS 与 SMB/CIFS 的历史/实现差异：NFS 上 flock 被模拟为 fcntl 全文件范围锁；SMB 自 Linux 5.5 起的模拟行为会改变 advisory lock 对 I/O 的影响。不能把本机普通文件测试直接推广为所有网络文件系统锁语义。

## SRC-01-1198 — RFC 8881, NFSv4.1

https://www.rfc-editor.org/rfc/rfc8881.html

IETF 标准描述 client/server lease、锁状态失效/撤销、服务器重启后的 grace period 与 reclaim，以及租约、网络传播延迟和时钟漂移约束。它是 NFS 协议状态恢复机制的依据，不是任意外部副作用资源的通用 fencing token 规范。

## SRC-01-1199 — HashiCorp Consul sessions and distributed locks

https://developer.hashicorp.com/consul/docs/automate/session

Consul 官方说明 session 可绑定健康检查、TTL 和 lock-delay；false-positive failure detection 可能在 owner 仍存活时释放锁。lock-delay 只为旧 owner 停止请求留出缓冲，并非 bulletproof。KV sequencer 可使用 (Key, LockIndex, Session) 传递锁代际；官方同时说明 Consul lock 是 advisory，不强制客户端在写入资源前取得锁。

## SRC-01-1200 — etcd v3.6 API / API guarantees / lock references

https://etcd.io/docs/v3.6/learning/api/
https://etcd.io/docs/v3.6/learning/api_guarantees/
https://etcd.io/docs/v3.6/dev-guide/api_reference_v3/
https://etcd.io/docs/v3.6/tasks/developer/how-to-create-locks/

etcd lease 用 TTL 管理关联 key 的生命周期；keyspace 修改使用递增 revision，revision 可作逻辑时钟；distributed lock key 与 lease 绑定。etcd 默认对非 watch API 提供线性一致性，watch 的保证不同；请求超时/网络中断时，客户端可能不能确定操作是否已经提交。锁可通过 etcd transaction 保护 etcd 自己的 key-space 更新，但不会自动强制 TPM 或其他外部资源检查 ownership。

## SRC-01-1201 — The Chubby lock service for loosely-coupled distributed systems

https://research.google.com/archive/chubby-osdi06.pdf

Google 研究论文说明 sequencer 将 lock generation 绑定到客户端请求，由下游服务验证或与最近见过的 sequencer 比较；lock-delay 是为无法检查 sequencer 的旧式下游系统提供的辅助缓冲，不能替代端到端 fencing。论文资料只用于分布式锁架构概念，不把 Chubby 专有实现细节当作通用 API。

## SRC-01-1202 — Kubernetes Coordinated Leader Election and Lease

https://kubernetes.io/docs/concepts/cluster-administration/coordinated-leader-election/

Kubernetes 官方文档描述 Lease 的 holderIdentity、acquireTime、renewTime、leaseDurationSeconds、leaseTransitions，以及以 resourceVersion 乐观并发控制完成领导者竞争。该 Lease 对象是控制面 leader election 协调机制，不会自动保护 TPM、伺服驱动器或外部物理资源的命令入口。

## 本专题使用边界

这些资料用于比较本地文件锁、网络文件系统锁状态、分布式会话/租约、线性一致协调服务和下游 sequencer/fencing 的区别。未据此宣称部署了任何产品或协议，也未验证目标仓库已具备跨主机锁、fencing、网关或 TPM 设备独占能力。
