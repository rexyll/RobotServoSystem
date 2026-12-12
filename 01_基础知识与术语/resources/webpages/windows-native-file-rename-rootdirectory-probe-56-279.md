# Native Win32 FILE_RENAME_INFO RootDirectory probe (56.279)

## Probe implementation

The project now builds `resources/tools/win32_file_rename_rootdirectory_native_probe.cpp` with MSVC and the Windows SDK. It uses SDK `FILE_RENAME_INFO`, `CreateFileW`, and `SetFileInformationByHandle`, not a manually declared ctypes structure. It captures the volume filesystem, OS build through `RtlGetVersion`, SDK structure size/field offset, UTF-16 buffer bytes, API return and immediate GetLastError.

## Observed results on GitHub-hosted Windows Server 2025 runner

- Windows version: 10.0 build 26100 (RtlGetVersion).
- Volume: C:, NTFS.
- SDK FILE_RENAME_INFO size: 24 bytes; FileName offset 20.
- Fully qualified absolute destination with RootDirectory=NULL: success.
- Cross-directory basename with a destination directory HANDLE: ERROR_INVALID_PARAMETER (87), with or without an appended UTF-16 NUL.
- Same-directory basename with RootDirectory=NULL and process CWD set to target directory: observations are inconsistent across runs for the no-NUL form; a NUL-terminated variant returned TRUE. The no-NUL result and target visibility need a stricter follow-up. Do not claim a stable finding from this control.

The key result is that the documented cross-directory RootDirectory HANDLE form still returns 87 in a native SDK call. This rules out ctypes as the only possible source of the error, but does not identify the failing parameter or establish a Windows API defect.

## Documentation

Microsoft's Win32 page documents a non-null RootDirectory directory HANDLE for relative FileName and says FileNameLength is measured in bytes and does not require a NUL terminator: <https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info>.

Microsoft's SetFileInformationByHandle page maps Win32 FileRenameInfo to class value 3: <https://learn.microsoft.com/en-us/windows/desktop/api/fileapi/nf-fileapi-setfileinformationbyhandle>.

A Microsoft External Staff Moderator notes that error 87 does not identify the rejected structure member and suggests WinDbg inspection as a diagnostic: <https://learn.microsoft.com/en-us/answers/questions/6055920/setfileinformationbyhandle-filerenameinfo-returns>.

## CI confirmation

Run <https://github.com/rexyll/RobotServoSystem/actions/runs/48967921163> completed with all three jobs successful. Linux and macOS each ran 27 dirfd prototype tests (2 and 1 platform skips respectively), the 4-test ancestor symlink suite (4/4), and the 107-test formal checkpoint/CLI suite (Linux 107 pass; macOS 104 pass plus 3 Linux-only skips). Windows compiled and ran the native SDK probe successfully; the observed cross-directory RootDirectory result remained error 87.

## Next experiments

1. Stabilize the same-directory NULL-root no-NUL vs NUL A/B, preserving exact API error before any CWD restoration.
2. Capture ProcMon events for the failing cross-directory call; optionally use WinDbg to observe whether it reaches `ntdll!NtSetInformationFile` and capture the underlying status. Do not translate a guessed status into a definitive Win32 cause.
3. Keep any Native API probe diagnostic-only and outside production.
