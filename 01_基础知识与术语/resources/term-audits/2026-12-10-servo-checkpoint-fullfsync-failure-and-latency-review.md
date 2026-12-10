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

## 最终CI证据（Run #227）

GitHub Actions [Run #227](https://github.com/rexyll/RobotServoSystem/actions/runs/48563582885) overall success，验收提交：`c6190877b3cc59b6051621ed189849f4a61a0d2f`。

- Linux：18个测试模块、182/182测试通过；checkpoint专项54/54；21/21合成CLI smoke。
- macOS：26.7.2 / arm64 / Python 3.15.2；checkpoint专项54项中51通过、3项Linux进程控制测试跳过；目录/文件/replace后父目录F_FULLFSYNC探测均成功；强刷新CLI smoke和benchmark全部成功。
- 基准：每种同步策略、每种操作100个有效样本，预热8轮，payload准确4096字节。原始JSON归档于`resources/datasets/servo-checkpoint-durability-benchmark-run-227.json`。
- Artifact：[16414285521](https://github.com/rexyll/RobotServoSystem/actions/runs/48563582885/artifacts/16414285521)，ZIP SHA-256 `3f491a37f372063d5d4c884e42269ad9b5028f1f3984fa4e3546c51584d130d9`。

## 实测延迟（µs）

| 对象 | 策略 | p50 | p95 | p99 | mean |
|---|---|---:|---:|---:|---:|
| 文件fd | os.fsync | 173.833 | 370.106 | 455.805 | 197.342 |
| 文件fd | F_FULLFSYNC | 1,011.458 | 1,673.219 | 2,674.523 | 1,102.573 |
| 父目录fd | os.fsync | 2.875 | 8.509 | 17.065 | 4.115 |
| 父目录fd | F_FULLFSYNC | 880.938 | 1,943.271 | 3,630.627 | 1,047.751 |

F_FULLFSYNC/os.fsync的p50比值：文件fd 5.82×；父目录fd 306.41×。父目录普通fsync p50本身仅2.875 µs，倍率不宜脱离绝对时延解释。

## 过程记录

- Run #217因workflow heredoc结束标记位置错误，在job启动前失败；修正YAML。
- Run #218因新增测试误用不包含checkpoint schedule字段的算法fixture，两个新用例在checkpoint初始化前发生KeyError；改为合法checkpoint run-definition。
- Run #225在修正fixture后Linux validate成功，macOS runner当时仍排队。
- Run #227以精确4 KiB payload完整执行Linux和macOS job并成功，作为最终验收证据。

## 最终结论

故障注入验证了replace前失败保留旧checkpoint、replace后目录同步失败时新checkpoint可见但持久性未确认，以及两种路径均可释放锁并重试恢复。当前GitHub-hosted macOS runner观测到F_FULLFSYNC延迟明显高于普通fsync，特别是父目录同步。保留默认`os-fsync`、将`macos-fullfsync`作为显式opt-in与样本结果一致。

测量只代表一次GitHub-hosted macOS临时卷；底层文件系统和设备身份未采集，100样本不构成长期分布或设备群体统计。没有物理掉电、控制器缓存或真实伺服硬件验证。故障注入是Python调用边界的mock，不是存储介质实际返回EIO。
