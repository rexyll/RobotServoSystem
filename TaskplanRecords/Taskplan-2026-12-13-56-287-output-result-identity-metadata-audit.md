# 56.287 — 输出结果身份元数据设计审查

**状态：** COMPLETED（字段级契约审查与设计记录）；本轮未修改生产代码、测试或现有 JSON Schema。

## 审查范围

评估是否能在不改变 checkpoint schema v2 的前提下，让最终输出 JSON 携带足以追溯运行定义、源码版本与执行环境的身份信息；同时区分内容身份、单次执行身份和 checkpoint 文件身份。

审查基线：`main`，提交 `f6ac0a9afa79b41946c5ba5606e47bb061052cd5`。

## 代码事实

### 1. 现有指纹字段

目标程序 `servo_motor_thermal_profile_bootstrap_precision.py` 已实现：

- `_checkpoint_run_fingerprint(case)`：深拷贝输入 case，移除 `bootstrap_replicate_schedule`，再对 canonical JSON（键排序、紧凑分隔符、拒绝 NaN）计算 SHA-256。
- `_checkpoint_source_fingerprint()`：分别计算当前 precision 脚本及五个依赖 Python 文件的字节 SHA-256，再对文件名到摘要的映射计算 canonical SHA-256。
- `_checkpoint_environment()`：记录 Python implementation、Python 主次补丁版本及 `random.Random.VERSION`。

新 checkpoint 将前述三项写入 `run_definition_sha256`、`source_fingerprint_sha256` 和 `environment`。恢复时重新计算并逐项比较；运行定义、源文件或 Python 环境不匹配时拒绝恢复。

### 2. 运行定义摘要不是单次运行 ID

`run_definition_sha256` 主动排除 replicate schedule，以支持恢复时按原 schedule 前缀扩展任务。因此：

- 它表示规范化运行定义的内容身份，不表示某次独立执行。
- 相同 case（除 schedule 外）在相同输入定义下重复独立执行，会得到相同摘要。
- 不应将其命名或解释为唯一 `run_id`。
- 由于 `case_id` 等其他 case 字段保留在摘要输入中，字段语义是“排除 schedule 后的 case 定义摘要”，不是对全部运行配置的抽象语义归一化。

### 3. 源码指纹与环境指纹的边界

`source_fingerprint_sha256` 覆盖当前列出的六个 Python 文件字节，但不等于 Git commit SHA，也不证明工作区或所有外部依赖均可复现。未来依赖清单变化会改变其语义覆盖范围。

`environment` 只覆盖 Python implementation/version 与随机状态版本；不包含操作系统、CPU、数学库、第三方依赖版本、环境变量或硬件特征。因此它是 checkpoint 恢复兼容性检查字段，不是完整的可复现环境清单。

### 4. 输出 JSON 的现状

启用 checkpoint 时，输出的 `checkpointing` 对象包含启用标志、恢复标志、格式版本、checkpoint 路径、durability policy、checkpoint 间隔、写入计数、恢复计数、cache 条目数和最终状态；当前没有输出运行定义摘要、源码摘要或环境字段。

未启用 checkpoint 时，`checkpointing` 只记录禁用标志、内存 cache 说明和 cache 条目数。

CLI 在 checkpoint 状态最终保存为 `COMPLETED` 后构造 `checkpointing` 元数据，再序列化并发布输出文件。最终 checkpoint 写入发生在输出发布之前；输出发布失败时 checkpoint 仍可能保持 `COMPLETED`，重试可复用 cache。

### 5. Schema 与消费者约束

- `servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json` 是 checkpoint 文件 schema，不是输出结果 schema；根对象允许额外属性。其 required 字段包含运行定义摘要、源码摘要和环境字段。
- `servo-motor-thermal-profile-bootstrap-precision-v1.schema.json` 描述输入 case，根对象为封闭对象；它不是 CLI 结果输出 schema。
- 本轮在对应 resources/schemas 目录中未发现独立的 precision CLI 输出结果 schema。
- checkpoint 测试大量按字段读取 `result["checkpointing"]`，未发现对该对象完整 key 集合做相等断言的输出契约测试。lock sidecar 则有独立封闭 schema 和精确字段测试，不能将 lock schema 的严格性误套用到输出结果。
- 因此，现有仓库证据没有显示输出 JSON 的 `checkpointing` 对象受封闭输出 schema 约束；但外部消费者是否拒绝未知字段仍未被仓库内证据覆盖。

