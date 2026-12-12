# Win32 RootDirectory directory-HANDLE access-mask matrix (56.279)

获取日期：2026-12-12  
证据等级：E2（GitHub-hosted Windows runner 原生 SDK C++ 实验；不构成 Windows API 根因判定或平台认证）。

## 目的

测试非空 RootDirectory 相对重命名返回 ERROR_INVALID_PARAMETER (87) 是否由目标目录 HANDLE 请求权限过多导致。Microsoft WDK 建议 RootDirectory HANDLE 仅请求 FILE_TRAVERSE | FILE_READ_ATTRIBUTES，以避免它与系统内部相对打开目标目录项时所请求的 FILE_WRITE_DATA | SYNCHRONIZE 发生共享冲突。

本轮以该建议作为基准，分别增加 READ_CONTROL 和 FILE_ADD_FILE，构成四档 access-mask 矩阵。

## 严格固定条件

- Runner：Windows Server 2025，RtlGetVersion 报告 10.0 build 26100。
- 文件系统：C: / NTFS。
- 源文件与目标目录位于同一卷，但不同目录。
- FileName：合法相对 basename，缓冲区包含 UTF-16 NUL；FileNameLength 不含 NUL。
- 四个 profile 使用完全相同的 source/target basename：cross-dir-root-handle-access-mask。
- FileNameLength = 88 bytes；dwBufferSize = 110 bytes（offsetof(FileName)=20 + 88 + 2）。
- 源 HANDLE：GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL，share=READ|WRITE|DELETE。
- 目标目录 HANDLE：所有 profile 使用相同 share=READ|WRITE|DELETE、OPEN_EXISTING 和 FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT；只改变 DesiredAccess。
- ReplaceIfExists=FALSE；目标在每个 case 前不存在。
- 每个 case 使用相同文件名，但在下一 case 前单独清理。调用后分别检查 source HANDLE 最终路径、目标绝对路径可见性、File ID、CWD 恢复与清理。

## 结果

| Profile | DesiredAccess | Result | Target path | Source identity |
|---|---|---|---|---|
| WDK minimum | FILE_TRAVERSE + FILE_READ_ATTRIBUTES (0xA0) | FALSE / 87 | absent | unchanged |
| minimum + READ_CONTROL | FILE_TRAVERSE + FILE_READ_ATTRIBUTES + READ_CONTROL (0x200A0) | FALSE / 87 | absent | unchanged |
| minimum + FILE_ADD_FILE | FILE_TRAVERSE + FILE_READ_ATTRIBUTES + FILE_ADD_FILE (0xA2) | FALSE / 87 | absent | unchanged |
| legacy both extras | FILE_TRAVERSE + FILE_READ_ATTRIBUTES + READ_CONTROL + FILE_ADD_FILE (0x200A2) | FALSE / 87 | absent | unchanged |

All four cases report stable source File ID, target absent, CWD restored and source/target cleanup successful. Windows HANDLE test job, MSVC build and native probe all succeeded in workflow Run 48979796885, job 150649719963.

## Interpretation

1. The WDK-recommended minimal directory access mask did not resolve error 87.
2. Adding READ_CONTROL alone or FILE_ADD_FILE alone did not change the result.
3. The hypothesis “the target directory HANDLE fails only because the caller requested excessive rights” is not supported by this matrix for the tested Windows Server 2025 / NTFS environment.
4. This does not rule out other share-mode, handle-state, object-manager, file-system, filter-driver or API-wrapper causes. No kernel debugger trace or raw NTSTATUS was collected.
5. The WDK structure documentation states that RootDirectory is NULL when the file is not moved to a different directory; simple same-directory rename is described with a NULL RootDirectory. Therefore, same-directory non-NULL RootDirectory cases remain auxiliary observations. Cross-directory tests are the primary conformance diagnostic.
6. The Win32 page says a terminating NUL is not required by FileNameLength, while its FileName[1] member is described as NUL-terminated. Preserve both statements as a documentation wording tension. Do not classify no-NUL experiments as invalid solely from the member label; report observed behavior separately.

## References

- Microsoft Learn, FILE_RENAME_INFORMATION (ntifs.h): https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information — RootDirectory use, same-directory vs cross-directory forms, and suggested FILE_TRAVERSE | FILE_READ_ATTRIBUTES access.
- Microsoft Learn, FILE_RENAME_INFO (winbase.h): https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info — Win32 relative RootDirectory and FileNameLength / NUL wording.
- Microsoft Learn, File access rights constants: https://learn.microsoft.com/en-us/windows/win32/fileio/file-access-rights-constants — FILE_WRITE_DATA for a directory corresponds to adding a file (FILE_ADD_FILE).

This record is diagnostic evidence, not a production implementation recommendation.
