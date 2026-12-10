# 伺服电机热模型 Bootstrap checkpoint 单写者锁规范 v1

## 目的
防止多个 CLI 进程并行恢复或更新同一个增量 Bootstrap checkpoint，造成 attempt 丢失、PRNG 状态覆盖或统计结果不可复现。

## 锁对象与身份
- 对 checkpoint 路径 `P`，使用持久 sidecar `P.lock`。
- cooperating processes 必须使用相同 checkpoint 路径字符串/规范路径，并遵守本协议。
- lock 文件以 `O_CREAT | O_RDWR` 创建，权限设置为 0600。
- 不删除 lock 文件。文件存在不等于锁仍被持有；内核文件锁才是权威占用状态。

## 获取、持有和释放
1. 在读取/创建 checkpoint 之前打开 sidecar。
2. 以 `fcntl.flock(fd, LOCK_EX | LOCK_NB)` 获取非阻塞排他 advisory lock。
3. 获取失败且 errno 为 EACCES/EAGAIN/EWOULDBLOCK 时，立即中止本次运行；不得读取或修改正式 checkpoint。
4. 获取成功后写入诊断元数据：format、format_version、pid、hostname、started_at_utc、run_definition_sha256；写入后 fsync。
5. 锁覆盖 checkpoint load/create、所有 Bootstrap/profile 评估、周期保存、异常保存、完成状态保存及结果输出。
6. 所有成功/异常路径都显式 LOCK_UN 并关闭 fd；进程异常退出时由操作系统在描述符关闭后释放。
7. sidecar 保留。旧 PID 信息仅为历史诊断数据，不代表占用状态。

## 不支持/未验证边界
- Python `fcntl` 为 Unix 接口；使用 checkpoint 的持久运行仅在支持 `fcntl.flock` 的平台上可用。无 checkpoint 模式不受此限制。
- advisory lock 只约束遵守协议的参与者。手工工具或其他程序可忽略该锁。
- 未验证 NFS、SMB/CIFS、容器跨主机共享卷或多主机部署的锁一致性。
- 路径别名、符号链接或硬链接不会被主动归一化；协作者必须使用同一路径身份。
- 本协议不是分布式锁、租约或崩溃恢复协调服务。

## 诊断元数据 Schema
使用 `schemas/servo-motor-thermal-profile-bootstrap-lock-v1.schema.json`。锁文件可在释放后继续包含最后一位持有者元数据，不能用它判定锁状态。


## 端到端双进程竞争验收（56.225）
- 自动化测试通过真实CLI入口启动两个独立进程，共享同一checkpoint路径。
- Owner取得锁并将checkpoint保存为IN_PROGRESS后暂停；竞争CLI必须立即失败，不得改变checkpoint内容或预先存在的输出文件。
- Owner恢复后完成整个分析、写出结果并将checkpoint状态标记为COMPLETED。
- 该验证仅针对Linux本机文件系统上的协作进程；不覆盖NFS/SMB或多主机共享文件系统。