## 身份字段设计评估

| 字段 | 能回答的问题 | 不能证明的内容 |
|---|---|---|
| `run_definition_sha256` | 输出基于哪一份排除 schedule 的 case 定义 | 不是唯一执行 ID；不代表输出字节内容 |
| `source_fingerprint_sha256` | 计算时涉及的六个源文件内容摘要 | 不是 Git commit；不覆盖未列出的依赖 |
| `environment` | Python 实现、版本及随机状态版本 | 不是完整软件/硬件环境清单 |
| `checkpoint_path` | 当时关联的 checkpoint 路径 | 路径可被替换、删除或重建，不是内容身份 |
| checkpoint 文件 SHA-256 | 某一时刻 checkpoint 文件字节的摘要 | 若 checkpoint 后续恢复并重写，当前文件不再匹配历史摘要；除非保留不可变快照，否则历史关联不可长期验证 |
| 独立 `run_id` | 区分同一内容定义的不同执行实例 | 需要生成并持久化随机/唯一标识，涉及 checkpoint 生命周期及 schema 设计 |

## 建议设计（未实施）

### A. 不改变 checkpoint schema 的最小增量方向

若未来确有输出归属审计需求，优先考虑在最终输出 JSON 顶层增加一个独立的 `result_provenance` 对象，而不是把运行定义字段塞入 `checkpointing`：

- `run_definition_sha256`
- `source_fingerprint_sha256`
- `environment`
- 可选的明确版本字段，例如 `provenance_format_version`

这样语义上将“结果来源”与“checkpoint 功能状态”分开，也不需要修改 checkpoint schema v2。字段应只描述已知覆盖范围，不能称为完整可复现证明。

不过，若对无 checkpoint 运行也要提供相同元数据，必须明确何时计算源码指纹和环境字段。当前这些指纹仅在 checkpoint 初始化/恢复路径中计算；无 checkpoint 路径不计算。将计算无条件化会新增文件依赖读取与潜在失败点，不能视为零行为变化。

### B. 暂不增加独立 run ID

若要求区分相同输入、相同源码的两次独立执行，应使用独立执行标识，而不是复用内容摘要。标识需要在首次创建 checkpoint 时生成并持久化，恢复时保持不变；无 checkpoint 运行也需要定义生成时点及输出失败重试语义。这将触及 checkpoint schema、完整性摘要、恢复兼容性和测试，不属于本轮“只改输出元数据”的安全小改动。

### C. 暂不增加 checkpoint 内容摘要

输出发布前确实已经执行最终 `COMPLETED` checkpoint 保存，但 checkpoint 可在后续恢复时被改写。若不保留不可变 checkpoint 快照或版本化历史文件，输出中的 checkpoint 文件摘要只代表某一时刻，无法保证日后仍可从同一路径验证。故当前不建议增加 `checkpoint_sha256` 并将其描述为持久关联证明。

## 本轮结论

1. **技术上可行：** 现有运行定义摘要、源码指纹和 Python 环境信息可在不修改 checkpoint schema v2 的情况下，被复制到输出 JSON。
2. **契约上尚未完全确认：** 仓库内没有独立输出结果 schema，现有测试未对 `checkpointing` 做完整键集合封闭断言；外部消费者兼容性未知。
3. **语义上必须区分：** 内容摘要不是唯一 run ID；checkpoint 路径不是内容摘要；checkpoint 文件摘要在文件后续重写后不再代表历史快照。
4. **本轮不实施：** 没有明确的下游审计需求或消费者兼容性证据，不增加输出字段、独立 run ID、checkpoint 摘要或 schema 版本。
5. **若未来确认需求：** 首选单独的顶层 `result_provenance` 对象；先定义是否覆盖无 checkpoint 运行、字段稳定性、消费者对未知字段的兼容性，再增加 schema/测试。

## 验证与影响边界

- 回读生产代码：指纹函数、checkpoint 创建/恢复字段、CLI 最终结果构造与输出发布顺序。
- 回读 checkpoint v2 schema、precision 输入 schema，以及 checkpoint 测试中的结果字段断言和 schema 检查。
- 本轮仅新增本审查记录；未修改代码、测试或 JSON Schema。
- 未执行本地测试；本轮仅文档变更，不据此声称代码 CI 通过。
