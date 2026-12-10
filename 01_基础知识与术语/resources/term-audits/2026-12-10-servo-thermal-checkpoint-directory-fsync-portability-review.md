# 2026-12-10 专项审查：Servo thermal checkpoint目录fsync跨平台回退

## 审查范围

56.232复核`servo_motor_thermal_profile_bootstrap_precision.py::_save_checkpoint_atomic`在`O_DIRECTORY`不可用时的行为，并检查目录描述符类型验证及同步失败策略。

## 旧实现观察

原实现通过：

```python
if hasattr(os, "O_DIRECTORY"):
    directory_fd = os.open(str(path.parent), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
```

当Python运行时未暴露`O_DIRECTORY`扩展常量时，分支整体不执行；父目录没有同步错误，调用方可能把没有完成目录fsync的保存当作成功。

## 新实现观察

- 新增`_fsync_directory`，使用`os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)`。
- 打开后立刻使用`os.fstat(fd)`及`stat.S_ISDIR`验证描述符确实关联目录。
- 若不是目录，抛出`OSError(ENOTDIR)`；finally关闭描述符。
- 验证成功后无条件调用`os.fsync(fd)`。
- `_save_checkpoint_atomic`在`os.replace`后无条件调用helper，不再静默跳过。
- 目录fsync返回`EINVAL`、`EIO`或其他错误时，仍向上抛出；replace已成功时当前路径的新文件可能可见，但崩溃/掉电持久性未确认。

## 测试设计

新增两项测试：
1. 将可选`O_DIRECTORY`标志模拟为0，观察保存过程依次fsync普通临时文件和父目录，期望`[False, True]`。
2. 将目录打开返回的描述符重定向到普通文件，期望收到`ENOTDIR`，并确认描述符被关闭。

56.231既有端到端EIO故障注入测试去除“必须存在O_DIRECTORY”的跳过条件，只保留POSIX flock前提。

## 结论

56.232修复静默跳过问题，不把可选扩展标志作为目录fsync能力的代理。目录fsync仍由运行时/文件系统实际结果决定；失败即明确失败。该实现策略不等于跨所有Unix平台和文件系统已验证。

## 验证边界

代码提交`e33d6d7c94c9d4eb8921daa80ec99ba2c7be76bc`。FRACAS/Taxonomy Run 48554320893 success：18模块176/176；checkpoint专项48/48（29.368秒）；21/21 CLI smoke tests；49/49 workflow steps。文档索引提交的Run 48554710240同样成功并复验176/176。没有macOS/FreeBSD等实际平台测试，也没有掉电、硬件缓存或真实伺服轴验证。


## 最终复核

- 代码测试提交`e33d6d7c94c9d4eb8921daa80ec99ba2c7be76bc`：Run 48554320893 success。
- 文档索引提交`80e9254745a1f01d1c31eed4b714f457a47bc706`：Run 48554710240 success。
- 两轮均18模块176/176、checkpoint48/48、21/21 CLI smoke、49/49工作流步骤。
- 独立Servo safety timing audit Run 48554710349 success，但不作为目录fsync实现的直接证据。
