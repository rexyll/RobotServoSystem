# 2026-12-10 专项审查：Servo thermal checkpoint真实macOS目录fsync CI

## 配置审查

- 在`.github/workflows/servo-fracas-taxonomy-validation.yml`中新增独立作业`checkpoint-directory-fsync-macos`。
- 固定runner标签`macos-26`，Python使用setup-python的`3.x`。
- 先输出Darwin平台探测信息，再执行checkpoint专项unittest模块。
- 原Linux validate作业保留原有全量测试和21项CLI smoke test。

## 实际运行信息

FRACAS/Taxonomy Run 48555741897，commit `7cee990ce911c971c28f28d8de42a3bc632e5b13`：

- macOS 26.7.2 / Darwin / arm64 / Python 3.15.2；
- `O_DIRECTORY` available = true；
- `fcntl.flock` available = true；
- 目录描述符打开和`S_ISDIR`校验成功；
- 目录`os.fsync`返回success。

## 测试结果

macOS作业8/8步骤成功。48项checkpoint测试执行6.919秒，45项通过、3项Linux专属进程控制测试跳过。目录EIO恢复、无O_DIRECTORY回退、非目录描述符拒绝及结果原子发布目录fsync故障测试均通过。

Linux validate作业18模块176/176、checkpoint48/48（21.369秒）、21/21 CLI smoke test、49/49步骤通过。整个Run success。

## 解释边界

macOS runner本机目录fsync调用成功，不证明其底层临时目录文件系统之外的文件系统行为。未采集临时目录具体文件系统类型。macOS fsync手册提醒设备端缓存和写入重排可能影响真实掉电结果；当前代码未使用F_FULLFSYNC。3项Linux专属SIGSTOP/SIGCONT/SIGKILL测试在macOS按条件跳过，不记为通过。

## 结论

本轮完成真正的macOS CI验证，而非平台模拟。56.232的回退分支在macOS runner中通过将O_DIRECTORY标志设为0来验证，真实Darwin目录打开与fsync syscall也单独成功。没有对其他Unix系统、文件系统挂载条件或硬件掉电作扩大声明。
