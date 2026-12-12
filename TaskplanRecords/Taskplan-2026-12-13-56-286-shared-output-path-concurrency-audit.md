# 56.286 — 不同 checkpoint 共享输出路径的并发与归属审查

**状态：** COMPLETED（审查与记录）；本轮未修改生产代码或测试。

## 审查问题

不同 checkpoint 是否可能发布到同一个 `--output` 路径，以及现有锁和原子发布实现能否防止并发覆盖、顺序覆盖与结果归属混淆。

## 代码事实

1. CLI 只在指定 `--checkpoint` 时获取该 checkpoint 自己的 sidecar `flock`。锁元数据中的 `run_definition_sha256` 是诊断信息；互斥对象是 checkpoint sidecar inode。
2. `_validate_cli_checkpoint_output_paths` 只拒绝输出路径与当前 checkpoint 或其 lock sidecar 的同路径、符号链接别名、硬链接别名。它没有为输出路径建立全局身份，也没有检查输出是否已由另一个 checkpoint 使用。
3. 两个不同 checkpoint 拥有不同 lock sidecar，因此其运行生命周期不互斥。两者可以各自完成计算并尝试发布同一个输出路径。
4. POSIX `_write_output_atomic_dirfd` 会在发布前记录目标 inode，并在 replace 前重新 stat。该检查用于检测检查窗口内已经发生的目标变化，但不是 compare-and-swap。已有测试 `test_atomic_output_last_target_stat_is_not_compare_and_swap` 明确构造最后一次 stat 后的竞争写入，并验证本进程的 `os.replace` 仍可覆盖竞争者的新 basename。
5. 因此，若两个独立 CLI 在相同旧目标状态上并发准备发布，二者可能都通过各自的目标检查，随后各自执行原子 replace；最终文件是最后成功 replace 的完整结果，不会是字节交错，但先发布的结果可能被后发布者覆盖。
6. 顺序执行时也允许不同 checkpoint 使用同一个输出路径。第二次执行会按现有覆盖策略替换第一次结果。输出 JSON 的 `checkpointing.checkpoint_path` 可帮助事后识别来源，但文件没有不可变 run ID、运行定义摘要或 checkpoint 摘要；路径本身也不能证明 checkpoint 文件仍是当时的内容。
7. 无 checkpoint 的 CLI 运行同样不获取 checkpoint 锁；多个无 checkpoint 运行写同一输出路径也没有跨进程互斥。

## 风险拆分

### A. 并发发布竞争

两个进程同时写同一路径时，可能出现 last-writer-wins。原子 replace 保证单个文件的完整性，不保证运行之间的互斥，也不保证先发布的结果不被覆盖。

### B. 顺序覆盖与归属混淆

即使增加输出锁，也只会串行化写入；它不会阻止后续合法运行覆盖已有结果。若要求保留每次运行的结果，必须采用拒绝覆盖、显式覆盖授权、唯一输出文件名或不可变 run 目录等策略。

### C. 输出与 checkpoint 关联

输出 JSON 当前只有 checkpoint 路径等有限元数据。路径可被删除、重建或指向不同内容，不能作为稳定内容身份。输出路径绑定到 checkpoint 也会影响恢复时更换输出路径的现有能力，因此不能未经需求确认就强制绑定。

## 方案评估（未实施）

1. **输出路径互斥锁：** 使用按规范化输出路径身份生成的持久 sidecar 锁，在计算/发布的哪个阶段持锁需要单独权衡。若只在发布阶段持锁，可避免同时 replace，但不能阻止顺序覆盖；若全程持锁，长时间计算会阻塞其他运行。必须处理 symlink/hardlink alias、锁文件权限、父目录固定、无 checkpoint 运行和跨平台差异。
2. **拒绝隐式覆盖：** 新增明确的覆盖授权选项，或默认要求目标不存在。它能避免顺序覆盖，但会改变现有 CLI 契约，并影响当前 replace 故障恢复测试中的已有输出重试场景；必须设计“重试同一结果”与“新运行覆盖旧结果”的区别。
3. **结果身份元数据：** 在输出 JSON 内加入 `run_definition_sha256`、源码指纹及稳定 run ID，可提高归属可审计性；但若没有 checkpoint 内容摘要或可验证关联协议，仍不能保证 checkpoint 与输出跨文件一致。
4. **唯一结果目录/命名：** 每个 run 写入不可变唯一目标，避免不同运行争用一个路径；这是保留历史结果最清晰的策略，但会改变消费者路径约定。
5. **双文件 manifest：** 不建议仅增加 sidecar manifest 便声称解决一致性。输出和 manifest 是两个独立发布对象，仍有部分提交窗口，需要明确恢复状态机。

## 本轮结论

现有实现提供单文件原子发布、checkpoint 级互斥和路径别名防护；它没有提供输出路径级互斥、输出目标唯一性或不可变结果保留。并发 last-writer-wins 与顺序覆盖是两个独立问题。不能把增加 output lock 当成防止归属混淆的完整方案。

本轮没有发现足以支持立即改变 CLI 契约或 checkpoint schema 的需求证据，因此不增加 output lock、run ID、manifest 或覆盖选项。

## 验证与影响边界

- 回读生产代码：`_checkpoint_lock`、`_validate_cli_checkpoint_output_paths`、`_write_output_atomic_dirfd`、CLI 发布顺序。
- 回读既有测试：`test_competing_cli_process_cannot_mutate_checkpoint_or_output_while_owner_is_stopped`、`test_atomic_output_last_target_stat_is_not_compare_and_swap`、已有输出 replace/failure 测试。
- 当前 main 基线：`6379c6ab55e00b817910f323e6ab2a0d8bc0fb3c`。
- 本轮只新增审查记录；没有代码改动，不触发代码测试 CI。未执行本地 pytest/unittest。

## 后续决策门槛

只有在明确需要以下某项保证时再实施对应机制：

- “同一时刻只能有一个 writer”：输出路径锁。
- “已有结果默认不得被替换”：覆盖策略/显式授权。
- “结果文件可独立审计来源”：输出内身份元数据与验证规则。
- “每次运行结果永久保留”：不可变唯一结果路径或 run 目录。

这些保证不可互相替代，应由实际消费者需求决定组合。
