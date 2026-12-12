# 56.291 — checkpoint 缓存条目生命周期与增长审查

**状态：** COMPLETED（缓存身份、profile point 生成、schedule 复用、条目保留与持久化成本审查）；本轮仅新增审查记录，未修改生产代码、测试或 Schema。

## 审查基线与范围

审查基线：`main`，提交 `af024c27bcefa6bc1735178cb38e124e20ca4063`。

检查文件：
- `servo_motor_thermal_profile_bootstrap_precision.py`
- `servo_motor_thermal_profile_bootstrap_validation.py`
- `servo_motor_thermal_profile_bootstrap.py`

关注缓存 key 与 profile point 的对应关系、不同 replicate schedule 阶段的复用、不同 seed 的隔离、条目清理/淘汰、checkpoint 序列化范围，以及可从输入约束推导的增长边界。

## 代码事实

### 1. 缓存条目对应一个固定 profile point 计算身份

validation 模块的 `_evaluate_bootstrap_point()`：

1. 深拷贝 bootstrap case；
2. 将 `null_values` 替换为当前单个 profile parameter value；
3. 使用 `_point_seed(base_seed, value)` 派生该点的随机种子。派生值由 base seed 加上参数值格式化为 `.17g` 后的 CRC32 得到；
4. 深拷贝该 candidate，移除 `bootstrap_replicates`；
5. 对剩余对象按 key 排序、紧凑 JSON 编码并计算 SHA-256，作为 cache key；
6. 以该 key 在 `bootstrap_replicate_cache` 中执行 `setdefault`，并将 state 交给 incremental calibrator。

incremental calibrator 对相同 candidate 采用同样的身份规则（移除 `bootstrap_replicates` 后 canonical JSON SHA-256），将结果写入 `state.case_fingerprint`。因此正常生产路径中，缓存条目身份由 bootstrap case 的其余输入、当前 null value 和派生 seed 共同决定；不是由外层 run_id 或 replicate 数单独决定。

profile point 的 `parameter_value` 会进入 `null_values`，不同 profile point 因此形成不同身份。不同 base seed 会影响派生 seed 和 cache identity。CRC32 派生本身不是唯一性证明，但 cache identity 仍包含实际 null value，不能仅凭派生 seed 相同就把不同参数点合并。

### 2. 增加 replicate 数时复用同一条目

cache key 与 incremental `case_fingerprint` 都排除 `bootstrap_replicates`。incremental calibrator 会将已有 `attempt_records` 作为已完成前缀，只从当前记录长度继续运行到本次请求的 replicate 数；结果汇总只选择请求的前缀。

因此：
- 同一 seed、同一 profile point、同一其余输入，在 B 增大时复用同一个 cache entry；
- 旧 attempt 不因 schedule 增长而复制成新条目；
- 新 B 只补算缺少的 replicate 后缀；
- 同一 profile point 被后续阶段重新访问时，缓存可表现为 full hit 或 partial hit。

precision assessment 的 schedule 是 2 至 8 个严格递增的 replicate count，每个 count 与 2 至 5 个 seed 组合；`maximum_configuration_runs` 可配置为 2 至 40，且会限制 schedule × seeds 的组合数。schedule 恢复只允许保留旧 schedule 作为新 schedule 的精确前缀，seed 列表必须完全相同。run-definition fingerprint 排除 schedule，因此合法扩展可继续使用已有缓存。

### 3. profile 搜索会产生新的 point identity

adaptive validation 的每次调用有独立的局部 `evaluations` 字典。初始网格、区间中点细化和后续搜索都会经 `evaluate(value)` 访问 profile point；单次 adaptive 调用受 `max_total_profile_points` 限制，默认 41、允许范围最高 100。

单次调用内部，同一个浮点 value 只会在局部 evaluations 中计算一次。不同 B 阶段会重新建立局部 evaluations，但持久 cache 允许重复访问的点命中既有条目。

由于 bootstrap cutoff 随 replicate 数变化，profile 接受/拒绝判定和区间细化路径也可能变化。后续阶段可能访问此前没有出现的新参数点，产生新 cache entry；此前阶段出现、后续不再访问的点仍留在全局 replicate cache 中。不同 seed 的派生随机种子和 cache identity 不同，不能把不同 seed 的记录当作同一条目复用。

### 4. 未发现条目清理、淘汰或压缩路径

在本轮检查的生产路径中：
- 新条目通过 `setdefault` 创建；
- 已有条目由 incremental calibrator 更新；
- checkpoint 恢复时完整加载 `replicate_cache`；
- assessment 结束时结果只统计条目数、attempt 总数、observed fit payload 数和工作复用指标；
- 没有发现按“当前 profile search 不再需要”、旧 schedule 阶段、LRU、最大条目数或年龄执行删除/淘汰的代码；
- 没有发现 attempt_records 的生产期截断或旧 entry 压缩。

因此，缓存的生命周期基本等同于 checkpoint 的生命周期。profile point 后续不再被访问，并不意味着它会从 checkpoint 删除。加载 validator 也会遍历整个 cache，包括当前执行可能不会再访问的条目；残留条目仍会占据 checkpoint 空间，并参与每次加载校验。

### 5. 单条目与整个缓存的上限

- incremental calibrator 接受的 bootstrap replicate 数为 20 至 500；attempt_records 超过 500 会被拒绝。
- checkpoint cache validator 要求每个持久化 entry 有 1 至 500 条 attempt records，并验证 RNG state 和 observed payload。
- 单次 adaptive profile 搜索最多 100 个 profile points。
- 一个 precision assessment 最多 40 个 replicate-count × seed 配置组合。

