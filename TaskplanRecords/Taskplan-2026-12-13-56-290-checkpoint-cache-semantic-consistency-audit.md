# 56.290 — checkpoint 缓存记录语义一致性审查

**状态：** COMPLETED（缓存结构校验、恢复消费路径与现有测试审查）；本轮未修改生产代码、测试或 Schema。

## 审查范围

检查 checkpoint 的 replicate_cache 是否不仅结构合法，而且其字典键、case fingerprint、attempt_records、rng_state、observed fit 与计算进度之间保持语义一致。重点区分：
- 加载时结构与类型校验；
- 缓存被具体计算点消费时的身份校验；
- 多字段之间的交叉一致性校验；
- checkpoint 完整性摘要能提供的保证。

审查基线：main，提交 cf38ab598a73cf178329976bbd5d3706ca6c1eab。

## 代码事实

### 1. 加载阶段对全部缓存条目进行结构校验

_precision CLI 的 _load_or_create_checkpoint() 在校验 checkpoint 完整性摘要、运行定义摘要、源码摘要、Python 环境、状态、schedule 和 seeds 后，对整个 replicate_cache 调用 _checkpoint_replicate_cache()。

该函数遍历每一个缓存条目，包括当前 schedule 中可能不会使用的条目，并检查：

- cache key 与 state.case_fingerprint 都是 64 位小写十六进制 SHA-256 字符串；
- replicate state 字段集合必须精确等于 state_version、case_fingerprint、seed、null_value、attempt_records、rng_state、observed；
- state_version 必须为 2；seed 必须为整数；null_value 必须是有限数；
- attempt_records 必须有 1 至 500 条记录；每条记录字段集合必须精确匹配，failed 必须为 bool；
- attempt 计数器必须为非负整数；失败 attempt 的 lr 必须为 null，成功 attempt 的 lr 必须为有限非负数；
- rng_state 必须为三元素数组，内部状态字必须为整数；并实际调用 random.Random().setstate() 验证该状态能被当前 Python RNG 接受；
- observed 必须包含六个必需字段；两个 fit 字段必须为对象；observed_lr 必须为有限非负数；null_means 必须是由有限数构成的二维数组；优化器计数必须为非负整数。

这意味着当前加载器不是只验证当前要使用的缓存条目，也不会因某个 malformed orphan entry 暂时未被引用而忽略它。

### 2. 缓存键与 state.case_fingerprint 的校验分两层完成

- validation 模块的 _evaluate_bootstrap_point() 对 candidate 深拷贝并移除 bootstrap_replicates，使用 canonical JSON SHA-256 生成 cache_key。
- bootstrap 模块的 calibrate_profile_likelihood_thresholds_incremental() 对同一候选 case 使用相同的身份规则计算 case_fingerprint。
- 因此生产路径正常生成的 cache_key 与 state.case_fingerprint 应相同。
- 但 _checkpoint_replicate_cache() 本身只分别检查二者格式，没有直接断言 cache_key == state.case_fingerprint。
- 当条目被具体计算点访问时，incremental calibrator 会比较 state.case_fingerprint 与当前 candidate 的 case_fingerprint；不匹配会抛出 ValueError，不会继续消费该状态。
- 当前测试 test_atomic_checkpoint_round_trip_and_schedule_extension 使用任意的 "a" * 64 作为 cache key，并验证加载器接受它；这说明加载阶段没有执行 key/state fingerprint 的等值校验。该测试条目不是生产路径生成的正常身份样本。
- 因此此项属于缓存索引一致性与未使用条目治理缺口，不是已证明的错误缓存被当前计算静默复用。

### 3. observed fit 只验证外层形状，未验证内部语义

- _checkpoint_replicate_cache() 对 observed.unrestricted_fit 与 observed.constrained_observed_fit 只要求它们是 dict。
- 它没有在加载阶段验证 fit 对象内部必需字段、数值有限性、参数向量长度、收敛标志类型、score 与参数值的关系。
- observed_lr 与 null_means 被分别检查数值类型/有限性，但没有与 unrestricted_fit.score、constrained_observed_fit.score、模型参数维度或预测模型输出建立交叉校验。
- 现有 schema 对两个 fit 字段也只声明 object；没有描述内部结构。observed 对象的 schema 没有关闭额外属性。
- 因此结构可通过加载校验的 checkpoint，仍可能包含语义不完整或互相矛盾的 observed fit 内容。实际消费这些字段时，可能在后续计算阶段报错；如果内部字段都存在但数值不一致，也缺少加载阶段的完整一致性证明。

### 4. attempt_records 与 RNG 状态的关系没有被证明

