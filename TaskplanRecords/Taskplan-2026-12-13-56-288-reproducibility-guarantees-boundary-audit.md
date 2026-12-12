# 56.288 — 结果可复现性保证边界审查

**状态：** COMPLETED（代码路径与现有测试审查）；本轮未修改生产代码、测试或 Schema。

## 审查范围

区分三个经常被混为一谈的保证：

1. **可恢复执行（resumability）：** 中断后能否从已持久化状态继续，避免重复完成的计算。
2. **可重复计算（computational reproducibility）：** 在相同输入、算法与受控环境下，重新计算是否得到相同数值结果。
3. **结果字节级可复现（bitwise reproducibility）：** 独立运行产生的完整输出文件字节是否完全相同。

审查基线：`main`，提交 `6095f776d02cdc5d19f0765bd055df4383d45eb4`。

## 代码事实

### 1. 输入与运行定义

- CLI 从输入 JSON 文件读取完整 case；运行定义 fingerprint 对 case 深拷贝后移除顶层 `bootstrap_replicate_schedule`，再以排序键、紧凑 JSON 编码计算 SHA-256。
- 因此 case 中的标定数据、观测值、模型参数、随机种子、优化器配置、模型配置等 JSON 字段均参与运行定义身份；顶层 replicate schedule 被有意排除，以允许按前缀扩展恢复。
- 运行定义摘要没有直接绑定输入文件路径或原始文件字节；JSON 语义相同但空白/键顺序不同的文件可具有相同摘要。这是内容定义身份，不是输入文件字节身份。
- replicate cache entry 另有 `case_fingerprint`，其 identity case 排除单次校准的 `bootstrap_replicates`，使更大 replicate 数可复用已完成前缀。

### 2. 随机数与恢复状态

- bootstrap 校准使用显式 `random.Random(seed)`，模拟观测通过 `rng.gauss(0.0, 1.0)` 生成标准正态噪声。
- 每个 replicate state 持久化 `rng_state`（版本、内部状态数组、Gaussian 缓存值）、逐次 `attempt_records` 和 observed fit；恢复时用 `setstate` 恢复随机数状态。
- 每次尝试结束后先将新的 RNG state 和 attempt 记录写回 cache，再调用 progress callback；CLI 按设定间隔原子保存 checkpoint。异常处理也会尝试保存最新 cache。
- 已完成 replicate 的数值结果以 attempt record 保存，恢复时不会重新生成这些 replicate 的随机样本；不足的 schedule 后缀继续消耗保存的 RNG 状态。
- 随机种子及 RNG state 解决了同一受支持 Python 随机实现下的随机流连续性问题，但不是跨任意 Python 实现/版本的通用随机流协议。环境字段仅记录 Python implementation、版本和 `random.Random.VERSION`，恢复时严格比较。

### 3. 数值计算路径

- 当前核心实现主要依赖 Python 标准库 `math`、`random`、`statistics`；没有在上述核心模块中发现 NumPy/SciPy 的直接导入。
- 热模型求解、目标函数、profile likelihood 与优化过程使用浮点运算、`math.sqrt/exp/log/erf/lgamma` 等函数，以及坐标优化和 golden-section 搜索。
- 优化器是有界的局部数值搜索；源码注释明确指出，对于多峰或强耦合目标不保证全局最优。
- Python 源文件 fingerprint 覆盖当前程序及五个依赖文件的字节，但不覆盖 Python 解释器二进制、C 数学库、操作系统、CPU/FPU、编译器、系统数学实现或外部运行时。
- 因此相同 JSON 输入和源码摘要并不足以证明跨平台浮点计算逐位一致；边界附近的收敛判断、浮点舍入或数学库实现差异可能影响迭代轨迹及结果。

### 4. 输出中存在非确定性字段

precision 流程每次执行 run 时记录 `elapsed_seconds`，其值来自 `time.perf_counter()` 的测量差。它会受调度、机器负载、缓存、虚拟化及运行时开销影响。

checkpoint 模式的结果还记录：
- `checkpoint_path`
- `resumed_existing_checkpoint`
- `checkpoint_write_count`
- `resume_count`
- `durability_policy` 等运行时元数据

这些字段可能因执行方式、输出路径、恢复次数和 checkpoint 间隔而不同，即使数值分析部分相同。因此当前完整结果 JSON 不具备字节级可复现契约。即便去掉时间和 checkpoint 运行状态，仍需对浮点输出序列化、排序、平台数学库及算法确定性建立明确保证，才能声称字节级一致。

### 5. 已有测试能证明什么

仓库已有 checkpoint 测试覆盖：
- 中断后恢复已保存的 attempt/cache。
- 恢复后 cache 中既有 attempt 内容保持不变。
- COMPLETED checkpoint 在输出发布失败后重试，不重复运行 replicate simulations。
- 已有 deterministic 相关测试覆盖特定场景下增量恢复与连续执行的数值一致性。

这些测试证明的是被测试输入和当前测试环境下的恢复/确定性属性；不能外推为所有输入、所有平台、所有 Python 版本或跨机器的数值/字节级可复现证明。

## 三种保证的边界矩阵

| 保证 | 当前证据与能力 | 不能据此声称 |
|---|---|---|
| 可恢复执行 | checkpoint 持久化 cache、attempt records、RNG state；恢复校验运行定义、源码摘要和 Python 环境；测试覆盖多类故障与重试 | 任意损坏、任意外部修改或所有崩溃窗口均可恢复 |
| 可重复计算 | 显式种子、固定算法路径；测试覆盖特定连续/恢复等价场景 | 任意机器/OS/Python/数学库都得到相同浮点数或相同优化轨迹 |
| 字节级可复现 | JSON 使用固定缩进与 UTF-8 语义输出；canonical fingerprint 使用排序键 | 完整输出文件逐字节相同；计时和 checkpoint 状态字段本身具有非确定性 |

## 建议与未实施事项

1. **把保证术语写清楚。** 文档和 CLI 说明分别使用“checkpoint 可恢复”“同环境确定性回归测试”“字节级输出可复现”，不要互相替代。
2. **如需数值可重复性承诺，先定义支持矩阵。** 至少固定 Python implementation/version、OS/架构范围、依赖/运行时版本，并在矩阵内运行连续执行与中断恢复对照测试。
3. **如需字节级输出可复现，设计独立的 deterministic export。** 将分析结果与运行诊断分离；确定性导出应排除 elapsed time、checkpoint path、resume count、write count 等执行元数据，并明确浮点规范化、键排序、编码和换行策略。
4. **不要简单删除现有诊断字段。** 它们对性能分析、恢复审计和运维有价值；更安全的方向是保持现有运行结果兼容，另提供明确版本化的确定性结果视图/导出。
5. **不要扩大当前 fingerprint 的含义。** 当前 source fingerprint 是列出的 Python 源文件摘要，不是完整构建制品或执行环境证明。
6. **不在本轮增加环境字段、run ID 或 deterministic export。** 尚无明确外部使用需求与兼容性契约，先记录事实和边界。

## 验证与影响边界

- 回读 precision CLI、bootstrap RNG 与 replicate cache、联合推断数值优化实现，以及相关 checkpoint 测试。
- 确认结果包含 `elapsed_seconds`，checkpoint 元数据包含路径、恢复标志、写入/恢复计数等运行时字段。
- 本轮仅新增审查记录；未修改生产代码、测试、Schema 或 CI。
- 未执行本地测试；不据此声称代码 CI 通过。
