# Bootstrap checkpoint F_FULLFSYNC 失败恢复与延迟观测审查

日期：2026-12-10  
研究游标：56.235  
范围：checkpoint 临时文件同步、原子替换后的父目录同步，以及两种同步策略的延迟对比。

## 设计审查

### 替换前：checkpoint 临时文件强刷新失败

预期行为：临时文件的 `F_FULLFSYNC` 抛出 `EIO` 时，不执行 `os.replace`；既有 checkpoint 字节保持不变；临时文件被清理；锁 context 退出并释放 flock。移除故障注入后，同一 checkpoint 可以重新获取锁、通过完整性校验并保存。

### 替换后：父目录强刷新失败

预期行为：文件描述符上的 `F_FULLFSYNC` 已成功，`os.replace` 已使新 checkpoint 当前可见；父目录 `F_FULLFSYNC` 抛出 `EIO` 时，异常向上传递，不回滚新文件、不宣称旧 checkpoint 仍在，也不宣称目录项已具备掉电持久性。锁 context 必须退出并释放；重新获取锁后可以验证可见 checkpoint 并重试保存。

两种失败窗口不对称，测试必须分别检查文件内容/完整性、临时文件清理、锁可重新获取和恢复路径。

## 延迟观测审查

- 同一 macOS runner、同一临时目录，比较 `os.fsync` 与 `fcntl.F_FULLFSYNC`。
- 文件操作与父目录操作分别计时，计时区间只覆盖同步系统调用本身。
- 每种策略交错执行，使用预热轮次；CI 记录样本量以及 p50/p95/p99、均值和范围。
- 原始 JSON 作为 GitHub Actions artifact 保存，并记录 macOS 版本、CPU架构和Python版本。
- 不采集或推断runner底层文件系统/块设备身份；不模拟掉电，不证明驱动器/控制器遵从刷新请求。

## 验收清单

1. 替换前文件 F_FULLFSYNC EIO：旧 checkpoint 不变、临时文件清理、锁释放、重试成功。
2. 替换后目录 F_FULLFSYNC EIO：新 checkpoint 可见且完整性有效、持久性标记为未确认、锁释放、重试成功。
3. macOS runner 对两种策略分别采集文件/目录同步耗时；每种组合有效样本数达到 CI 配置。
4. Linux现有FRACAS/Taxonomy测试、macOS checkpoint专项测试及真实强刷新CLI smoke均通过。
5. 报告只总结当前runner观测，不将其扩展为硬件级掉电持久性结论。

## 当前证据状态

代码、故障注入和计时脚本已提交 main；待 Run #218 完成后补录各 job 结果、实际样本统计与 artifact 标识。此前 Run #217 因 workflow heredoc 结束标记位置错误，在 job 启动前失败；已修正并重新触发。Run #217 不计入测试结果。