- 每次 replicate 尝试完成后，bootstrap 实现先 append attempt，再把当前 rng.getstate() 写入 replicate_state，随后触发 progress callback。
- 已有 progress snapshot 测试验证 callback 观察到的 attempt 数量与该次模拟后的 RNG 状态匹配；中断恢复测试验证恢复后未持久化的后缀会重放。
- 但加载器只验证 attempt_records 数量/内容和 rng_state 可被 setstate() 接受；没有从初始 seed 重放随机调用，也没有证明 RNG 状态恰好位于最后一条 attempt 对应的随机流位置。
- RNG state 本身可用，不代表它与 attempt_records 的内容、数量必然匹配。当前完整性摘要能检测未同步更新摘要的普通字节篡改，但不是对内部关系的独立证明。

### 5. checkpoint integrity 的保证边界

- integrity_sha256 是对 checkpoint 去掉 integrity_sha256 字段后的 canonical JSON 计算的 SHA-256。
- 它能检测内容变化后未同步更新摘要的情况；已有测试覆盖 tampered cache record 被拒绝。
- 它不是带密钥的 MAC 或数字签名。能够同时修改 checkpoint 内容并重新计算摘要的写入者，可以通过完整性摘要检查；后续结构/身份校验仍会执行，但不能把 integrity_sha256 描述为恶意篡改防护。
- 本轮不将恶意本地写入者作为当前产品保证范围，也不建议仅为此增加密钥管理复杂度。

## 风险判断

| 检查维度 | 当前状态 | 影响判断 |
|---|---|---|
| checkpoint 整体字节/JSON 内容完整性 | canonical SHA-256 校验 | 能检测未重算摘要的修改；不是认证签名 |
| 每个缓存条目的结构与基本数值约束 | 全量检查 | 已覆盖主要字段、类型、范围和 RNG state 可加载性 |
| cache key 与 state fingerprint | 分别校验格式；消费时校验 state fingerprint 与 candidate | 错误键条目不会作为匹配 candidate 的缓存直接复用；加载阶段可能保留 orphan/miskeyed 条目 |
| observed fit 内部字段与数值关系 | 外层 dict 检查为主 | 缺少深层 schema 与跨字段一致性证明 |
| attempt_records 与 rng_state 的精确对应 | 写入顺序与恢复测试有证据；加载器不重放验证 | 无法仅凭加载校验证明随机流位置与尝试记录严格对应 |
| attempt_records 与 observed fit 的计算关系 | 未进行完整重算/交叉校验 | 不具备对任意自洽摘要内容的语义真实性证明 |

## 结论

当前 checkpoint 缓存加载有较完整的结构校验：所有缓存条目都会检查字段、数值约束和 RNG state 的可恢复性；缓存真正被计算点使用时，还会将 state.case_fingerprint 与当前 candidate 的身份摘要比较。

但结构合法不等于语义完整。特别是 observed fit 内部对象、observed_lr/null_means 与 fit 结果之间、attempt_records 与 RNG 状态之间，没有在加载阶段建立完整的交叉一致性验证。checkpoint integrity_sha256 只提供未重算摘要时的篡改检测，不是独立认证。

本轮没有证据证明正常程序生成的 checkpoint 会自然产生这些矛盾状态，也没有发现一个可让错误身份缓存被当前 candidate 静默复用的路径。当前可确认的是验证深度边界，而不是已证实的生产计算错误。

## 建议与未实施事项

1. **明确当前承诺。** 文档应将 checkpoint validator 描述为结构/类型/范围校验与运行时身份校验，不应称为完整的缓存语义证明。
2. **优先补充 observed fit schema。** 若未来需要更强的损坏检测，可为 unrestricted_fit 与 constrained_observed_fit 定义明确的必需字段、数值约束、向量长度和有限性规则，并同步更新 JSON Schema 与测试。
3. **增加交叉字段校验时先定义不变量。** 例如 cache key 必须等于 state.case_fingerprint；observed_lr 应与两个 fit score 的差值关系一致；null_means 维度应与 calibration runs/观测维度匹配。需先确认浮点容差、旧 checkpoint 兼容和失败恢复策略。
4. **谨慎处理 RNG/attempt 关系。** 精确重放验证成本较高，且需定义随机调用协议；在没有明确威胁模型前，不应仅凭 attempt 数量推导 RNG 位置。
5. **保持 integrity_sha256 的准确定位。** 它是内容一致性摘要，不是签名或恶意篡改防护。
6. **本轮不修改生产代码、测试或 Schema。** 当前未证明正常 checkpoint 存在不一致，也没有先行定义跨字段不变量与兼容迁移策略。

## 验证与影响边界

- 回读 precision CLI 的 _checkpoint_replicate_cache()、_load_or_create_checkpoint()。
- 回读 validation 的 cache key 生成/消费路径，以及 incremental calibrator 的 case fingerprint、attempt append、RNG state 更新与恢复路径。
- 检查 v2 JSON Schema 和现有 checkpoint 测试，特别是缓存 round-trip、malformed orphan entry、RNG snapshot 与 cache state 类型/范围测试。
- 本轮仅新增审查记录；未修改生产代码、测试、Schema 或 CI。
- 未执行本地测试，也未触发 CI；不据此声称测试或 CI 通过。
