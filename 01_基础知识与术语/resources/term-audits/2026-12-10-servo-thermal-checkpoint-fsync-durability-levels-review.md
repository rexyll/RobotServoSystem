# 2026-12-10 专项审查：Servo thermal checkpoint macOS fsync/F_FULLFSYNC持久性等级

## 研究发现

- macOS 26.7 `fsync(2)`：将主机修改提交到设备，但设备可能仍有易失写缓存。
- macOS 26.7 `fcntl(2)`：`F_FULLFSYNC`在fsync语义上额外请求驱动器刷新缓存；对同一设备先前fsync写入执行queue drain/barrier；手册列出APFS等文件系统实现，但耗时可能明显增加，且部分设备可能忽略请求。
- `F_BARRIERFSYNC`只提供顺序barrier，不是强制持久性的替代。
- CPython在构建头文件提供该宏时才把`F_FULLFSYNC`暴露到`fcntl`；项目不硬编码整数值。

## 运行时证据

GitHub Actions macOS 26.7.2 arm64 / CPython 3.15.2：
- `fcntl.F_FULLFSYNC`存在；
- 普通文件fd F_FULLFSYNC成功；
- 目录fd F_FULLFSYNC成功；
- `os.replace`后重新打开的父目录fd F_FULLFSYNC成功；
- CLI `--checkpoint-durability macos-fullfsync`完成合成checkpoint并输出匹配metadata。

Runner底层临时目录卷文件系统类型未采集，不据此认定APFS。

## 实现决策

1. 默认`os-fsync`保留，避免所有用户被迫承担设备队列flush时延。
2. 新增opt-in `macos-fullfsync`模式，限定Darwin并要求运行时`fcntl.F_FULLFSYNC`存在。
3. 临时文件内容和父目录replace项均调用F_FULLFSYNC，不仅同步数据文件。
4. 不支持/常量缺失时在checkpoint lock/file访问前拒绝；执行错误向上抛出，不降级。
5. checkpoint v2 schema追加optional `durability_policy`对象，不增加required字段、不改变format_version；旧v2文件继续恢复。policy在保存时加入integrity hash并返回CLI结果。
6. policy字段记录请求的API和平台，不充当sync完成证明；目录强刷新若在replace后失败仍需区分当前可见和持久性未知。

## CI证据

- 首轮功能提交Run [48558217173](https://github.com/rexyll/RobotServoSystem/actions/runs/48558217173) success：Linux 18模块179/179、21 CLI smoke、49工作流步骤；macOS 51测试48通过/3 Linux专用skip，9/9步骤，强刷新CLI smoke成功。
- 最终兼容性回归Run [48558731218](https://github.com/rexyll/RobotServoSystem/actions/runs/48558731218) success：Linux 18模块180/180、checkpoint52/52、21 CLI smoke、49步骤；macOS checkpoint52项49通过/3 Linux专用skip，9/9步骤，强刷新CLI smoke成功。

## 结论与限制

采用双等级声明是合理的：保留默认普通系统fsync，提供macOS opt-in设备缓存刷新请求。F_FULLFSYNC不是独立硬件持久性认证。没有真实断电、掉电波形、存储设备固件或桥接器测试；也没有对强刷耗时做统计意义上的性能测试。该设计只覆盖checkpoint，不自动覆盖sidecar metadata和CLI最终结果文件。
