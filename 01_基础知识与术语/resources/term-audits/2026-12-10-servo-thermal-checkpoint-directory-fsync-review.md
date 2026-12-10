# 2026-12-10 专项审查：Servo thermal checkpoint父目录fsync失败

## 审查范围

56.231审查`servo_motor_thermal_profile_bootstrap_precision.py::_save_checkpoint_atomic`的原子保存顺序，重点区分临时文件同步、路径原子替换和父目录同步。

## 代码观察

1. 临时文件在checkpoint同目录创建。
2. 文本写入后执行`flush()`与文件`os.fsync()`。
3. 对目标checkpoint执行硬链接身份复核。
4. `os.replace(temp, checkpoint)`成功后将temporary_path置空。
5. 若平台提供`O_DIRECTORY`，对父目录描述符执行`os.fsync()`，并在finally中关闭目录描述符。
6. 因为replace发生在目录fsync之前，目录fsync失败时新路径已经可见，保存函数会抛出异常；此时不能把操作表述成“旧checkpoint保持不变”或“新checkpoint已获得掉电持久性保证”。

## 验证

新增端到端子进程测试，在checkpoint状态已变为COMPLETED后拦截目录fsync并注入EIO。测试结果：
- CLI非零退出；
- 新checkpoint仍可见且为COMPLETED，缓存中包含Bootstrap attempts；
- 结果输出未执行；
- CLI退出后父进程可重新取得sidecar flock；
- 移除注入后以同输入/同checkpoint重启CLI，resume_count=1，输出文件成功发布，checkpoint最终COMPLETED。

GitHub Actions：FRACAS/Taxonomy Run 48553098767 success；18模块174/174；checkpoint专项46/46；21/21 smoke tests；49/49 workflow steps。

## 结论

现有生产代码行为符合“原子替换后目录项同步失败则报告错误”的保守策略，无需把目录fsync错误降级为成功。本轮只补充端到端证据和文档。

## 限制

故障注入不模拟掉电。测试运行期间可见的目录项不代表断电后必然保留。未验证真实块设备/控制器掉电保护、ext4/XFS/Btrfs不同挂载配置、NFS/SMB/CIFS、容器跨主机卷或多主机写入。
