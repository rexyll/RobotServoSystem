#!/usr/bin/env python3
"""Standalone Win32 HANDLE prototype; exercises APIs without changing production code."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

if os.name == "nt":
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

    HANDLE = wintypes.HANDLE
    DWORD = wintypes.DWORD
    BOOL = wintypes.BOOL

    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    DELETE = 0x00010000
    READ_CONTROL = 0x00020000

    FILE_LIST_DIRECTORY = 0x0001
    FILE_TRAVERSE = 0x0020
    FILE_READ_ATTRIBUTES = 0x0080

    FILE_SHARE_READ = 0x00000001
    FILE_SHARE_WRITE = 0x00000002
    FILE_SHARE_DELETE = 0x00000004
    FILE_SHARE_ALL = FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE
    FILE_SHARE_NO_DELETE = FILE_SHARE_READ | FILE_SHARE_WRITE

    CREATE_NEW = 1
    OPEN_EXISTING = 3

    FILE_ATTRIBUTE_NORMAL = 0x00000080
    FILE_ATTRIBUTE_DIRECTORY = 0x00000010
    FILE_ATTRIBUTE_REPARSE_POINT = 0x00000400
    FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
    FILE_FLAG_BACKUP_SEMANTICS = 0x02000000

    FILE_INFO_CLASS_STANDARD = 1
    FILE_INFO_CLASS_ATTRIBUTE_TAG = 9
    FILE_INFO_CLASS_ID = 18
    FILE_INFO_CLASS_RENAME = 3

    LOCKFILE_FAIL_IMMEDIATELY = 0x00000001
    LOCKFILE_EXCLUSIVE_LOCK = 0x00000002
    ERROR_SHARING_VIOLATION = 32
    ERROR_LOCK_VIOLATION = 33

    OWNER_SECURITY_INFORMATION = 0x00000001
    DACL_SECURITY_INFORMATION = 0x00000004
    SE_FILE_OBJECT = 1
    ACL_SIZE_INFORMATION = 2

    class FILE_STANDARD_INFO(ctypes.Structure):
        _fields_ = [
            ("AllocationSize", ctypes.c_longlong),
            ("EndOfFile", ctypes.c_longlong),
            ("NumberOfLinks", DWORD),
            ("DeletePending", wintypes.BOOLEAN),
            ("Directory", wintypes.BOOLEAN),
        ]

    class FILE_ID_INFO(ctypes.Structure):
        _fields_ = [
            ("VolumeSerialNumber", ctypes.c_ulonglong),
            ("FileId", ctypes.c_ubyte * 16),
        ]

    class FILE_ATTRIBUTE_TAG_INFO(ctypes.Structure):
        _fields_ = [("FileAttributes", DWORD), ("ReparseTag", DWORD)]

    class FILE_RENAME_FLAGS(ctypes.Union):
        _fields_ = [("ReplaceIfExists", wintypes.BOOLEAN), ("Flags", DWORD)]

    class FILE_RENAME_INFO(ctypes.Structure):
        _fields_ = [
            ("RenameFlags", FILE_RENAME_FLAGS),
            ("RootDirectory", HANDLE),
            ("FileNameLength", DWORD),
            ("FileName", wintypes.WCHAR * 1),
        ]

    class OVERLAPPED(ctypes.Structure):
        _fields_ = [
            ("Internal", ctypes.c_void_p),
            ("InternalHigh", ctypes.c_void_p),
            ("Offset", DWORD),
            ("OffsetHigh", DWORD),
            ("hEvent", HANDLE),
        ]

    class ACL_SIZE_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("AceCount", DWORD),
            ("AclBytesInUse", DWORD),
            ("AclBytesFree", DWORD),
        ]

    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, DWORD, DWORD, ctypes.c_void_p, DWORD, DWORD, HANDLE
    ]
    kernel32.CreateFileW.restype = HANDLE
    kernel32.CloseHandle.argtypes = [HANDLE]
    kernel32.CloseHandle.restype = BOOL
    kernel32.GetFileInformationByHandleEx.argtypes = [
        HANDLE, ctypes.c_int, ctypes.c_void_p, DWORD
    ]
    kernel32.GetFileInformationByHandleEx.restype = BOOL
    kernel32.SetFileInformationByHandle.argtypes = [
        HANDLE, ctypes.c_int, ctypes.c_void_p, DWORD
    ]
    kernel32.SetFileInformationByHandle.restype = BOOL
    kernel32.WriteFile.argtypes = [
        HANDLE, ctypes.c_void_p, DWORD, ctypes.POINTER(DWORD), ctypes.c_void_p
    ]
    kernel32.WriteFile.restype = BOOL
    kernel32.FlushFileBuffers.argtypes = [HANDLE]
    kernel32.FlushFileBuffers.restype = BOOL
    kernel32.LockFileEx.argtypes = [
        HANDLE, DWORD, DWORD, DWORD, DWORD, ctypes.POINTER(OVERLAPPED)
    ]
    kernel32.LockFileEx.restype = BOOL
    kernel32.UnlockFileEx.argtypes = [
        HANDLE, DWORD, DWORD, DWORD, ctypes.POINTER(OVERLAPPED)
    ]
    kernel32.UnlockFileEx.restype = BOOL
    kernel32.MoveFileExW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, DWORD]
    kernel32.MoveFileExW.restype = BOOL

    _LPVOID_P = ctypes.POINTER(ctypes.c_void_p)
    advapi32.GetSecurityInfo.argtypes = [
        HANDLE, DWORD, DWORD, _LPVOID_P, _LPVOID_P,
        _LPVOID_P, _LPVOID_P, _LPVOID_P,
    ]
    advapi32.GetSecurityInfo.restype = DWORD
    advapi32.GetAclInformation.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, DWORD, DWORD
    ]
    advapi32.GetAclInformation.restype = BOOL
    kernel32.LocalFree.argtypes = [HANDLE]
    kernel32.LocalFree.restype = HANDLE


def _win_error(code: int | None = None) -> OSError:
    return ctypes.WinError(ctypes.get_last_error() if code is None else code)


def _check_handle(handle, operation: str):
    if not handle or handle == INVALID_HANDLE_VALUE:
        raise _win_error()
    return handle


def _open_directory_handle(
    path: Path, *, request_delete: bool = False, add_subdirectory: bool = False
):
    access = FILE_TRAVERSE | FILE_READ_ATTRIBUTES | READ_CONTROL
    if request_delete:
        access |= DELETE
    if add_subdirectory:
        access |= 0x0004  # FILE_ADD_SUBDIRECTORY
    flags = FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT
    handle = kernel32.CreateFileW(
        str(path), access, FILE_SHARE_ALL, None, OPEN_EXISTING, flags, None
    )
    return _check_handle(handle, f"CreateFileW(directory): {path}")


def _open_file_handle(path: Path, access: int, share: int):
    handle = kernel32.CreateFileW(
        str(path), access, share, None, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, None
    )
    return _check_handle(handle, f"CreateFileW(file): {path}")


@contextmanager
def _owned_handle(handle):
    try:
        yield handle
    finally:
        if handle and handle != INVALID_HANDLE_VALUE:
            if not kernel32.CloseHandle(handle):
                raise _win_error()


def _get_information(handle, info_class: int, structure):
    value = structure()
    if not kernel32.GetFileInformationByHandleEx(
        handle, info_class, ctypes.byref(value), ctypes.sizeof(value)
    ):
        raise _win_error()
    return value


def _file_identity(handle):
    info = _get_information(handle, FILE_INFO_CLASS_ID, FILE_ID_INFO)
    return int(info.VolumeSerialNumber), bytes(info.FileId)


def _standard_info(handle):
    return _get_information(handle, FILE_INFO_CLASS_STANDARD, FILE_STANDARD_INFO)


def _attribute_tag_info(handle):
    return _get_information(
        handle, FILE_INFO_CLASS_ATTRIBUTE_TAG, FILE_ATTRIBUTE_TAG_INFO
    )


def _query_owner_and_dacl(handle):
    owner = ctypes.c_void_p()
    dacl = ctypes.c_void_p()
    descriptor = ctypes.c_void_p()
    result = advapi32.GetSecurityInfo(
        handle,
        SE_FILE_OBJECT,
        OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
        ctypes.byref(owner),
        None,
        ctypes.byref(dacl),
        None,
        ctypes.byref(descriptor),
    )
    if result != 0:
        raise _win_error(result)
    try:
        acl_info = ACL_SIZE_INFORMATION()
        if dacl.value:
            if not advapi32.GetAclInformation(
                dacl, ctypes.byref(acl_info), ctypes.sizeof(acl_info),
                2,
            ):
                raise _win_error()
            ace_count = int(acl_info.AceCount)
        else:
            ace_count = None
        return {
            "owner_sid_present": bool(owner.value),
            "dacl_present": bool(dacl.value),
            "dacl_ace_count": ace_count,
        }
    finally:
        if descriptor.value:
            kernel32.LocalFree(descriptor)


def _create_file_with_payload(path: Path, payload: bytes):
    handle = kernel32.CreateFileW(
        str(path),
        GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL,
        FILE_SHARE_ALL,
        None,
        CREATE_NEW,
        FILE_ATTRIBUTE_NORMAL,
        None,
    )
    handle = _check_handle(handle, f"CreateFileW(CREATE_NEW): {path}")
    try:
        data = ctypes.create_string_buffer(payload)
        written = DWORD()
        if not kernel32.WriteFile(
            handle, data, len(payload), ctypes.byref(written), None
        ):
            raise _win_error()
        if written.value != len(payload):
            raise OSError(f"short WriteFile: {written.value}/{len(payload)}")
        if not kernel32.FlushFileBuffers(handle):
            raise _win_error()
        return handle
    except BaseException:
        kernel32.CloseHandle(handle)
        raise


def _rename_by_directory_handle(file_handle, directory_handle, basename: str,
                                 replace_if_exists: bool):
    if not basename or basename in {".", ".."} or "\\" in basename or "/" in basename:
        raise ValueError("prototype accepts a simple basename only")
    encoded_name = basename.encode("utf-16-le")
    filename_offset = FILE_RENAME_INFO.FileName.offset
    buffer_size = (
        ctypes.sizeof(FILE_RENAME_INFO)
        + len(encoded_name)
        - ctypes.sizeof(wintypes.WCHAR)
    )
    raw = ctypes.create_string_buffer(buffer_size)
    info = ctypes.cast(raw, ctypes.POINTER(FILE_RENAME_INFO)).contents
    info.RenameFlags.ReplaceIfExists = 1 if replace_if_exists else 0
    info.RootDirectory = HANDLE(directory_handle)
    info.FileNameLength = len(encoded_name)
    ctypes.memmove(
        ctypes.addressof(raw) + filename_offset, encoded_name, len(encoded_name)
    )
    if not kernel32.SetFileInformationByHandle(
        file_handle,
        FILE_INFO_CLASS_RENAME,
        ctypes.cast(raw, ctypes.c_void_p),
        buffer_size,
    ):
        raise _win_error()


def _lock_once(handle):
    overlapped = OVERLAPPED()
    ok = kernel32.LockFileEx(
        handle,
        LOCKFILE_EXCLUSIVE_LOCK | LOCKFILE_FAIL_IMMEDIATELY,
        0,
        1,
        0,
        ctypes.byref(overlapped),
    )
    if not ok:
        return False, ctypes.get_last_error(), overlapped
    return True, 0, overlapped


def _unlock(handle, overlapped):
    if not kernel32.UnlockFileEx(handle, 0, 1, 0, ctypes.byref(overlapped)):
        raise _win_error()


def _lock_contender(path: str) -> int:
    with _owned_handle(
        _open_file_handle(
            Path(path), GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
        )
    ) as handle:
        acquired, error, overlapped = _lock_once(handle)
        if acquired:
            _unlock(handle, overlapped)
            return 4
        return 0 if error == ERROR_LOCK_VIOLATION else 5


@unittest.skipUnless(os.name == "nt", "Win32 HANDLE prototype requires Windows")
class Win32HandlePrototypeTests(unittest.TestCase):
    def test_directory_handle_relative_rename_replaces_existing_target(self):
        with tempfile.TemporaryDirectory(prefix="servo-win32-rename-") as root:
            directory = Path(root) / "output"
            directory.mkdir()
            target = directory / "result.json"
            target.write_bytes(b"old-target")
            temporary = directory / ".result.json.prototype.tmp"

            with _owned_handle(_open_directory_handle(directory)) as directory_handle:
                directory_info = _standard_info(directory_handle)
                self.assertTrue(directory_info.Directory)
                directory_identity = _file_identity(directory_handle)
                self.assertTrue(_query_owner_and_dacl(directory_handle)["owner_sid_present"])

                with _owned_handle(
                    _create_file_with_payload(temporary, b"new-result")
                ) as source_handle:
                    source_identity = _file_identity(source_handle)
                    self.assertEqual(source_identity[0], directory_identity[0])
                    source_info = _standard_info(source_handle)
                    self.assertEqual(source_info.NumberOfLinks, 1)

                    _rename_by_directory_handle(
                        source_handle, directory_handle, target.name, True
                    )
                    self.assertEqual(_file_identity(source_handle), source_identity)
                    self.assertEqual(target.read_bytes(), b"new-result")
                    with _owned_handle(
                        _open_file_handle(
                            target, GENERIC_READ | READ_CONTROL,
                            FILE_SHARE_ALL,
                        )
                    ) as target_handle:
                        self.assertEqual(_file_identity(target_handle), source_identity)
                        self.assertEqual(_standard_info(target_handle).NumberOfLinks, 1)

                self.assertEqual(_file_identity(directory_handle), directory_identity)
                self.assertFalse(temporary.exists())

    def test_directory_handle_pins_original_directory_after_parent_rename_recreate(self):
        with tempfile.TemporaryDirectory(prefix="servo-win32-dirfd-") as root:
            workspace = Path(root)
            original = workspace / "output"
            displaced = workspace / "displaced-output"
            original.mkdir()
            temporary = original / ".result.json.prototype.tmp"
            replacement_target = original / "result.json"

            with _owned_handle(
                _open_directory_handle(workspace, add_subdirectory=True)
            ) as workspace_handle:
                with _owned_handle(
                    _open_directory_handle(original, request_delete=True)
                ) as directory_handle:
                    directory_identity = _file_identity(directory_handle)
                    with _owned_handle(
                        _create_file_with_payload(
                            temporary, b"committed-to-pinned-directory"
                        )
                    ) as source_handle:
                        _rename_by_directory_handle(
                            directory_handle, workspace_handle, displaced.name, False
                        )
                        original.mkdir()
                        _rename_by_directory_handle(
                            source_handle, directory_handle, "result.json", False
                        )

                    self.assertEqual(
                        (displaced / "result.json").read_bytes(),
                        b"committed-to-pinned-directory",
                    )
                    self.assertFalse(replacement_target.exists())
                    self.assertEqual(_file_identity(directory_handle), directory_identity)
                    with _owned_handle(
                        _open_file_handle(
                            displaced / "result.json",
                            GENERIC_READ | READ_CONTROL,
                            FILE_SHARE_ALL,
                        )
                    ) as relocated_handle:
                        self.assertEqual(
                            _file_identity(source_handle),
                            _file_identity(relocated_handle),
                        )

    def test_file_id_link_count_and_dacl_are_read_by_handle(self):
        with tempfile.TemporaryDirectory(prefix="servo-win32-metadata-") as root:
            sidecar = Path(root) / "checkpoint.lock"
            alias = Path(root) / "checkpoint-lock-alias"
            sidecar.write_bytes(b"diagnostic metadata")
            with _owned_handle(
                _open_file_handle(
                    sidecar,
                    GENERIC_READ | GENERIC_WRITE | READ_CONTROL,
                    FILE_SHARE_ALL,
                )
            ) as handle:
                identity = _file_identity(handle)
                standard = _standard_info(handle)
                self.assertEqual(standard.NumberOfLinks, 1)
                self.assertFalse(standard.Directory)
                security = _query_owner_and_dacl(handle)
                self.assertTrue(security["owner_sid_present"])
                self.assertTrue(security["dacl_present"])

                os.link(sidecar, alias)
                with _owned_handle(
                    _open_file_handle(
                        alias, GENERIC_READ | READ_CONTROL, FILE_SHARE_ALL
                    )
                ) as alias_handle:
                    self.assertEqual(_file_identity(alias_handle), identity)
                    self.assertEqual(_standard_info(alias_handle).NumberOfLinks, 2)

    def test_lockfileex_exclusive_lock_and_no_share_delete_policy(self):
        with tempfile.TemporaryDirectory(prefix="servo-win32-lock-") as root:
            sidecar = Path(root) / "checkpoint.lock"
            moved = Path(root) / "checkpoint.lock.moved"
            sidecar.write_bytes(b"stable lock file")
            with _owned_handle(
                _open_file_handle(
                    sidecar,
                    GENERIC_READ | GENERIC_WRITE | READ_CONTROL,
                    FILE_SHARE_NO_DELETE,
                )
            ) as handle:
                acquired, error, overlapped = _lock_once(handle)
                self.assertTrue(acquired, f"LockFileEx error={error}")
                try:
                    child = subprocess.run(
                        [sys.executable, __file__, "--lock-contender", str(sidecar)],
                        capture_output=True, text=True, timeout=30,
                    )
                    self.assertEqual(child.returncode, 0, child.stdout + child.stderr)

                    moved_ok = kernel32.MoveFileExW(str(sidecar), str(moved), 0)
                    move_error = ctypes.get_last_error() if not moved_ok else 0
                    self.assertFalse(moved_ok, "share mode unexpectedly allowed sidecar rename")
                    self.assertEqual(move_error, ERROR_SHARING_VIOLATION)
                finally:
                    _unlock(handle, overlapped)
            self.assertTrue(sidecar.exists())
            self.assertFalse(moved.exists())

    def test_open_reparse_point_handle_exposes_directory_symlink_tag(self):
        with tempfile.TemporaryDirectory(prefix="servo-win32-reparse-") as root:
            workspace = Path(root)
            target = workspace / "target"
            link = workspace / "directory-link"
            target.mkdir()
            try:
                os.symlink(str(target), str(link), target_is_directory=True)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"directory symlink creation unavailable: {exc}")

            with _owned_handle(_open_directory_handle(link)) as link_handle:
                info = _attribute_tag_info(link_handle)
                self.assertTrue(info.FileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)
                with _owned_handle(_open_directory_handle(target)) as target_handle:
                    self.assertEqual(
                        _file_identity(link_handle)[0], _file_identity(target_handle)[0]
                    )


def main():
    if os.name == "nt" and len(sys.argv) == 3 and sys.argv[1] == "--lock-contender":
        raise SystemExit(_lock_contender(sys.argv[2]))
    unittest.main(verbosity=2)


if __name__ == "__main__":
    main()
