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

严格匹配的同目录 NULL-root A/B 使用相同 source/target basename，FileNameLength 均为 64 bytes；no-NUL 缓冲区 84 bytes，NUL 缓冲区 86 bytes，唯一变量为额外的 UTF-16 NUL。Win32文档一处说明FileNameLength不要求终止NUL，另一处又称FileName[1]为NUL-terminated wide-character string；两处文字存在张力，因此no-NUL组作为对照变量保留，不能预先称为无效输入。Microsoft Q&A工作人员也提示，单凭缺少NUL不能判定违反契约。

## Run 48969369830 结果

Windows job 150616419438：成功；Win32 HANDLE 原型测试、MSVC 配置、native C++ 编译和执行步骤全部成功。

| Case | API | Error | 目标绝对路径 / File ID |
|---|---:|---:|---|
| 同目录 NULL RootDirectory，无 NUL（FileNameLength说明允许不含终止NUL） | FALSE | 123 ERROR_INVALID_NAME | 目标不存在；source HANDLE 仍指向原路径 |
| 同目录 NULL RootDirectory，有 NUL | TRUE | 0 | 目标存在；source HANDLE 最终路径为目标；File ID 匹配 |
| 同目录非空 RootDirectory，有 NUL | FALSE | 87 ERROR_INVALID_PARAMETER | 目标不存在；source HANDLE 仍指向原路径 |
| 跨目录非空 RootDirectory，有 NUL | FALSE | 87 ERROR_INVALID_PARAMETER | 目标不存在；source HANDLE 仍指向原路径 |
| 绝对路径 + NULL RootDirectory，有 NUL | TRUE | 0 | 目标存在；source HANDLE 最终路径为目标；File ID 匹配 |

额外记录：
- 同目录及跨目录的非空 RootDirectory 变体在 NUL/no-NUL 两组中均观察到 87。对同目录非空RootDirectory，WDK说明若文件不移动到另一个目录，RootDirectory应为NULL，故该组仅作辅助观察；跨目录组才是主要契约诊断。
- 所有 case 的 source File ID 在调用前后稳定；CWD 恢复和 source/target 清理均成功。
- Run 48969369830 三个专项 job 全部成功：Linux 27 项 dir_fd 原型（2 项平台能力 skip）、祖先路径回归 4/4、正式 checkpoint/CLI 107/107；macOS 27 项（1 项平台能力 skip）、祖先路径回归 4/4、正式套件 107 项中 104 通过、3 项 Linux 专属 skip；Windows HANDLE 与 native C++ 探针 job success。
- 详细逐 case 数据见 resources/datasets/win32-file-rename-rootdirectory-probe-followup-56-279.csv。

## 解释边界

1. 绝对路径 + NULL RootDirectory + NUL 是有效正向对照；它成功不等于非空 RootDirectory HANDLE 方案可替代现有生产路径。
2. 同目录/跨目录非空 RootDirectory + NUL 返回 87 是本 runner 观察，尚未取得 NtSetInformationFile 的底层 NTSTATUS，也没有 ProcMon/WinDbg 原始捕获。不得据此宣称 Win32 API 不支持该文档形式。
3. Win32文档对终止NUL存在文字张力：FileNameLength说明说不要求终止NUL，FileName[1]说明又称NUL-terminated。no-NUL与NUL均作为对照变量报告实测结果，不能预先把no-NUL变体定性为无效输入。
4. 仍需在可控本地 Windows 环境按 56.279 手工规范采集 ProcMon/WinDbg 证据，并记录系统 build、符号版本及原始返回状态。

## 官方资料

- Microsoft Learn, FILE_RENAME_INFO (winbase.h)：https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info 。描述相对 FileName 与目录 HANDLE RootDirectory，以及按字节计的 FileNameLength。
- Microsoft Learn, SetFileInformationByHandle：https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileinformationbyhandle 。描述按文件信息类提交信息缓冲区和通过 GetLastError 获取失败信息。

本摘要只保存实验方法、项目观察和官方链接，不复制受版权限制的标准或手册全文。


## 目标目录HANDLE权限矩阵补充

参见 resources/datasets/win32-rootdirectory-access-mask-matrix-56-279.csv 和 resources/webpages/windows-rootdirectory-access-mask-matrix-56-279.md。

在同一跨目录basename、FileNameLength=88 bytes、NUL终止、dwBufferSize=110 bytes、相同source access/share、相同target share和CreateFileW flags条件下，RootDirectory DesiredAccess四种组合（0xA0、0x200A0、0xA2、0x200A2）均返回ERROR_INVALID_PARAMETER(87)。WDK推荐的最小权限0xA0没有解决问题；单独加入READ_CONTROL或FILE_ADD_FILE也没有改变结果。所有case目标不存在、source HANDLE最终路径及File ID保持、清理成功。

这不支持“仅由RootDirectory HANDLE请求权限过多造成87”的假设，但没有排除其他sharing、handle state、文件系统/filter或API wrapper原因。Windows job 150649719963在Run 48979796885中success。
