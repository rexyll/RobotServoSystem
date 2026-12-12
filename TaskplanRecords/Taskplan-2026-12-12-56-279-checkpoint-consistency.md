# 2026-12-12 56.279 checkpoint持久化一致性复核补充

## 复核范围
- 生产实现：`01_基础知识与术语/resources/tools/servo_motor_thermal_profile_bootstrap_precision.py`
- 增量算法：`01_基础知识与术语/resources/tools/servo_motor_thermal_profile_bootstrap.py`
- 正式回归：`01_基础知识与术语/resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`
- 分支：`main`
- 复核HEAD：`7cf1cf895d4257903bc684b896d26b1fa1699a1d`

## 已确认的提交一致性顺序
- `calibrate_profile_likelihood_thresholds_incremental`对每个bootstrap replicate先完成模拟与拟合，随后将attempt追加到`attempt_records`，再将同一随机生成器的`getstate()`写入该replicate state的`rng_state`，最后才调用`progress_callback(replicate_state)`。
- CLI回调将完整cache对象挂入checkpoint的`replicate_cache`；达到`--checkpoint-every-replicates`间隔后，以一次JSON快照执行原子发布。checkpoint payload同时包含attempt记录和PRNG状态，不存在两个独立文件/事务分别提交这两个字段的设计。
- 原子保存顺序为：在同目录创建唯一临时文件、完整write、同步临时文件、close、核验父目录和目标原始inode、dirfd相对replace、同步父目录；replace之前失败时旧checkpoint应保持，replace之后目录同步失败时可能已有可见新版本但目录项崩溃持久性未确认。
- checkpoint integrity SHA-256覆盖完整payload（排除自身integrity字段），其中包括replicate_cache、attempt_records、rng_state、run/source/environment fingerprints、schedule、status及durability metadata。
- 恢复时校验integrity、运行定义、源码指纹、Python实现/版本和random state版本；校验cache entry结构及PRNG state可被`random.Random.setstate`接受。恢复后由缓存attempt长度决定下一条replicate，使用保存的rng_state继续生成后续随机数。
- 同seed跨B阶段依赖嵌套伪随机前缀；随机状态不是仅由seed和replicate index重建，而是明确持久化当前PRNG state。

## SIGKILL测试失败的解释边界
- 读取一个checkpoint快照后到发送SIGKILL之间，owner进程仍可能完成下一次replicate并发布新原子快照。因此kill后文件比先前读取快照包含更多attempt是合法时序，不应与旧快照做整份cache严格相等比较。
- 进程在两次成功checkpoint发布之间被SIGKILL时，最后一个完整快照中的attempt_records与rng_state应保持同一提交边界；未持久化的内存工作不应被误认为已提交，恢复应从快照状态继续。
- 当前SIGKILL测试调整为比较紧邻kill前快照的durable attempt数量下界，并在owner退出后重新获取同一flock，检查文件字节稳定；端到端验证重启恢复、resume_count及最终COMPLETED状态。
- 这次源码审查支持“attempt与rng_state在同一快照提交”的设计判断，但不替代本轮新提交的CI执行，也不证明设备掉电/所有文件系统均满足同一耐久性保证。

## 现有测试覆盖与缺口
- 已有增量恢复测试：JSON round-trip后扩展B，仅模拟新增replicates，结果统计与无缓存baseline一致。
- 已有注入中断测试：每5条attempt模拟一次持久快照，运行到第7条后中断，恢复后只需重放未提交attempt并与baseline结果比较。
- 已有CLI层临时文件fsync、close、replace、父目录fsync/close等故障注入与恢复测试；并验证锁释放、临时文件清理或可见commit边界。
- 现有SIGKILL测试仍是实际子进程终止场景；本轮未新增直接对checkpoint中每个cache entry的attempt_count与PRNG state推进次数作独立数学证明的测试。
- 后续可增加一项小型确定性回归：在固定case/seed下，比较每个持久快照的attempt_records长度、序列化rng_state与按同一模拟输入逐条推进得到的预期状态；并在恢复后比较后续attempt序列与不中断baseline。该测试应只验证同快照字段的一致性，不改变checkpoint v2 schema或算法。

## 结论与限制
- 当前审查未发现attempt记录和PRNG状态分开提交的生产代码路径；没有证据支持“attempt已提交但随机状态未同步”是当前实现的缺陷。
- 生产checkpoint实现、v2 schema、durability policy、flock/lock metadata、算法及CLI参数均未修改。
- 不能据此声称本地pytest或最新CI通过；对HEAD `7cf1cf895d4257903bc684b896d26b1fa1699a1d`查询push workflow runs与combined statuses均为空。
- 仍需区分原子可见性与崩溃持久性：file sync、replace和parent-directory sync的成功/失败边界已由测试覆盖部分路径，但不构成对所有OS、文件系统、存储设备及断电情形的普遍保证。

## 下一步
- 增加上述attempt/RNG同快照确定性回归，先只增测试，不改生产实现。
- 在CI触发后核对Linux validate及macOS checkpoint/durability job；保留此前失败Run及后续重跑记录。
- 持续保持V1.0冻结基线23个一级章节/269个二级任务，01.01进行中，01.02未启动；只使用main，不创建分支，不迁移MotionControlAlgorithms。
