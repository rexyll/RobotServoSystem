# Win32 FILE_RENAME_INFO RootDirectory follow-up probe (56.279)

获取日期：2026-12-12  
项目证据等级：E2（GitHub-hosted Windows runner 实验，不是 API 根因证明或平台兼容性认证）。

## 环境与构造

- Runner：Windows Server 2025，RtlGetVersion 报告 10.0 / build 26100。
- 临时卷：C:，文件系统 NTFS。
- 原生调用：Windows SDK FILE_RENAME_INFO + SetFileInformationByHandle(FileRenameInfo)；MSVC C++17 编译。
- 使用 offsetof(FILE_RENAME_INFO, FileName) 计算文件名偏移。
- FileNameLength 按 UTF-16 名称的字节数设置，不包含末尾 NUL；缓冲区大小在 NUL 组增加 sizeof(WCHAR)。
- 每个 case 独立创建 source 文件；调用后在恢复 CWD 和关闭 source HANDLE 之前，查询 source HANDLE 最终路径、目标绝对路径和 File ID；最后单独恢复 CWD、关闭句柄并清理临时文件。

严格匹配的同目录 NULL-root A/B 使用相同 source/target basename，FileNameLength 均为 64 bytes；no-NUL 缓冲区 84 bytes，NUL 缓冲区 86 bytes，唯一变量为额外的 UTF-16 NUL。该 no-NUL 组是刻意构造的负向诊断输入：Win32 结构文档将 FileName 描述为 NUL-terminated，而 FileNameLength 不计入终止符；不能把“长度不计入 NUL”解释成“缓冲区不需要 NUL”。

## Run 48969369830 结果

Windows job 150616419438：成功；Win32 HANDLE 原型测试、MSVC 配置、native C++ 编译和执行步骤全部成功。

| Case | API | Error | 目标绝对路径 / File ID |
|---|---:|---:|---|
| 同目录 NULL RootDirectory，无 NUL（诊断负向输入） | FALSE | 123 ERROR_INVALID_NAME | 目标不存在；source HANDLE 仍指向原路径 |
| 同目录 NULL RootDirectory，有 NUL | TRUE | 0 | 目标存在；source HANDLE 最终路径为目标；File ID 匹配 |
| 同目录非空 RootDirectory，有 NUL | FALSE | 87 ERROR_INVALID_PARAMETER | 目标不存在；source HANDLE 仍指向原路径 |
| 跨目录非空 RootDirectory，有 NUL | FALSE | 87 ERROR_INVALID_PARAMETER | 目标不存在；source HANDLE 仍指向原路径 |
| 绝对路径 + NULL RootDirectory，有 NUL | TRUE | 0 | 目标存在；source HANDLE 最终路径为目标；File ID 匹配 |

额外记录：
- 同目录及跨目录的非空 RootDirectory 变体在 NUL/no-NUL 两组中均观察到 87；无 NUL 仅属负向诊断输入。
- 所有 case 的 source File ID 在调用前后稳定；CWD 恢复和 source/target 清理均成功。
- Run 48969369830 三个专项 job 全部成功：Linux 27 项 dir_fd 原型（2 项平台能力 skip）、祖先路径回归 4/4、正式 checkpoint/CLI 107/107；macOS 27 项（1 项平台能力 skip）、祖先路径回归 4/4、正式套件 107 项中 104 通过、3 项 Linux 专属 skip；Windows HANDLE 与 native C++ 探针 job success。
- 详细逐 case 数据见 resources/datasets/win32-file-rename-rootdirectory-probe-followup-56-279.csv。

## 解释边界

1. 绝对路径 + NULL RootDirectory + NUL 是有效正向对照；它成功不等于非空 RootDirectory HANDLE 方案可替代现有生产路径。
2. 同目录/跨目录非空 RootDirectory + NUL 返回 87 是本 runner 观察，尚未取得 NtSetInformationFile 的底层 NTSTATUS，也没有 ProcMon/WinDbg 原始捕获。不得据此宣称 Win32 API 不支持该文档形式。
3. no-NUL 变体不是有效的 NUL-terminated FileName 正向调用；它只保留为负向诊断输入，不用于论证 RootDirectory 参数是否合法。
4. 仍需在可控本地 Windows 环境按 56.279 手工规范采集 ProcMon/WinDbg 证据，并记录系统 build、符号版本及原始返回状态。

## 官方资料

- Microsoft Learn, FILE_RENAME_INFO (winbase.h)：https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info 。描述相对 FileName 与目录 HANDLE RootDirectory，以及按字节计的 FileNameLength。
- Microsoft Learn, SetFileInformationByHandle：https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileinformationbyhandle 。描述按文件信息类提交信息缓冲区和通过 GetLastError 获取失败信息。

本摘要只保存实验方法、项目观察和官方链接，不复制受版权限制的标准或手册全文。
