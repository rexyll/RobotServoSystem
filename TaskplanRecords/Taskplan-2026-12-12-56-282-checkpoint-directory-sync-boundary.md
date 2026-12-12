# 2026-12-12 56.282 checkpoint replace 与目录同步失败边界复核

## 目标
梳理 checkpoint 原子发布中 `os.replace` 已成功、父目录同步失败时的可见状态、错误语义和恢复路径；明确原子可见性与崩溃持久性不是同一保证。

## 生产顺序
- 先将完整 JSON 写入同目录唯一临时文件。
- 对临时文件执行所选同步策略（`os.fsync` 或 macOS opt-in `fcntl.F_FULLFSYNC`），关闭临时文件。
- 使用 pinned parent directory FD 执行 dirfd-relative `os.replace`。
- replace 成功后，临时目录项已被消费；随后同步 pinned parent directory FD。
- 若目录同步失败，异常向上传播；代码不会尝试用旧文件回滚，也不会将已经发生的 replace 描述成未提交。

## 已有测试证据
- macOS `F_FULLFSYNC` 对父目录不支持时，测试验证文件同步成功、replace 已发生、目录同步返回 `ENOTSUP`；目标 checkpoint 可见为新内容，且不遗留临时文件。
- 对该可见 checkpoint，在移除故障后重新保存可以完成同步；测试明确不把目录同步失败视作自动回滚。
- macOS 故障恢复测试还覆盖 checkpoint lock 释放与重新获取、失败后重试。
- CLI 输出目录 fsync 故障注入覆盖输出已由 replace 发布但目录同步未确认的情形；checkpoint 已完成，后续 CLI 可重新获取锁并恢复/重试。
- 本轮 CI 的 macOS checkpoint directory/F_FULLFSYNC failure recovery job 已成功；Linux/macOS formal checkpoint regression 与 validate job 也已成功。

## 语义边界
- `replace` 成功意味着新文件名在当前运行系统的目录命名空间中可见；不等价于父目录项已经达到所请求的崩溃持久性级别。
- 父目录同步失败后，调用方应收到失败并保留恢复机会；不能静默报告 checkpoint save 成功，也不能假设旧版本仍然是当前可见版本。
- 断电后最终恢复为旧版本、新版本或其他结果取决于 OS、文件系统、设备缓存和同步实现；本仓库的注入测试不能证明所有硬件与文件系统的普遍断电行为。
- macOS `F_FULLFSYNC` 是显式 opt-in；不支持的文件或目录操作必须按请求策略失败，不能静默降级为 `fsync`。

## 结论
- 当前生产路径与测试对 replace/dir-sync 的分界语义一致：replace 前失败保留旧 checkpoint；replace 后目录同步失败时新 checkpoint 可能已可见，但持久性未确认，异常必须传播。
- 未发现需要通过生产代码修改来“回滚”已完成 replace 的证据；回滚反而会制造第二次目录更新并增加不确定性。
- 本轮只做源码与已有测试审查，没有修改生产代码、checkpoint schema、durability mode 或 CLI。

## 验证状态
- 新增 attempt/RNG snapshot 测试已在 `Test resumable thermal profile bootstrap replicate cache and checkpoint` 正式步骤中执行成功。
- Push Run `48995154410`：Windows latest、Windows 2022、macOS、Ubuntu prototype jobs 全部 success。
- Push Run `48995154398`：validate、Windows capability probe、macOS checkpoint directory/F_FULLFSYNC recovery 全部 success。
- 本轮未在本地执行测试。

## 后续
- 保持 V1.0 冻结基线 23 个一级章节 / 269 个二级任务；01.01 进行中，01.02 未启动。
- 后续重点转向完成状态 checkpoint 的重试/恢复状态机审查，检查重复启动、输出已发布但 checkpoint 后续状态尚未更新时的幂等性。
- 仅在 `main` 工作，不创建分支。
