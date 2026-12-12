# Win32 FILE_RENAME_INFO RootDirectory diagnostic matrix (56.278)

## Documented API contract

Microsoft's Win32 `FILE_RENAME_INFO` page states that `RootDirectory` may be a directory HANDLE when `FileName` is relative. `FileNameLength` is measured in bytes and a terminating NUL is not required: <https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info>.

The WDK `FILE_RENAME_INFORMATION` page describes the native rename contract in greater detail: the source needs DELETE access; the target directory needs permission to create the new entry; a same-directory simple rename typically uses NULL RootDirectory; a relative cross-directory rename uses the target directory HANDLE. This is a driver/native document, not a substitute for the Win32 user-mode page: <https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information>.

A Microsoft External Staff Moderator answered a related error-87 report and noted that the error alone does not identify which member was rejected or establish a contract violation. That thread is diagnostic guidance, not normative API documentation: <https://learn.microsoft.com/en-us/answers/questions/6055920/setfileinformationbyhandle-filerenameinfo-returns>.

## Hosted runner matrix

Environment:
- Windows Server 2025, build 26100.
- Python 3.15.2, 64-bit.
- NTFS volume, local C: temporary directory.
- Source handle requested GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL.
- Destination directory HANDLE requested FILE_TRAVERSE | FILE_READ_ATTRIBUTES | READ_CONTROL | FILE_ADD_FILE, share mode FILE_SHARE_ALL.
- Source and destination directories reside on the same volume.
- FILE_RENAME_INFO size: 24 bytes; field offsets 0, 8, 16 and 20.

| Probe | RootDirectory | FileName | Result |
|---|---|---|---|
| Absolute-path positive control | NULL | fully-qualified path | success |
| Cross-directory relative target | target directory HANDLE | basename | ERROR_INVALID_PARAMETER (87) |
| Same-directory relative target | same directory HANDLE | basename | ERROR_INVALID_PARAMETER (87) |
| Current-directory-relative control | NULL | basename while process CWD is target directory | success |
| Cross-directory target HANDLE without OPEN_REPARSE_POINT | target directory HANDLE | basename | ERROR_INVALID_PARAMETER (87) |
| Cross-directory target HANDLE with extra FILE_LIST_DIRECTORY | target directory HANDLE | basename | ERROR_INVALID_PARAMETER (87) |

The relative target buffer records UTF-16LE bytes and `FileNameLength` as the exact byte count. The CI log includes the full buffer hex, field offsets, access masks, share mode, filesystem and runner build. The cross-directory test is the important one: it tests the documented different-directory relative-name case, uses a same-volume local NTFS target and includes source DELETE and target create-entry access.

## Interpretation

The successful absolute-path and NULL-root/current-directory controls show that the source handle, general replace operation, and relative-name encoding are functional in the same environment. The non-NULL RootDirectory variants all fail with error 87, including cross-directory, no-OPEN_REPARSE_POINT and additional-LIST_DIRECTORY cases.

This does not establish that Win32 disallows RootDirectory; the public Win32 page expressly documents it. It also does not prove that the error is caused by access rights, ctypes structure packing, the filesystem, or a Windows API defect. The next step is a native C/C++ program using the SDK's FILE_RENAME_INFO definition and the same controlled source/target setup. If the native program reproduces error 87, inspect the call in Process Monitor/WinDbg and keep the issue unresolved rather than adding an undocumented production workaround.

The separate test that attempts to move an open directory HANDLE is skipped on the hosted runner because that directory move returned ERROR_ACCESS_DENIED (5); the old-HANDLE reuse scenario is not yet tested.
