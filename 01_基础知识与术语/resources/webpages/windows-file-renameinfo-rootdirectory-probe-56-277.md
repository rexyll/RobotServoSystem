# Win32 FILE_RENAME_INFO RootDirectory runtime probe (56.277)

Research date: 2026-12-12

## Documented contract

The Win32 `FILE_RENAME_INFO` page states that `RootDirectory` is normally NULL, but when `FileName` is relative it can be a handle to the directory relative to which the new name is resolved. `FileNameLength` is the byte length and does not require a terminating null character.

- FILE_RENAME_INFO: https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-file_rename_info
- SetFileInformationByHandle: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileinformationbyhandle

The Windows driver documentation adds that a move to a different directory requires source DELETE access and appropriate access to create the new entry in the target directory; for a relative FileName, RootDirectory is the target directory handle. It recommends traverse + read-attributes for RootDirectory access to avoid internal open sharing conflicts. The driver docs are not the Win32 app contract, but they inform requested access masks.

- FILE_RENAME_INFORMATION: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information

## Hosted Windows experiment

Script: `resources/tools/test_servo_win32_handle_prototype.py`

The experiment uses:
- x64 FILE_RENAME_INFO layout with fields at offsets 0 / 8 / 16 / 20;
- a variable buffer size equal to `FileName.offset + UTF-16 FileNameLength`;
- source file HANDLE opened with GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL;
- target directory HANDLE opened with FILE_TRAVERSE | FILE_READ_ATTRIBUTES | READ_CONTROL and FILE_ADD_FILE;
- FileRenameInfo class value 3.

Results on GitHub-hosted `windows-latest` (Run 48951137724, job 150558398783):
- With RootDirectory=NULL and a fully-qualified target path, SetFileInformationByHandle succeeds; the source HANDLE continues to expose the expected payload after the rename.
- With a non-NULL target-directory HANDLE and a simple relative basename, the call returns `ERROR_INVALID_PARAMETER (87)`.
- The two calls use the same source handle and FILE_RENAME_INFO packing; only RootDirectory / filename form changes.
- The probe does not identify the parameter rejected by Windows. It is a runtime observation on this runner, not proof that the documented relative form is unsupported.

## Microsoft Q&A diagnostic guidance

A Microsoft Q&A thread dated 2026-10-30 describes the same WinError 87 for a same-parent relative rename. A Microsoft External Staff Moderator answered on 2026-11-02 that the supplied arguments did not prove a violation of the Win32 contract, that the Win32 docs permit non-null RootDirectory, and that error 87 alone does not identify the rejected member. The answer recommends inspecting the call under WinDbg to determine whether it reaches `ntdll!NtSetInformationFile` and recording the lower-level NTSTATUS; this is diagnostic advice, not a supported workaround.

- Q&A: https://learn.microsoft.com/en-us/answers/questions/6055920/setfileinformationbyhandle-filerenameinfo-returns

## Parent-directory handle move limitation

A second test attempted to move an open directory HANDLE and then reuse the old handle as RootDirectory for a file rename. The hosted runner returned `ERROR_ACCESS_DENIED (5)` while moving the open directory, so this test subcase is skipped. It does not establish whether the old directory HANDLE can or cannot be used after a successful parent rename.

## Next diagnostic steps

1. Record exact Windows build, filesystem type, source/target HANDLE access and share masks, and a hex dump of the 20-byte fixed header plus filename bytes.
2. Add a controlled matrix for fully-qualified path with NULL RootDirectory, simple basename with NULL RootDirectory, and simple basename with non-NULL RootDirectory.
3. Use Process Monitor for the process/file operation outcome; use WinDbg only if the lower-level call stack/NTSTATUS is required.
4. Do not ship an NTDLL Native API workaround based on a single runner. Any `NtSetInformationFile` test must be isolated, marked undocumented/unsupported, and separately assessed for version and filesystem compatibility.