由此可给出一个保守、宽松的配置上界：单次完整 assessment 在每个配置调用最多新增 100 个不同 point 的极端情况下，cache entry 数量不超过 40 × 100 = 4,000。实际数量通常更低，因为不同 B 阶段、相同 seed 会访问重叠的 profile point 并复用条目；这个乘积是输入约束推导的上界，不是实测数据，也不代表常见运行规模。

以每条最多 500 个 attempt records 乘以上述 entry 上界，可得一个刻意宽松的 2,000,000 条 attempt-record 槽位上界。该乘积忽略了不同 schedule 阶段对同一 entry 的复用关系，不能视为可达到的实际状态或文件大小估计。当前代码没有按字节数限制 checkpoint，也没有对 JSON 序列化体积设置显式预算。

### 6. checkpoint 写入会整体序列化缓存

CLI 在启动或恢复后将 checkpoint 的 `replicate_cache` 传给 assessment。progress callback 每完成一个 replicate attempt 就被调用；CLI 按 `checkpoint_every_replicates`（1 至 100，默认 5）累计回调，达到阈值后保存 checkpoint。发生异常时也会保存当前 cache；完成时再次保存完整 cache 和 COMPLETED 状态。

checkpoint 保存逻辑对完整 checkpoint 对象生成 canonical integrity SHA-256，并将完整 JSON 写入临时文件后原子替换。因此每次 checkpoint 写入不是只追加本次新 attempt，而是处理当前完整缓存。随着 entry 数、attempt records、RNG state 和 observed payload 增长：
- checkpoint JSON 体积随保留的全部条目增长；
- 每次 integrity 摘要计算和 JSON 序列化都要遍历完整 checkpoint；
- 频繁保存时，重复处理旧条目的成本也随缓存总量增长；
- 加载时同样需要解析并验证全部条目。

这说明成本随缓存总量变化，而不仅随本次新增 replicate 数变化。当前未测量具体文件大小、序列化耗时或磁盘写入量，本审查不提供未经实测的性能数字。

## 生命周期与增长判断

| 维度 | 当前机制 | 判断 |
|---|---|---|
| 同一 profile point 增加 B | 排除 B 的身份 key，复用 attempt 前缀 | 预期复用，不因每个 B 创建副本 |
| 同一 seed 的新 profile point | 新 null value 进入 identity | 创建新条目 |
| 不同 seed | 派生 seed / identity 不同 | 分开保留 |
| 后续阶段不再访问的旧 point | 无清理路径 | 作为 orphan/unused entry 持续保留 |
| 单次搜索规模 | 每次 adaptive 调用最多 100 points | 有单次调用预算 |
| 单次 assessment 配置数 | schedule × seeds 最多 40 | 可推导宽松总条目上界 4,000 |
| 单条 replicate 历史 | 最多 500 attempts | 有条目级数量上限 |
| checkpoint 写入 | 完整 cache 全量 JSON + integrity digest | 写入/加载成本随保留总量增长 |

## 结论

当前缓存设计有明确的复用目标：同一 profile point 在 replicate schedule 扩展时沿用相同 cache identity，并仅补算缺少的 replicate 前缀；这避免了按 B 为同一点复制缓存。

但缓存没有生命周期清理或淘汰机制。profile 搜索路径随 B 改变而产生的新点会增加条目；旧阶段的点即使不再被访问，也会继续保留在 checkpoint 中。输入约束将单次 assessment 的理论 entry 数限制在一个可推导的宽松上界内（最多 4,000），因此目前不能据此断言缓存无界增长；更准确的判断是：在单个 run definition 生命周期内，缓存单调累积、缺少回收，而其上限受配置组合数和每次 profile point 预算约束。

全量 checkpoint 序列化与完整 cache 校验使得保存和恢复开销会随缓存累计规模增长。是否已构成实际性能问题，仍需代表性 case 的 entry 数、checkpoint 字节数、保存耗时和恢复耗时测量；本轮没有运行数据，不能推断实际影响程度。

## 建议与未实施事项

1. **保持当前复用语义。** cache identity 排除 replicate 数是 schedule 增长能够复用 attempt 前缀的关键，不应为简单清理而把 B 加入 key。
2. **先补充可观测性。** 在现有 entry / attempt summary 基础上，未来可记录每阶段新增条目数、当前累计条目数、最大单条 attempt 数、checkpoint 字节数及保存/恢复耗时。
3. **若需回收，采用可证明安全的策略。** 需先定义哪些 profile points 在未来 schedule 扩展中可能再次访问，以及是否允许重新计算；不能仅因某点未出现在当前阶段结果中就删除。
4. **考虑 checkpoint 体积预算。** 若实测表明全量 JSON 成本过高，再评估分片、增量日志或内容寻址存储；这会改变 checkpoint 格式、原子性和恢复协议，需要单独设计与迁移。
5. **区分单次上限与跨运行累计。** 当前 run-definition 和 schedule-prefix 约束限定一个 checkpoint 可延伸的配置范围；不能把 4,000 的单次宽松上界误述为长期跨任意独立运行的全局上限。
6. **本轮不修改生产代码、测试或 Schema。** 当前未发现超出既定输入预算的无界增长路径，也没有性能测量证据支持引入清理/淘汰机制。

## 验证与影响边界

- 回读 precision assessment 的 schedule、seed、maximum configuration runs、profile cache summary 与 CLI callback/persistence 路径。
- 回读 validation 的 point seed、cache key、profile point budget、局部 evaluations 与 incremental calibrator 调用路径。
- 回读 incremental calibrator 的 replicate prefix 复用、500 次上限和 attempt append/RNG state 更新路径。
- 本轮仅新增本审查文档；未修改生产代码、测试、Schema 或 CI。
- 未执行本地测试，也未触发 CI；不据此声称测试或 CI 通过。
