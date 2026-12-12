# Win32 FileRenameInfo / FileRenameInfoEx 跨目录 RootDirectory A/B（56.279）

## 目的

在已复现跨目录相对 basename + 非空 RootDirectory HANDLE 返回 Win32 错误 87 的基础上，比较公开 Win32 基础重命名信息类与扩展信息类，排除“仅因选择 legacy FileRenameInfo”这一单一解释。

## 官方接口依据

- Microsoft Learn 的 FILE_INFO_BY_HANDLE_CLASS 枚举公开列出 FileRenameInfo 与 FileRenameInfoEx，并说明这类信息通过 SetFileInformationByHandle 设置：
  https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ne-minwinbase-file_info_by_handle_class
- Microsoft MS-FSCC 2.4.43 定义 FILE_RENAME_INFORMATION_EX 的 Flags、Reserved、RootDirectory、FileNameLength 和变长 FileName；FileNameLength 以字节计，应用长度字段判定名称内容；RootDirectory 表示相对目标目录 HANDLE。该规范还规定网络操作中 RootDirectory 必须为 0，本实验仅测试本地 NTFS：
  https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fscc/4217551b-d2c0-42cb-9dc1-69a716cf6d0c

## 控制变量

| 字段 | Legacy | Extended |
|---|---|---|
| Windows | Server 2025 build 26100 | 同左 |
| 文件系统 | C: NTFS | 同左 |
| source / target | 同卷不同目录 | 同左 |
| RootDirectory | 非空目标目录 HANDLE | 同左 |
| RootDirectory DesiredAccess | 0xA0（FILE_TRAVERSE + FILE_READ_ATTRIBUTES） | 同左 |
| Source HANDLE access/share | 同一探针配置 | 同左 |
| Target HANDLE share/open flags | 同一探针配置 | 同左 |
| basename | cross-dir-root-handle-access-mask | 同左 |
| FileNameLength | 88 bytes | 88 bytes |
| dwBufferSize | 110 bytes | 110 bytes |
| UTF-16 NUL | 追加 | 追加 |
| replace semantics | ReplaceIfExists=FALSE | Flags=0 |
| 唯一变量 | FileRenameInfo | FileRenameInfoEx |

## 结果

| Case | Win32 info class | API | GetLastError | target | source File ID / HANDLE path | cleanup |
|---|---|---|---:|---|---|---|
| legacy-wdk-minimum | FileRenameInfo (3) | FALSE | 87 | 不存在 | File ID稳定，HANDLE最终路径未变 | 成功 |
| extended-wdk-minimum | FileRenameInfoEx (22) | FALSE | 87 | 不存在 | File ID稳定，HANDLE最终路径未变 | 成功 |

扩展类日志还记录：target GetFileAttributes 返回 INVALID_FILE_ATTRIBUTES / ERROR_FILE_NOT_FOUND (2)，target CreateFileW 返回 ERROR_FILE_NOT_FOUND (2)；source File ID 前后相同；CWD恢复成功；source/target清理成功。探针进程完成后临时根目录清理成功。

## 结论边界

1. 在该 Windows Server 2025 / NTFS runner 上，切换到公开 FileRenameInfoEx 且 Flags=0 未改变跨目录 RootDirectory 返回 87 的观察结果。
2. 这不证明 Win32 契约不支持非空 RootDirectory，也不确定具体拒绝字段。它只削弱“legacy 信息类自身是唯一原因”的假设。
3. 该矩阵没有采集 NtSetInformationFile 原始 NTSTATUS，也没有本机 ProcMon / WinDbg trace；不能区分 Win32 wrapper、I/O manager、对象管理器、共享冲突、文件系统或 minifilter 等层次。
4. 不使用 NtSetInformationFile 作为生产修复。若要做底层诊断，应采用单独、可关闭、与生产代码隔离的用户态实验，并记录函数可用性、NTSTATUS、IO_STATUS_BLOCK.Status、信息类、结构字节和映射后的 Win32 error。
5. POSIX 可信 root FD 产品语义未定；本实验不改变生产 writer、checkpoint、锁协议或 CLI。

## 复现来源

- Probe commit: 02529883c7ce76cf7b4e11ca7ea2428726ed16d6
- Specialized CI run: https://github.com/rexyll/RobotServoSystem/actions/runs/48980896735
- Windows job: https://github.com/rexyll/RobotServoSystem/actions/runs/48980896735/job/150653260116
- Validation run: https://github.com/rexyll/RobotServoSystem/actions/runs/48980896788
- The data is a hosted-runner observation, not a test on the user's local Windows machine or production filesystem.