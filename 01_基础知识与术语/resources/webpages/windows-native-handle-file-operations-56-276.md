# Windows native HANDLE and file-operation API notes (56.276)

- Research date: 2026-12-12
- Scope: evaluate a Windows-native replacement for POSIX directory-FD-relative output publication and persistent sidecar locking.
- Status: API design review only; no native Windows implementation or runtime proof-of-concept in this task.

## Directory and reparse-point handles

Microsoft documents obtaining an existing directory HANDLE with `CreateFile` and `FILE_FLAG_BACKUP_SEMANTICS`. `FILE_FLAG_OPEN_REPARSE_POINT` changes normal reparse processing so that the reparse point itself is opened, allowing the caller to inspect and explicitly reject it rather than silently following it. A candidate should query `FILE_ATTRIBUTE_TAG_INFO` and define an explicit allow/deny policy for reparse tags. Directory HANDLE acquisition does not by itself prove every ancestor path component is free of reparse points.

- CreateFileW: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew
- Directory Handles: https://learn.microsoft.com/en-us/windows/win32/fileio/obtaining-a-handle-to-a-directory
- Reparse point behavior: https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-point-operations

## Identity and link-count inspection

`GetFileInformationByHandleEx` supports `FileIdInfo`, `FileStandardInfo`, and `FileAttributeTagInfo` classes. `FILE_ID_INFO` contains the volume serial number and a 128-bit FileId; compare both values to test whether two open handles refer to the same file on a single computer. `FILE_STANDARD_INFO.NumberOfLinks` provides the link count, while its Directory flag identifies directories.

- GetFileInformationByHandleEx: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getfileinformationbyhandleex
- FILE_ID_INFO: https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info
- FILE_STANDARD_INFO: https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_standard_info

## Lock and sharing model

`LockFileEx` supports shared or exclusive byte-range locks; `LOCKFILE_FAIL_IMMEDIATELY` avoids blocking while a conflicting lock exists. The handle must have GENERIC_READ or GENERIC_WRITE access. A candidate sidecar protocol should hold the same stable HANDLE and exclusive range for the full CLI lifecycle.

CreateFile share modes are checked against existing opens. Omitting `FILE_SHARE_DELETE` prevents later opens that request delete access; Microsoft notes that delete access allows both deletion and rename. This is a useful cooperative rename/delete restriction while a sidecar HANDLE is held, but not a universal security boundary against administrators, kernel actors, filesystem filters, or remote filesystem implementations.

- LockFileEx: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-lockfileex
- CreateFileW share modes: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew
- Creating and Opening Files: https://learn.microsoft.com/en-us/windows/win32/fileio/creating-and-opening-files

## DACL inspection by handle

`GetSecurityInfo` retrieves a security descriptor for an object identified by HANDLE. Reading owner/group/DACL requires READ_CONTROL on the opened handle. The API documentation explicitly says GetSecurityInfo does not handle race conditions if another thread changes the security descriptor concurrently. Therefore DACL inspection is an input to an access-control policy, not a race-free lock or a standalone safety guarantee.

- GetSecurityInfo: https://learn.microsoft.com/en-us/windows/desktop/api/Aclapi/nf-aclapi-getsecurityinfo
- File Security and Access Rights: https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights

## Directory-handle-relative rename candidate

`SetFileInformationByHandle` supports `FileRenameInfo`; the source HANDLE must have the required access for the requested operation (renaming requires DELETE access). `FILE_RENAME_INFO.RootDirectory` may be a directory HANDLE when `FileName` is relative. `ReplaceIfExists=TRUE` replaces an existing target by name. This is a more suitable directory-object-relative rename candidate than a purely absolute-path `ReplaceFileW` call.

Crucially, the structure does not accept an expected target FileId as a condition. A pre-rename FileId check therefore remains a TOCTOU precondition, not atomic compare-and-swap. It also does not demonstrate that temporary-file creation itself is parent-HANDLE-relative: the temp creation/staging sequence, same-volume constraint, and cleanup semantics still require an executable prototype.

- SetFileInformationByHandle: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileinformationbyhandle
- FILE_RENAME_INFO: https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info
- FILE_INFO_BY_HANDLE_CLASS: https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ne-minwinbase-file_info_by_handle_class

## Recommended prototype cases

1. Open a private test directory with BACKUP_SEMANTICS; compare HANDLE FileId before and after parent rename/recreate.
2. Open final-component symlink/junction/reparse point with OPEN_REPARSE_POINT and verify the tag-based fail-closed policy.
3. Create two processes opening the same persistent sidecar; test LockFileEx exclusive contention, process termination, handle closure, and stable sidecar lifetime.
4. Hold a sidecar HANDLE without FILE_SHARE_DELETE; attempt rename/delete from a second process and record outcomes for NTFS and any supported alternate filesystem.
5. Create a temp file on the target volume, then rename by SetFileInformationByHandle with RootDirectory set to the open output directory HANDLE; test ReplaceIfExists on absent/present targets, target open handles/sharing modes, cleanup, and directory rename/recreate.
6. Force a competing writer to change target FileId between precheck and rename; document the remaining name-based race rather than treating the FileId precheck as CAS.
7. Query DACL by HANDLE with READ_CONTROL and inject/observe descriptor changes between query and use to define how much assurance is realistic.

No Windows production lock/output writer was implemented or validated in 56.276.
