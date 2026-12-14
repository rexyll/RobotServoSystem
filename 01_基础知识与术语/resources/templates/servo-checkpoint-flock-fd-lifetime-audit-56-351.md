# Linux flock fd / fork 生命周期审计记录模板

## 环境
- OS / kernel：
- Python：
- Filesystem：
- Test revision：

## 测试结果

| 用例 | 命令/脚本 | 结果 | 日志或证据 |
|---|---|---|---|
| dup 最后引用 | test_dup_descriptor_keeps_lock_until_last_duplicate_closes | | |
| 同 PID 独立 open | test_independent_open_in_same_process_has_distinct_lock_description | | |
| fork 继承 | test_fork_inherits_non_inheritable_descriptor_and_holds_lock_after_parent_close | | |
| exec CLOEXEC | test_exec_closes_non_inheritable_lock_descriptor | | |
| os._exit | test_owner_process_os_exit_releases_lock_when_no_descriptor_is_inherited | | |

## 必须逐项确认
- [ ] dup 和独立 open 使用不同测试步骤，未混淆 open-file description。
- [ ] parent close 后，fork child 的 fd 仍可维持锁。
- [ ] FD_CLOEXEC 不被误解为阻止 fork 继承。
- [ ] process exit 只有在不存在其他共享引用时才据此判断锁释放。
- [ ] 测试没有修改生产锁协议或 checkpoint 文件。

## 证据边界
记录内核、文件系统、Python 版本与 CI job。明确区分独立 Linux 测试模型和生产 checkpoint 锁实现。
