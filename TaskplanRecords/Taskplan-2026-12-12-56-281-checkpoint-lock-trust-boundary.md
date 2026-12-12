# 2026-12-12 56.281 checkpoint 协作锁与非协作写入者边界复核

## 复核范围
- 生产实现：`01_基础知识与术语/resources/tools/servo_motor_thermal_profile_bootstrap_precision.py`
- 回归测试：`01_基础知识与术语/resources/tools/test_servo_motor_thermal_profile_bootstrap_checkpoint.py`
- 关注点：`_checkpoint_lock`、`_save_checkpoint_atomic_at`、`_checkpoint_entry_stat_at`
- 分支：`main`

## 已确认的协作锁语义
- checkpoint sidecar 使用 POSIX `fcntl.flock(LOCK_EX | LOCK_NB)`，覆盖单次 checkpoint run 的完整生命周期。
- sidecar 持久存在；不能在 unlock 后删除，否则两个协作进程可能因 sidecar inode 不同而分裂锁域。
- 内核 flock 所有权才是锁是否被持有的权威依据；sidecar JSON 仅为诊断元数据。
- 打开 sidecar 前后验证其为受控父目录中的 owned、regular、single-link 文件，并以 dirfd + `O_NOFOLLOW` 打开；锁元数据更新前后重复检查父目录和 sidecar identity。
- checkpoint 父目录要求由 effective UID 拥有且不允许 group/world writable。代码注释明确：这些约束不隔离同一 UID 的恶意进程或 root。
- 该机制是面向遵守 sidecar flock 协议的协作进程，不是抵抗拥有同等文件系统权限的恶意进程的安全边界。

## 原子替换的并发边界
- dirfd 写路径先记录目标 inode identity，创建并同步同目录临时文件，关闭临时文件后再次检查父目录与目标 inode，再通过 dirfd 相对 `os.replace` 原子替换，最后同步目录。
- 现有测试 `test_atomic_checkpoint_dirfd_last_target_stat_is_not_compare_and_swap` 在最终 stat 与 replace 之间注入一个忽略 flock 的竞争写入者，确认该竞争者可被随后执行的原子 replace 覆盖。
- 因此最后一次 stat + rename 不是原子 compare-and-swap。这个测试是明确记录实现边界，不是证明 CAS 能力，也不能将其描述为阻止非协作写入者。
- 对合作进程，整个生命周期的 flock 排他锁负责串行化；对绕过锁、且有权限修改同一目录项的进程，不承诺保留其并发写入。
- 单纯增加 replace 前再做一次 stat 仍不能消除 stat/replace 间的 TOCTOU 窗口。POSIX 常规 rename/replace 没有按 inode identity 条件替换的通用原语；不能用更多检查伪装成 CAS。

## 结论
- 当前实现的主要一致性保证是：受控目录 + pinned parent dirfd + 持久 sidecar flock + 同目录临时文件 + file sync + 原子 replace + directory sync。
- 信任模型必须明确包含“同目录写入者遵守同一个 sidecar flock 协议”；effective UID/root 级对手不在现有安全边界内。
- 本轮只做源码和既有测试审查；未修改生产代码、锁协议、checkpoint schema 或 CLI。
- 不新增 CAS 机制。若未来产品需求明确要求抵御同 UID 非协作写入者，需要单独评估权限隔离、独立服务/锁管理或平台特定原语，不能把当前文件锁包装成该保证。

## 验证引用
- checkpoint attempt/RNG snapshot 测试提交 `5a6b7827aacd4d8806a7fd75747783f9c543eda8` 已由 push CI 正式执行通过。
- `Checkpoint POSIX dir_fd prototype` Run `48995154410`：Windows latest、Windows 2022、macOS、Ubuntu jobs 全部 success。
- `Robot Servo FRACAS and Taxonomy Validation` Run `48995154398`：validate、Windows capability probe、macOS checkpoint directory/F_FULLFSYNC failure recovery 全部 success。
- 本轮未执行本地测试。

## 后续
- 保持 23 个一级章节 / 269 个二级任务冻结基线；01.01 进行中，01.02 未启动。
- 继续检查 checkpoint 原子发布后的目录同步错误语义与恢复状态，避免把“replace 已可见”误认为“目录项已确认持久化”。
- 只在 main 分支工作，不创建分支。
