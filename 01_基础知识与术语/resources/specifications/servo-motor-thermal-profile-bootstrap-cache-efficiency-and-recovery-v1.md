# 伺服电机热模型 Bootstrap 缓存效率与恢复可靠性评估规范 v1

## 指标口径

### Profile point cache hit rate

`(profile_points_cache_partial_hits + profile_points_cache_full_hits) / (misses + partial_hits + full_hits)`

只有存在可复用observed fit或attempt记录时才计入hit。键已创建但没有任何可复用结果的缓存空壳计为miss。

### Bootstrap replicate reuse rate

`bootstrap_replicates_reused / bootstrap_replicates_requested`

B按配置阶梯累加统计。同一个Profile坐标/派生seed的已有attempt前缀计reused；新增模拟+拟合的attempt计computed。

### Optimizer fit invocation reuse rate

`optimizer_fit_invocations_reused / (optimizer_fit_invocations_reused + optimizer_fit_invocations_computed)`

调用一次约束/无约束拟合函数计1次；即使拟合函数抛出异常也计调用。observed null fit也会缓存，故缓存命中时对应两次observed拟合调用一并计入reused。

### Optimizer sweep reuse rate

`optimizer_sweeps_reused / (optimizer_sweeps_reused + optimizer_sweeps_computed)`

只统计已返回拟合结果中的sweeps字段。异常终止、没有返回sweeps的调用不按估计值补数。

## 中断恢复重做边界

Checkpoint每N次新Bootstrap attempt持久化一次。若强制终止发生在两次成功保存之间，最后一次持久化后的最多N-1条attempt可能丢失并在恢复时重做。该上界假设单写者、checkpoint文件系统按os.replace/flush/fsync调用提供预期语义，且最后一次保存已经成功返回。

若Python可捕获异常，CLI会在异常路径额外调用一次保存，因此实际重做数量可能更低；本测试把已保存文件作为进程消失后的唯一耐久状态。

## 故障注入矩阵

| 注入点 | 预期状态 | 恢复断言 |
|---|---|---|
| 保存第5次attempt后，计算第7次后丢弃内存 | 磁盘保持5条attempt | 重做2条，继续到20条，LR序列与无中断完全一致 |
| 临时文件fsync抛出OSError | 原正式文件不变 | 原文件完整性校验成功、临时文件清理 |
| os.replace抛出OSError | 原正式文件不变 | 原文件可加载、临时文件清理 |
| 完整缓存再次读取相同B | 无新模拟/拟合 | reused= B，computed=0，优化器工作量computed=0 |

## 版本兼容

新增优化器计数字段使attempt记录结构升级。v2 state/checkpoint具有明确格式版本；v1文件不自动迁移。源码指纹和Python实现/版本仍是继续运行的硬条件。
