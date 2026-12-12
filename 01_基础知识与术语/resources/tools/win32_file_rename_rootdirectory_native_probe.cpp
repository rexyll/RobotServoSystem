#define WIN32_LEAN_AND_MEAN
#include <Windows.h>
#include <winternl.h>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <string>
#include <vector>
#include <cstddef>
#include <cstring>

namespace fs = std::filesystem;

static void print_error(const wchar_t* label, DWORD error) {
    std::wprintf(L"%ls: %lu (0x%08lX)\n", label, error, error);
}

static HANDLE open_directory(
    const fs::path& path,
    DWORD desired_access,
    DWORD share_mode = FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
    DWORD creation_flags =
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT
) {
    return CreateFileW(
        path.c_str(),
        desired_access,
        share_mode,
        nullptr,
        OPEN_EXISTING,
        creation_flags,
        nullptr
    );
}

static HANDLE create_source(
    const fs::path& path,
    DWORD share_mode = FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
    DWORD desired_access = GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL
) {
    return CreateFileW(
        path.c_str(),
        desired_access,
        share_mode,
        nullptr,
        CREATE_NEW,
        FILE_ATTRIBUTE_NORMAL,
        nullptr
    );
}

static bool read_file_id(HANDLE file, FILE_ID_INFO& identity, const wchar_t* label) {
    std::memset(&identity, 0, sizeof(identity));
    SetLastError(ERROR_SUCCESS);
    const BOOL ok = GetFileInformationByHandleEx(
        file, FileIdInfo, &identity, static_cast<DWORD>(sizeof(identity))
    );
    const DWORD error = ok ? ERROR_SUCCESS : GetLastError();
    std::wprintf(L"%ls_FILE_ID_OK=%d ERROR=%lu VOLUME=%llu ID=",
        label, ok ? 1 : 0, error,
        static_cast<unsigned long long>(identity.VolumeSerialNumber));
    for (unsigned char byte : identity.FileId.Identifier) {
        std::wprintf(L"%02X", static_cast<unsigned>(byte));
    }
    std::wprintf(L"\n");
    return ok != FALSE;
}

static bool same_file_id(const FILE_ID_INFO& left, const FILE_ID_INFO& right) {
    return left.VolumeSerialNumber == right.VolumeSerialNumber &&
        std::memcmp(left.FileId.Identifier, right.FileId.Identifier,
                    sizeof(left.FileId.Identifier)) == 0;
}

static bool print_handle_final_path(HANDLE file, const wchar_t* label) {
    std::vector<wchar_t> buffer(32768, L'\0');
    SetLastError(ERROR_SUCCESS);
    const DWORD length = GetFinalPathNameByHandleW(
        file, buffer.data(), static_cast<DWORD>(buffer.size()),
        FILE_NAME_NORMALIZED | VOLUME_NAME_DOS
    );
    const DWORD error = length == 0 || length >= buffer.size()
        ? GetLastError() : ERROR_SUCCESS;
    const bool ok = error == ERROR_SUCCESS && length > 0 &&
        length < buffer.size();
    if (ok) {
        std::wprintf(L"%ls_OK=1 PATH=%ls\n", label, buffer.data());
    } else {
        std::wprintf(L"%ls_OK=0 LENGTH=%lu ERROR=%lu\n",
            label, static_cast<unsigned long>(length), error);
    }
    return ok;
}

static bool observe_target_before_cwd_restore(
    const fs::path& target_path,
    HANDLE source,
    const wchar_t* label
) {
    // Both queries use an absolute path and run before the caller restores CWD.
    SetLastError(ERROR_SUCCESS);
    const DWORD attributes = GetFileAttributesW(target_path.c_str());
    const DWORD attributes_error = attributes == INVALID_FILE_ATTRIBUTES
        ? GetLastError() : ERROR_SUCCESS;

    SetLastError(ERROR_SUCCESS);
    HANDLE target = CreateFileW(
        target_path.c_str(),
        FILE_READ_ATTRIBUTES,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        nullptr,
        OPEN_EXISTING,
        FILE_ATTRIBUTE_NORMAL,
        nullptr
    );
    const DWORD target_open_error = target == INVALID_HANDLE_VALUE
        ? GetLastError() : ERROR_SUCCESS;

    FILE_ID_INFO source_id{};
    FILE_ID_INFO target_id{};
    const bool source_id_ok = read_file_id(source, source_id, L"SOURCE_AFTER_API");
    bool target_id_ok = false;
    bool identity_match = false;
    if (target != INVALID_HANDLE_VALUE) {
        target_id_ok = read_file_id(target, target_id, L"TARGET_BY_ABSOLUTE_PATH");
        identity_match = source_id_ok && target_id_ok &&
            same_file_id(source_id, target_id);
    }

    std::wprintf(
        L"OBSERVE_%ls TARGET_PATH=%ls ATTRIBUTES_OK=%d ATTRIBUTES_ERROR=%lu "
        L"TARGET_OPEN_OK=%d TARGET_OPEN_ERROR=%lu SOURCE_ID_OK=%d "
        L"TARGET_ID_OK=%d IDENTITY_MATCH=%d\n",
        label, target_path.c_str(),
        attributes != INVALID_FILE_ATTRIBUTES ? 1 : 0, attributes_error,
        target != INVALID_HANDLE_VALUE ? 1 : 0, target_open_error,
        source_id_ok ? 1 : 0, target_id_ok ? 1 : 0, identity_match ? 1 : 0
    );

    if (target != INVALID_HANDLE_VALUE) {
        SetLastError(ERROR_SUCCESS);
        const BOOL closed = CloseHandle(target);
        const DWORD close_error = closed ? ERROR_SUCCESS : GetLastError();
        std::wprintf(L"TARGET_OBSERVATION_HANDLE_CLOSE_OK=%d ERROR=%lu\n",
            closed ? 1 : 0, close_error);
    }
    return attributes != INVALID_FILE_ATTRIBUTES &&
        target != INVALID_HANDLE_VALUE && source_id_ok &&
        target_id_ok && identity_match;
}

static bool cleanup_probe_path(const fs::path& path, const wchar_t* label) {
    SetLastError(ERROR_SUCCESS);
    const DWORD attributes = GetFileAttributesW(path.c_str());
    if (attributes == INVALID_FILE_ATTRIBUTES) {
        const DWORD error = GetLastError();
        std::wprintf(L"CLEANUP_%ls=ALREADY_ABSENT ERROR=%lu\n", label, error);
        return error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND;
    }

    SetLastError(ERROR_SUCCESS);
    const BOOL removed = DeleteFileW(path.c_str());
    const DWORD error = removed ? ERROR_SUCCESS : GetLastError();
    std::wprintf(L"CLEANUP_%ls_OK=%d ERROR=%lu\n",
        label, removed ? 1 : 0, error);
    return removed != FALSE;
}

// Diagnostic-only comparison against the Native system-service entry point.
// The WDK NtSetInformationFile documentation says user-mode callers use the
// Nt name (rather than Zw); this probe resolves the ntdll export at runtime.
// It is outside the ordinary Win32 application API surface and is never used
// by production code; no compatibility guarantee is assumed.
struct NativeIoStatusBlockProbe {
    union {
        LONG Status;
        void* Pointer;
    } value;
    ULONG_PTR Information;
};

using NtSetInformationFileProbeFn = LONG (NTAPI*)(
    HANDLE,
    NativeIoStatusBlockProbe*,
    void*,
    ULONG,
    ULONG
);
using RtlNtStatusToDosErrorProbeFn = ULONG (NTAPI*)(LONG);

static bool invoke_nt_set_information_file_diagnostic(
    HANDLE source,
    void* information,
    ULONG information_length,
    ULONG native_information_class,
    const wchar_t* label
) {
    const HMODULE ntdll = GetModuleHandleW(L"ntdll.dll");
    const auto nt_set_information_file = ntdll
        ? reinterpret_cast<NtSetInformationFileProbeFn>(
            GetProcAddress(ntdll, "NtSetInformationFile"))
        : nullptr;
    const auto rtl_nt_status_to_dos_error = ntdll
        ? reinterpret_cast<RtlNtStatusToDosErrorProbeFn>(
            GetProcAddress(ntdll, "RtlNtStatusToDosError"))
        : nullptr;

    if (!nt_set_information_file) {
        std::wprintf(
            L"NATIVE_NTSET_%ls AVAILABLE=0 NTDLL=%p\n", label,
            static_cast<void*>(ntdll));
        return false;
    }

    NativeIoStatusBlockProbe io_status{};
    const LONG status = nt_set_information_file(
        source, &io_status, information, information_length,
        native_information_class);
    const bool pending = static_cast<ULONG>(status) == 0x00000103UL;
    // IO_STATUS_BLOCK is final/usable for synchronous success here. On a
    // negative immediate NTSTATUS, do not interpret its zero-initialized raw
    // fields as a completion result; retain them only as raw diagnostic bytes.
    const bool io_status_valid = !pending && status >= 0;
    const ULONG mapped_error = rtl_nt_status_to_dos_error
        ? rtl_nt_status_to_dos_error(status)
        : ERROR_MR_MID_NOT_FOUND;

    std::wprintf(
        L"NATIVE_NTSET_%ls AVAILABLE=1 INFORMATION_CLASS=%lu "
        L"RETURN_NTSTATUS=0x%08lX IO_STATUS_VALID=%d "
        L"IO_STATUS_RAW_NTSTATUS=0x%08lX IO_INFORMATION_RAW=%llu "
        L"NTSTATUS_TO_DOS_ERROR=%lu PENDING=%d\n",
        label, static_cast<unsigned long>(native_information_class),
        static_cast<unsigned long>(status), io_status_valid ? 1 : 0,
        static_cast<unsigned long>(io_status.value.Status),
        static_cast<unsigned long long>(io_status.Information),
        static_cast<unsigned long>(mapped_error), pending ? 1 : 0);
    return !pending && status >= 0;
}

static bool rename_with_sdk_layout(
    HANDLE source,
    HANDLE root_directory,
    const std::wstring& name,
    const wchar_t* label,
    bool append_terminator = false,
    bool use_extended_information_class = false,
    DWORD rename_flags = 0,
    bool run_native_diagnostic = false,
    size_t trailing_padding_bytes = 0
) {
    const size_t name_bytes = name.size() * sizeof(wchar_t);
    const size_t prefix = offsetof(FILE_RENAME_INFO, FileName);
    const size_t total = prefix + name_bytes +
        (append_terminator ? sizeof(wchar_t) : 0) + trailing_padding_bytes;
    std::vector<unsigned char> storage(total, 0);

    auto* info = reinterpret_cast<FILE_RENAME_INFO*>(storage.data());
    // FileRenameInfo uses the legacy BOOLEAN ReplaceIfExists field. The
    // FileRenameInfoEx class reuses the first DWORD as Flags; keep its
    // reserved/alignment bytes zero and vary only the information class.
    if (use_extended_information_class) {
        std::memcpy(storage.data(), &rename_flags, sizeof(rename_flags));
    } else {
        info->ReplaceIfExists = FALSE;
    }
    info->RootDirectory = root_directory;
    info->FileNameLength = static_cast<DWORD>(name_bytes);
    if (name_bytes != 0) {
        std::memcpy(info->FileName, name.data(), name_bytes);
    }
    if (append_terminator) info->FileName[name.size()] = L'\0';

    std::wprintf(L"\nCASE %ls (append_terminator=%d)\n",
        label, append_terminator ? 1 : 0);
    std::wprintf(
        L"sizeof(FILE_RENAME_INFO)=%zu offsetof(FileName)=%zu total=%zu name_bytes=%zu\n",
        sizeof(FILE_RENAME_INFO), prefix, total, name_bytes);
    std::wprintf(
        L"INFO_CLASS=%ls (%u) ROOT_DIRECTORY=%p LEGACY_REPLACE_IF_EXISTS=%u "
        L"EX_FLAGS=0x%08lX FileNameLength=%lu\n",
        use_extended_information_class ? L"FileRenameInfoEx" : L"FileRenameInfo",
        static_cast<unsigned>(use_extended_information_class ? FileRenameInfoEx : FileRenameInfo),
        root_directory, static_cast<unsigned>(info->ReplaceIfExists),
        static_cast<unsigned long>(rename_flags),
        static_cast<unsigned long>(info->FileNameLength));
    std::wprintf(L"BUFFER_HEX=");
    for (size_t i = 0; i < total; ++i) {
        std::wprintf(L"%02X", static_cast<unsigned>(storage[i]));
    }
    std::wprintf(L"\n");

    SetLastError(ERROR_SUCCESS);
    const FILE_INFO_BY_HANDLE_CLASS information_class =
        use_extended_information_class ? FileRenameInfoEx : FileRenameInfo;
    const BOOL ok = SetFileInformationByHandle(
        source, information_class, info, static_cast<DWORD>(total)
    );
    // Capture GetLastError immediately; all later observations may overwrite it.
    const DWORD error = ok ? ERROR_SUCCESS : GetLastError();
    std::wprintf(L"SetFileInformationByHandle=%ls\n", ok ? L"TRUE" : L"FALSE");
    print_error(L"SetFileInformationByHandle_ERROR", error);

    // Only for selected failed RootDirectory cases, compare the Win32 wrapper
    // against the ntdll native entry point using the same HANDLE, buffer bytes,
    // length and native information class. This is diagnostic only.
    if (ok == FALSE && run_native_diagnostic) {
        const ULONG native_information_class =
            use_extended_information_class ? 65UL : 10UL;
        invoke_nt_set_information_file_diagnostic(
            source, info, static_cast<ULONG>(total),
            native_information_class, label);
    }
    return ok != FALSE;
}

static bool run_case(
    const fs::path& source_dir,
    const fs::path& target_dir,
    const wchar_t* case_name,
    const wchar_t* file_stem,
    bool use_root_handle,
    bool same_directory,
    bool use_absolute_name,
    bool append_terminator,
    DWORD root_directory_access =
        FILE_TRAVERSE | FILE_READ_ATTRIBUTES | READ_CONTROL | FILE_ADD_FILE,
    bool use_extended_information_class = false,
    DWORD rename_flags = 0,
    bool run_native_diagnostic = false,
    DWORD source_share_mode =
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
    DWORD source_desired_access =
        GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL,
    DWORD root_directory_share_mode =
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
    DWORD root_directory_open_flags =
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT,
    size_t trailing_padding_bytes = 0
) {
    const fs::path actual_source_dir = same_directory ? target_dir : source_dir;
    const fs::path source_path =
        actual_source_dir / (std::wstring(L"source-") + file_stem + L".tmp");
    const fs::path target_path =
        target_dir / (std::wstring(L"target-") + file_stem + L".tmp");

    HANDLE source = create_source(
        source_path, source_share_mode, source_desired_access);
    if (source == INVALID_HANDLE_VALUE) {
        print_error(L"CreateFileW(source)", GetLastError());
        return false;
    }

    FILE_ID_INFO source_id_before{};
    const bool source_id_before_ok =
        read_file_id(source, source_id_before, L"SOURCE_BEFORE_API");

    HANDLE target_directory = INVALID_HANDLE_VALUE;
    if (use_root_handle) {
        std::wprintf(L"ROOT_DIRECTORY_DESIRED_ACCESS=0x%08lX\n",
            static_cast<unsigned long>(root_directory_access));
        target_directory = open_directory(
            target_dir, root_directory_access,
            root_directory_share_mode, root_directory_open_flags);
        if (target_directory == INVALID_HANDLE_VALUE) {
            print_error(L"CreateFileW(target directory)", GetLastError());
            CloseHandle(source);
            cleanup_probe_path(source_path, L"SOURCE_AFTER_SETUP_FAILURE");
            return false;
        }
    }

    wchar_t previous_directory[MAX_PATH] = {};
    bool changed_directory = false;
    if (same_directory && !use_root_handle && !use_absolute_name) {
        const DWORD cwd_length = GetCurrentDirectoryW(MAX_PATH, previous_directory);
        if (cwd_length == 0 || cwd_length >= MAX_PATH ||
            !SetCurrentDirectoryW(target_dir.c_str())) {
            print_error(L"SetCurrentDirectoryW(target)", GetLastError());
            if (target_directory != INVALID_HANDLE_VALUE) CloseHandle(target_directory);
            CloseHandle(source);
            cleanup_probe_path(source_path, L"SOURCE_AFTER_CWD_FAILURE");
            return false;
        }
        changed_directory = true;
    }

    const std::wstring file_name = use_absolute_name
        ? target_path.wstring()
        : target_path.filename().wstring();
    wchar_t cwd[MAX_PATH] = {};
    wchar_t resolved_name[MAX_PATH] = {};
    if (GetCurrentDirectoryW(MAX_PATH, cwd)) {
        std::wprintf(L"CWD_BEFORE_RENAME=%ls\n", cwd);
    }
    if (GetFullPathNameW(file_name.c_str(), MAX_PATH, resolved_name, nullptr)) {
        std::wprintf(L"PROCESS_CWD_RESOLVED_NAME=%ls\n", resolved_name);
    }
    std::wprintf(L"SOURCE_PATH=%ls\nTARGET_PATH=%ls\n",
        source_path.c_str(), target_path.c_str());

    const bool renamed = rename_with_sdk_layout(
        source, target_directory != INVALID_HANDLE_VALUE ? target_directory : nullptr,
        file_name, case_name, append_terminator,
        use_extended_information_class, rename_flags,
        run_native_diagnostic, trailing_padding_bytes
    );

    // Verify absolute target visibility and source/target File ID identity while
    // the original CWD is still active. This separates API success from namespace
    // visibility and identity outcomes.
    const bool source_path_observed =
        print_handle_final_path(source, L"SOURCE_HANDLE_FINAL_PATH");
    const bool target_identity_matches = observe_target_before_cwd_restore(
        target_path, source, case_name
    );
    FILE_ID_INFO source_id_after{};
    const bool source_id_after_ok =
        read_file_id(source, source_id_after, L"SOURCE_FINAL");
    const bool source_identity_stable = source_id_before_ok && source_id_after_ok &&
        same_file_id(source_id_before, source_id_after);
    std::wprintf(L"SOURCE_IDENTITY_STABLE=%d\n",
        source_identity_stable ? 1 : 0);

    bool cwd_restore_ok = true;
    DWORD cwd_restore_error = ERROR_SUCCESS;
    if (changed_directory) {
        SetLastError(ERROR_SUCCESS);
        const BOOL restored = SetCurrentDirectoryW(previous_directory);
        cwd_restore_ok = restored != FALSE;
        cwd_restore_error = restored ? ERROR_SUCCESS : GetLastError();
        std::wprintf(L"CWD_RESTORE_OK=%d ERROR=%lu PATH=%ls\n",
            cwd_restore_ok ? 1 : 0, cwd_restore_error, previous_directory);
    }

    if (target_directory != INVALID_HANDLE_VALUE) {
        SetLastError(ERROR_SUCCESS);
        const BOOL closed = CloseHandle(target_directory);
        const DWORD close_error = closed ? ERROR_SUCCESS : GetLastError();
        std::wprintf(L"TARGET_DIRECTORY_HANDLE_CLOSE_OK=%d ERROR=%lu\n",
            closed ? 1 : 0, close_error);
    }
    SetLastError(ERROR_SUCCESS);
    const BOOL source_closed = CloseHandle(source);
    const DWORD source_close_error = source_closed ? ERROR_SUCCESS : GetLastError();
    std::wprintf(L"SOURCE_HANDLE_CLOSE_OK=%d ERROR=%lu\n",
        source_closed ? 1 : 0, source_close_error);

    const bool source_cleanup_ok = cleanup_probe_path(
        source_path, L"SOURCE_FILE");
    const bool target_cleanup_ok = cleanup_probe_path(
        target_path, L"TARGET_FILE");
    std::wprintf(
        L"CASE_SUMMARY %ls API_OK=%d TARGET_IDENTITY_MATCH=%d "
        L"SOURCE_IDENTITY_STABLE=%d CWD_RESTORE_OK=%d "
        L"SOURCE_CLEANUP_OK=%d TARGET_CLEANUP_OK=%d\n",
        case_name, renamed ? 1 : 0, target_identity_matches ? 1 : 0,
        source_identity_stable ? 1 : 0, cwd_restore_ok ? 1 : 0,
        source_cleanup_ok ? 1 : 0, target_cleanup_ok ? 1 : 0
    );
    std::wprintf(L"SOURCE_FINAL_PATH_OBSERVED=%d\n",
        source_path_observed ? 1 : 0);
    return renamed && target_identity_matches && source_identity_stable &&
        cwd_restore_ok && source_cleanup_ok && target_cleanup_ok &&
        source_closed != FALSE;
}

static bool native_rename_by_handle(
    HANDLE source,
    HANDLE root_directory,
    const std::wstring& basename,
    const wchar_t* label
) {
    const size_t name_bytes = basename.size() * sizeof(wchar_t);
    // Match ctypes.create_string_buffer(sizeof(_FILE_RENAME_INFO) + len(encoded)):
    // FILE_NAME begins at byte offset 20, x64 struct size is 24, the zero-filled
    // allocation therefore leaves four zero padding bytes after the name. The
    // Win32 FileNameLength remains the exact UTF-16 byte count; no explicit NUL
    // is included in that count.
    const size_t total = sizeof(FILE_RENAME_INFO) + name_bytes;
    std::vector<unsigned char> storage(total, 0);
    auto* info = reinterpret_cast<FILE_RENAME_INFO*>(storage.data());
    info->ReplaceIfExists = FALSE;
    info->RootDirectory = root_directory;
    info->FileNameLength = static_cast<DWORD>(name_bytes);
    if (name_bytes != 0) {
        std::memcpy(info->FileName, basename.data(), name_bytes);
    }
    std::wprintf(
        L"NATIVE_RENAME_INPUT label=%ls ROOT=%p FileNameLength=%lu "
        L"BUFFER_LENGTH=%zu NAME_OFFSET=%zu STRUCT_SIZE=%zu basename=%ls\n",
        label, root_directory, static_cast<unsigned long>(info->FileNameLength),
        total, offsetof(FILE_RENAME_INFO, FileName), sizeof(FILE_RENAME_INFO),
        basename.c_str());
    return invoke_nt_set_information_file_diagnostic(
        source, info, static_cast<ULONG>(total), 10UL, label);
}

static bool run_renamed_root_directory_handle_reuse_case(
    const fs::path& source_dir,
    const fs::path& target_dir
) {
    std::wprintf(L"\n=== RENAMED_ROOT_DIRECTORY_HANDLE_REUSE_MATRIX ===\n");
    const fs::path staged_directory = target_dir / L"stage-child";
    const fs::path published_directory = target_dir / L"published-child";
    const fs::path old_handle_source_path = source_dir / L"source-old-root-handle.tmp";
    const fs::path old_handle_target_path = published_directory / L"nested-old-root-handle.tmp";
    const fs::path reopened_source_path = source_dir / L"source-reopened-root-handle.tmp";
    const fs::path reopened_target_path = published_directory / L"nested-reopened-root-handle.tmp";

    std::error_code ec;
    fs::create_directories(staged_directory, ec);
    if (ec) {
        std::fprintf(stderr, "create staged directory failed: %s\n", ec.message().c_str());
        return false;
    }

    // Match the independent ParaDev retained-directory profile exactly:
    // LIST_DIRECTORY | TRAVERSE | READ_ATTRIBUTES | SYNCHRONIZE, plus DELETE
    // for the staged directory itself; share READ | WRITE (not DELETE); and
    // BACKUP_SEMANTICS | OPEN_REPARSE_POINT. The reopened handle uses the same
    // desired-access/share/open flags as the original handle.
    const DWORD retained_directory_access =
        FILE_LIST_DIRECTORY | FILE_TRAVERSE | FILE_READ_ATTRIBUTES | SYNCHRONIZE;
    const DWORD staged_directory_access = retained_directory_access | DELETE;
    const DWORD retained_directory_share = FILE_SHARE_READ | FILE_SHARE_WRITE;
    const DWORD retained_directory_flags =
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT;
    HANDLE parent_directory = open_directory(
        target_dir, retained_directory_access,
        retained_directory_share, retained_directory_flags);
    HANDLE staged_directory_handle = open_directory(
        staged_directory, staged_directory_access,
        retained_directory_share, retained_directory_flags);
    if (parent_directory == INVALID_HANDLE_VALUE ||
        staged_directory_handle == INVALID_HANDLE_VALUE) {
        print_error(L"Open parent/staged directory", GetLastError());
        if (parent_directory != INVALID_HANDLE_VALUE) CloseHandle(parent_directory);
        if (staged_directory_handle != INVALID_HANDLE_VALUE) CloseHandle(staged_directory_handle);
        return false;
    }

    FILE_ID_INFO staged_id_before{};
    const bool staged_id_before_ok =
        read_file_id(staged_directory_handle, staged_id_before, L"STAGED_DIR_BEFORE");
    const bool stage_rename_ok = native_rename_by_handle(
        staged_directory_handle, parent_directory, L"published-child",
        L"publish-staged-directory");
    print_handle_final_path(
        staged_directory_handle, L"STAGED_DIR_HANDLE_AFTER_OWN_RENAME");
    FILE_ID_INFO staged_id_after{};
    const bool staged_id_after_ok =
        read_file_id(staged_directory_handle, staged_id_after, L"STAGED_DIR_AFTER");
    const bool staged_identity_stable = staged_id_before_ok && staged_id_after_ok &&
        same_file_id(staged_id_before, staged_id_after);
    const bool published_directory_visible = fs::is_directory(published_directory);
    std::wprintf(
        L"STAGED_DIRECTORY_RENAME_OK=%d IDENTITY_STABLE=%d "
        L"PUBLISHED_DIRECTORY_VISIBLE=%d\n",
        stage_rename_ok ? 1 : 0, staged_identity_stable ? 1 : 0,
        published_directory_visible ? 1 : 0);

    if (!stage_rename_ok || !published_directory_visible) {
        CloseHandle(staged_directory_handle);
        CloseHandle(parent_directory);
        return false;
    }

    HANDLE old_handle_source = create_source(
        old_handle_source_path, FILE_SHARE_READ | FILE_SHARE_WRITE);
    if (old_handle_source == INVALID_HANDLE_VALUE) {
        print_error(L"Create source for renamed-root-handle case", GetLastError());
        CloseHandle(staged_directory_handle);
        CloseHandle(parent_directory);
        return false;
    }
    FILE_ID_INFO old_source_id{};
    const bool old_source_id_ok =
        read_file_id(old_handle_source, old_source_id, L"OLD_ROOT_SOURCE_BEFORE");
    const bool rename_via_renamed_handle = native_rename_by_handle(
        old_handle_source, staged_directory_handle, L"nested-old-root-handle.tmp",
        L"reuse-root-handle-after-own-rename");
    const bool old_target_matches = observe_target_before_cwd_restore(
        old_handle_target_path, old_handle_source, L"REUSE_RENAMED_ROOT_HANDLE");
    FILE_ID_INFO old_source_id_after{};
    const bool old_source_id_after_ok =
        read_file_id(old_handle_source, old_source_id_after, L"OLD_ROOT_SOURCE_AFTER");
    const bool old_source_identity_stable =
        old_source_id_ok && old_source_id_after_ok &&
        same_file_id(old_source_id, old_source_id_after);
    std::wprintf(
        L"REUSE_RENAMED_ROOT_HANDLE_SUCCESS=%d TARGET_MATCH=%d "
        L"SOURCE_IDENTITY_STABLE=%d\n",
        rename_via_renamed_handle ? 1 : 0, old_target_matches ? 1 : 0,
        old_source_identity_stable ? 1 : 0);

    // Close the HANDLE that was itself renamed before reopening the published
    // directory by path. Access and share masks are intentionally identical.
    SetLastError(ERROR_SUCCESS);
    const BOOL staged_close_ok = CloseHandle(staged_directory_handle);
    const DWORD staged_close_error = staged_close_ok ? ERROR_SUCCESS : GetLastError();
    std::wprintf(L"CLOSE_SELF_RENAMED_ROOT_HANDLE_OK=%d ERROR=%lu\n",
        staged_close_ok ? 1 : 0, staged_close_error);

    HANDLE reopened_directory_handle = open_directory(
        published_directory, staged_directory_access,
        retained_directory_share, retained_directory_flags);
    if (reopened_directory_handle == INVALID_HANDLE_VALUE) {
        print_error(L"Reopen published directory by path", GetLastError());
        CloseHandle(old_handle_source);
        CloseHandle(parent_directory);
        return false;
    }

    HANDLE reopened_source = old_handle_source;
    fs::path reopened_source_path_actual = old_handle_source_path;
    if (rename_via_renamed_handle) {
        reopened_source = create_source(
            reopened_source_path, FILE_SHARE_READ | FILE_SHARE_WRITE);
        if (reopened_source == INVALID_HANDLE_VALUE) {
            print_error(L"Create source for reopened-root-handle case", GetLastError());
            CloseHandle(reopened_directory_handle);
            CloseHandle(old_handle_source);
            CloseHandle(parent_directory);
            return false;
        }
        reopened_source_path_actual = reopened_source_path;
    }

    FILE_ID_INFO reopened_source_id{};
    const bool reopened_source_id_ok =
        read_file_id(reopened_source, reopened_source_id, L"REOPENED_ROOT_SOURCE_BEFORE");
    const bool rename_via_reopened_handle = native_rename_by_handle(
        reopened_source, reopened_directory_handle,
        L"nested-reopened-root-handle.tmp",
        L"reuse-root-handle-after-reopen-by-path");
    const bool reopened_target_matches = observe_target_before_cwd_restore(
        reopened_target_path, reopened_source, L"REOPENED_ROOT_HANDLE");
    FILE_ID_INFO reopened_source_id_after{};
    const bool reopened_source_id_after_ok =
        read_file_id(reopened_source, reopened_source_id_after, L"REOPENED_ROOT_SOURCE_AFTER");
    const bool reopened_source_identity_stable =
        reopened_source_id_ok && reopened_source_id_after_ok &&
        same_file_id(reopened_source_id, reopened_source_id_after);
    std::wprintf(
        L"REOPENED_ROOT_HANDLE_RENAME_SUCCESS=%d TARGET_MATCH=%d "
        L"SOURCE_IDENTITY_STABLE=%d\n",
        rename_via_reopened_handle ? 1 : 0, reopened_target_matches ? 1 : 0,
        reopened_source_identity_stable ? 1 : 0);

    CloseHandle(reopened_directory_handle);
    if (reopened_source != old_handle_source) CloseHandle(reopened_source);
    CloseHandle(old_handle_source);
    CloseHandle(parent_directory);

    const bool cleanup_old_source = cleanup_probe_path(
        old_handle_source_path, L"OLD_ROOT_SOURCE_FILE");
    const bool cleanup_old_target = cleanup_probe_path(
        old_handle_target_path, L"OLD_ROOT_TARGET_FILE");
    const bool cleanup_reopened_source = cleanup_probe_path(
        reopened_source_path_actual, L"REOPENED_ROOT_SOURCE_FILE");
    const bool cleanup_reopened_target = cleanup_probe_path(
        reopened_target_path, L"REOPENED_ROOT_TARGET_FILE");

    std::wprintf(
        L"RENAMED_ROOT_HANDLE_REUSE_CASE_SUMMARY STAGE_RENAME=%d "
        L"OLD_HANDLE_RENAME=%d REOPENED_HANDLE_RENAME=%d "
        L"STAGED_IDENTITY_STABLE=%d CLEANUP_OK=%d\n",
        stage_rename_ok ? 1 : 0, rename_via_renamed_handle ? 1 : 0,
        rename_via_reopened_handle ? 1 : 0, staged_identity_stable ? 1 : 0,
        cleanup_old_source && cleanup_old_target &&
        cleanup_reopened_source && cleanup_reopened_target ? 1 : 0);

    return stage_rename_ok && staged_identity_stable &&
        staged_close_ok != FALSE && rename_via_reopened_handle &&
        reopened_target_matches && reopened_source_identity_stable &&
        cleanup_old_source && cleanup_old_target &&
        cleanup_reopened_source && cleanup_reopened_target;
}

static bool run_reopened_root_handle_access_profile_case(
    const fs::path& source_dir,
    const fs::path& target_dir,
    const wchar_t* label,
    DWORD root_desired_access,
    DWORD root_share_mode,
    DWORD root_open_flags
) {
    const fs::path published_directory = target_dir / L"published-child";
    const std::wstring stem = std::wstring(L"source-") + label + L".tmp";
    const std::wstring basename = std::wstring(L"nested-") + label + L".tmp";
    const fs::path source_path = source_dir / stem;
    const fs::path target_path = published_directory / basename;

    std::wprintf(L"\n=== REOPENED_ROOT_PROFILE %ls ===\n", label);
    std::wprintf(
        L"ROOT_PROFILE DesiredAccess=0x%08lX ShareMode=0x%08lX Flags=0x%08lX\n",
        static_cast<unsigned long>(root_desired_access),
        static_cast<unsigned long>(root_share_mode),
        static_cast<unsigned long>(root_open_flags));

    HANDLE root = open_directory(
        published_directory, root_desired_access, root_share_mode, root_open_flags);
    if (root == INVALID_HANDLE_VALUE) {
        print_error(L"OPEN_REOPENED_ROOT_PROFILE_ERROR", GetLastError());
        return false;
    }
    HANDLE source = create_source(
        source_path, FILE_SHARE_READ | FILE_SHARE_WRITE);
    if (source == INVALID_HANDLE_VALUE) {
        print_error(L"CREATE_PROFILE_SOURCE_ERROR", GetLastError());
        CloseHandle(root);
        return false;
    }

    FILE_ID_INFO source_before{};
    const bool before_ok =
        read_file_id(source, source_before, L"PROFILE_SOURCE_BEFORE");
    const bool rename_ok = native_rename_by_handle(
        source, root, basename, label);
    const bool target_matches = observe_target_before_cwd_restore(
        target_path, source, label);
    FILE_ID_INFO source_after{};
    const bool after_ok =
        read_file_id(source, source_after, L"PROFILE_SOURCE_AFTER");
    const bool identity_stable =
        before_ok && after_ok && same_file_id(source_before, source_after);

    CloseHandle(source);
    CloseHandle(root);
    const bool source_cleanup = cleanup_probe_path(
        source_path, L"PROFILE_SOURCE_FILE");
    const bool target_cleanup = cleanup_probe_path(
        target_path, L"PROFILE_TARGET_FILE");

    std::wprintf(
        L"REOPENED_ROOT_PROFILE_SUMMARY %ls RENAME=%d TARGET_MATCH=%d "
        L"SOURCE_ID_STABLE=%d CLEANUP_OK=%d\n",
        label, rename_ok ? 1 : 0, target_matches ? 1 : 0,
        identity_stable ? 1 : 0, source_cleanup && target_cleanup ? 1 : 0);
    return rename_ok && target_matches && identity_stable &&
        source_cleanup && target_cleanup;
}


static bool run_preopened_restricted_root_handle_case(
    const fs::path& source_dir,
    const fs::path& target_dir
) {
    std::wprintf(L"\n=== PREOPENED_RESTRICTED_ROOT_HANDLE_MATRIX ===\n");

    const fs::path staged_directory = target_dir / L"stage-restricted-root";
    const fs::path published_directory = target_dir / L"published-restricted-root";
    const fs::path while_open_source_path =
        source_dir / L"source-preopened-restricted-root-while-stage-open.tmp";
    const fs::path while_open_target_path =
        published_directory / L"nested-preopened-restricted-root-while-stage-open.tmp";
    const fs::path after_close_source_path =
        source_dir / L"source-preopened-restricted-root-after-stage-close.tmp";
    const fs::path after_close_target_path =
        published_directory / L"nested-preopened-restricted-root-after-stage-close.tmp";
    const fs::path reopened_source_path =
        source_dir / L"source-reopened-restricted-root-after-stage-close.tmp";
    const fs::path reopened_target_path =
        published_directory / L"nested-reopened-restricted-root-after-stage-close.tmp";

    std::error_code ec;
    fs::create_directories(staged_directory, ec);
    if (ec) {
        std::fprintf(stderr, "create restricted staged directory failed: %s\n",
            ec.message().c_str());
        return false;
    }

    const DWORD restricted_root_access =
        FILE_LIST_DIRECTORY | FILE_TRAVERSE | FILE_READ_ATTRIBUTES | SYNCHRONIZE;
    const DWORD staging_rename_access = restricted_root_access | DELETE;
    const DWORD all_share_modes =
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE;
    const DWORD open_flags =
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT;

    HANDLE parent_directory = open_directory(
        target_dir, FILE_TRAVERSE | FILE_READ_ATTRIBUTES,
        all_share_modes, open_flags);
    HANDLE staging_rename_handle = open_directory(
        staged_directory, staging_rename_access, all_share_modes, open_flags);
    HANDLE preopened_restricted_root_handle = open_directory(
        staged_directory, restricted_root_access, all_share_modes, open_flags);

    if (parent_directory == INVALID_HANDLE_VALUE ||
        staging_rename_handle == INVALID_HANDLE_VALUE ||
        preopened_restricted_root_handle == INVALID_HANDLE_VALUE) {
        print_error(L"Open restricted-root lifecycle handles", GetLastError());
        if (parent_directory != INVALID_HANDLE_VALUE) CloseHandle(parent_directory);
        if (staging_rename_handle != INVALID_HANDLE_VALUE) CloseHandle(staging_rename_handle);
        if (preopened_restricted_root_handle != INVALID_HANDLE_VALUE) {
            CloseHandle(preopened_restricted_root_handle);
        }
        return false;
    }

    FILE_ID_INFO staging_id_before{};
    FILE_ID_INFO restricted_anchor_id_before{};
    const bool staging_id_ok =
        read_file_id(staging_rename_handle, staging_id_before, L"RESTRICTED_STAGE_BEFORE");
    const bool anchor_id_ok =
        read_file_id(preopened_restricted_root_handle, restricted_anchor_id_before,
            L"PREOPENED_RESTRICTED_ROOT_BEFORE");
    const bool same_directory_object_before =
        staging_id_ok && anchor_id_ok &&
        same_file_id(staging_id_before, restricted_anchor_id_before);

    std::wprintf(
        L"PREOPENED_RESTRICTED_ROOT_PROFILE DesiredAccess=0x%08lX "
        L"ShareMode=0x%08lX OpenFlags=0x%08lX SAME_FILE_ID_BEFORE_RENAME=%d\n",
        static_cast<unsigned long>(restricted_root_access),
        static_cast<unsigned long>(all_share_modes),
        static_cast<unsigned long>(open_flags),
        same_directory_object_before ? 1 : 0);

    const bool stage_rename_ok = native_rename_by_handle(
        staging_rename_handle, parent_directory, L"published-restricted-root",
        L"publish-staged-directory-for-restricted-root");
    print_handle_final_path(
        preopened_restricted_root_handle, L"PREOPENED_RESTRICTED_ROOT_FINAL_PATH");
    FILE_ID_INFO staging_id_after{};
    FILE_ID_INFO restricted_anchor_id_after{};
    const bool staging_after_ok =
        read_file_id(staging_rename_handle, staging_id_after, L"RESTRICTED_STAGE_AFTER");
    const bool anchor_after_ok =
        read_file_id(preopened_restricted_root_handle, restricted_anchor_id_after,
            L"PREOPENED_RESTRICTED_ROOT_AFTER_RENAME");
    const bool same_directory_object_after =
        staging_after_ok && anchor_after_ok &&
        same_file_id(staging_id_after, restricted_anchor_id_after);
    const bool published_directory_visible = fs::is_directory(published_directory);

    std::wprintf(
        L"RESTRICTED_STAGE_RENAME_OK=%d SAME_OBJECT_AFTER_RENAME=%d "
        L"PUBLISHED_DIRECTORY_VISIBLE=%d\n",
        stage_rename_ok ? 1 : 0, same_directory_object_after ? 1 : 0,
        published_directory_visible ? 1 : 0);

    if (!stage_rename_ok || !same_directory_object_after ||
        !published_directory_visible) {
        CloseHandle(preopened_restricted_root_handle);
        CloseHandle(staging_rename_handle);
        CloseHandle(parent_directory);
        return false;
    }

    // First try the pre-opened restricted handle while the staging HANDLE that
    // performed the directory rename is still open with DELETE DesiredAccess.
    HANDLE while_open_source = create_source(
        while_open_source_path, FILE_SHARE_READ | FILE_SHARE_WRITE);
    bool while_open_rename_ok = false;
    bool while_open_target_matches = false;
    bool while_open_source_stable = false;
    if (while_open_source == INVALID_HANDLE_VALUE) {
        print_error(L"Create source for preopened restricted root while stage open",
            GetLastError());
    } else {
        FILE_ID_INFO source_before{};
        const bool before_ok =
            read_file_id(while_open_source, source_before,
                L"PREOPENED_ROOT_WHILE_STAGE_OPEN_SOURCE_BEFORE");
        while_open_rename_ok = native_rename_by_handle(
            while_open_source, preopened_restricted_root_handle,
            L"nested-preopened-restricted-root-while-stage-open.tmp",
            L"rename-via-preopened-restricted-root-while-stage-delete-handle-open");
        while_open_target_matches = observe_target_before_cwd_restore(
            while_open_target_path, while_open_source,
            L"PREOPENED_RESTRICTED_ROOT_WHILE_STAGE_OPEN");
        FILE_ID_INFO source_after{};
        const bool after_ok =
            read_file_id(while_open_source, source_after,
                L"PREOPENED_ROOT_WHILE_STAGE_OPEN_SOURCE_AFTER");
        while_open_source_stable =
            before_ok && after_ok && same_file_id(source_before, source_after);
        CloseHandle(while_open_source);
    }

    // Close the DELETE-capable staging HANDLE, then retry with the exact same
    // pre-opened restricted RootDirectory HANDLE to isolate concurrent handle
    // presence from the directory object's rename history.
    SetLastError(ERROR_SUCCESS);
    const BOOL staging_close_ok = CloseHandle(staging_rename_handle);
    const DWORD staging_close_error = staging_close_ok ? ERROR_SUCCESS : GetLastError();
    staging_rename_handle = INVALID_HANDLE_VALUE;
    std::wprintf(
        L"CLOSE_STAGING_RENAME_HANDLE_OK=%d ERROR=%lu\n",
        staging_close_ok ? 1 : 0, staging_close_error);

    HANDLE after_close_source = create_source(
        after_close_source_path, FILE_SHARE_READ | FILE_SHARE_WRITE);
    bool after_close_rename_ok = false;
    bool after_close_target_matches = false;
    bool after_close_source_stable = false;
    if (after_close_source == INVALID_HANDLE_VALUE) {
        print_error(L"Create source for preopened restricted root after stage close",
            GetLastError());
    } else {
        FILE_ID_INFO source_before{};
        const bool before_ok =
            read_file_id(after_close_source, source_before,
                L"PREOPENED_ROOT_AFTER_STAGE_CLOSE_SOURCE_BEFORE");
        after_close_rename_ok = native_rename_by_handle(
            after_close_source, preopened_restricted_root_handle,
            L"nested-preopened-restricted-root-after-stage-close.tmp",
            L"rename-via-preopened-restricted-root-after-stage-delete-handle-close");
        after_close_target_matches = observe_target_before_cwd_restore(
            after_close_target_path, after_close_source,
            L"PREOPENED_RESTRICTED_ROOT_AFTER_STAGE_CLOSE");
        FILE_ID_INFO source_after{};
        const bool after_ok =
            read_file_id(after_close_source, source_after,
                L"PREOPENED_ROOT_AFTER_STAGE_CLOSE_SOURCE_AFTER");
        after_close_source_stable =
            before_ok && after_ok && same_file_id(source_before, source_after);
        CloseHandle(after_close_source);
    }

    // Finally, open the same published directory by path with identical
    // restricted access/share/flags and compare that newly-created handle.
    HANDLE reopened_restricted_root_handle = open_directory(
        published_directory, restricted_root_access, all_share_modes, open_flags);
    bool reopen_ok = reopened_restricted_root_handle != INVALID_HANDLE_VALUE;
    bool reopened_rename_ok = false;
    bool reopened_target_matches = false;
    bool reopened_source_stable = false;
    if (!reopen_ok) {
        print_error(L"Reopen restricted root after stage close", GetLastError());
    } else {
        HANDLE reopened_source = create_source(
            reopened_source_path, FILE_SHARE_READ | FILE_SHARE_WRITE);
        if (reopened_source == INVALID_HANDLE_VALUE) {
            print_error(L"Create source for reopened restricted root", GetLastError());
            reopen_ok = false;
        } else {
            FILE_ID_INFO source_before{};
            const bool before_ok =
                read_file_id(reopened_source, source_before,
                    L"REOPENED_RESTRICTED_ROOT_SOURCE_BEFORE");
            reopened_rename_ok = native_rename_by_handle(
                reopened_source, reopened_restricted_root_handle,
                L"nested-reopened-restricted-root-after-stage-close.tmp",
                L"rename-via-reopened-restricted-root-after-stage-delete-handle-close");
            reopened_target_matches = observe_target_before_cwd_restore(
                reopened_target_path, reopened_source,
                L"REOPENED_RESTRICTED_ROOT_AFTER_STAGE_CLOSE");
            FILE_ID_INFO source_after{};
            const bool after_ok =
                read_file_id(reopened_source, source_after,
                    L"REOPENED_RESTRICTED_ROOT_SOURCE_AFTER");
            reopened_source_stable =
                before_ok && after_ok && same_file_id(source_before, source_after);
            CloseHandle(reopened_source);
        }
    }

    if (reopened_restricted_root_handle != INVALID_HANDLE_VALUE) {
        CloseHandle(reopened_restricted_root_handle);
    }
    CloseHandle(preopened_restricted_root_handle);
    CloseHandle(parent_directory);

    const bool cleanup_while_open_source = cleanup_probe_path(
        while_open_source_path, L"PREOPENED_ROOT_WHILE_STAGE_OPEN_SOURCE");
    const bool cleanup_while_open_target = cleanup_probe_path(
        while_open_target_path, L"PREOPENED_ROOT_WHILE_STAGE_OPEN_TARGET");
    const bool cleanup_after_close_source = cleanup_probe_path(
        after_close_source_path, L"PREOPENED_ROOT_AFTER_STAGE_CLOSE_SOURCE");
    const bool cleanup_after_close_target = cleanup_probe_path(
        after_close_target_path, L"PREOPENED_ROOT_AFTER_STAGE_CLOSE_TARGET");
    const bool cleanup_reopened_source = cleanup_probe_path(
        reopened_source_path, L"REOPENED_RESTRICTED_ROOT_SOURCE");
    const bool cleanup_reopened_target = cleanup_probe_path(
        reopened_target_path, L"REOPENED_RESTRICTED_ROOT_TARGET");
    const bool cleanup_ok = cleanup_while_open_source && cleanup_while_open_target &&
        cleanup_after_close_source && cleanup_after_close_target &&
        cleanup_reopened_source && cleanup_reopened_target;

    std::wprintf(
        L"PREOPENED_RESTRICTED_ROOT_HANDLE_CASE_SUMMARY STAGE_RENAME=%d "
        L"SAME_OBJECT=%d WHILE_STAGE_HANDLE_OPEN=%d AFTER_STAGE_HANDLE_CLOSE=%d "
        L"REOPENED_AFTER_STAGE_CLOSE=%d CLEANUP_OK=%d\n",
        stage_rename_ok ? 1 : 0, same_directory_object_after ? 1 : 0,
        while_open_rename_ok ? 1 : 0, after_close_rename_ok ? 1 : 0,
        reopened_rename_ok ? 1 : 0, cleanup_ok ? 1 : 0);

    std::wprintf(
        L"PREOPENED_RESTRICTED_ROOT_OUTCOME TARGETS=%d/%d/%d SOURCE_IDS_STABLE=%d/%d/%d "
        L"STAGING_CLOSE_OK=%d\n",
        while_open_target_matches ? 1 : 0,
        after_close_target_matches ? 1 : 0,
        reopened_target_matches ? 1 : 0,
        while_open_source_stable ? 1 : 0,
        after_close_source_stable ? 1 : 0,
        reopened_source_stable ? 1 : 0,
        staging_close_ok ? 1 : 0);

    return stage_rename_ok && same_directory_object_before &&
        same_directory_object_after && staging_close_ok != FALSE &&
        after_close_rename_ok && after_close_target_matches &&
        after_close_source_stable && reopen_ok && reopened_rename_ok &&
        reopened_target_matches && reopened_source_stable && cleanup_ok;
}

int wmain() {
    wchar_t temp[MAX_PATH] = {};
    const DWORD count = GetTempPathW(MAX_PATH, temp);
    if (count == 0 || count >= MAX_PATH) {
        print_error(L"GetTempPathW", GetLastError());
        return 2;
    }
    const fs::path root = fs::path(temp) / L"servo-native-rename-probe";
    const fs::path source_dir = root / L"source";
    const fs::path target_dir = root / L"target";
    std::error_code ec;
    fs::remove_all(root, ec);
    fs::create_directories(source_dir, ec);
    if (ec) {
        std::fprintf(stderr, "create source dir failed: %s\n", ec.message().c_str());
        return 2;
    }
    fs::create_directories(target_dir, ec);
    if (ec) {
        std::fprintf(stderr, "create target dir failed: %s\n", ec.message().c_str());
        return 2;
    }

    wchar_t volume[MAX_PATH] = {};
    wchar_t filesystem[MAX_PATH] = {};
    if (GetVolumePathNameW(root.c_str(), volume, MAX_PATH) &&
        GetVolumeInformationW(volume, nullptr, 0, nullptr, nullptr, nullptr,
                              filesystem, MAX_PATH)) {
        std::wprintf(L"VOLUME=%ls FILESYSTEM=%ls\n", volume, filesystem);
    }
    using RtlGetVersionFn = LONG (WINAPI*)(OSVERSIONINFOW*);
    const HMODULE ntdll = GetModuleHandleW(L"ntdll.dll");
    const auto rtl_get_version = ntdll
        ? reinterpret_cast<RtlGetVersionFn>(GetProcAddress(ntdll, "RtlGetVersion"))
        : nullptr;
    OSVERSIONINFOW version{};
    version.dwOSVersionInfoSize = sizeof(version);
    if (rtl_get_version && rtl_get_version(&version) == 0) {
        std::wprintf(L"OS_VERSION=%lu.%lu BUILD=%lu (RtlGetVersion)\n",
            version.dwMajorVersion, version.dwMinorVersion, version.dwBuildNumber);
    }

    // Keep the NULL-root same-directory no-NUL and NUL cases on the exact same
    // helper path, with identical setup, observation, CWD restoration and cleanup.
    const bool same_dir_no_nul = run_case(
        target_dir, target_dir, L"same-dir-null-root-no-nul",
        L"same-dir-null-root-ab", false, true, false, false
    );
    const bool same_dir_with_nul = run_case(
        target_dir, target_dir, L"same-dir-null-root-with-nul",
        L"same-dir-null-root-ab", false, true, false, true
    );
    const bool same_dir_root_no_nul = run_case(
        target_dir, target_dir, L"same-dir-root-handle-no-nul",
        L"same-dir-root-handle-ab", true, true, false, false
    );
    const bool same_dir_root_with_nul = run_case(
        target_dir, target_dir, L"same-dir-root-handle-with-nul",
        L"same-dir-root-handle-ab", true, true, false, true
    );
    const bool absolute_ok = run_case(
        source_dir, target_dir, L"absolute-null-root-with-nul",
        L"absolute-null-root", false, false, true, true
    );
    const bool cross_dir_no_nul = run_case(
        source_dir, target_dir, L"cross-dir-root-handle-no-nul",
        L"cross-dir-root-handle-access-mask", true, false, false, false
    );
    const bool cross_dir_with_nul = run_case(
        source_dir, target_dir, L"cross-dir-root-handle-with-nul",
        L"cross-dir-root-handle-access-mask", true, false, false, true
    );
    const bool cross_dir_minimal_access_with_nul = run_case(
        source_dir, target_dir, L"cross-dir-root-handle-minimal-access-with-nul",
        L"cross-dir-root-handle-access-mask", true, false, false, true,
        FILE_TRAVERSE | FILE_READ_ATTRIBUTES,
        false, 0, true
    );
    const bool cross_dir_read_control_only_with_nul = run_case(
        source_dir, target_dir, L"cross-dir-root-handle-plus-read-control",
        L"cross-dir-root-handle-access-mask", true, false, false, true,
        FILE_TRAVERSE | FILE_READ_ATTRIBUTES | READ_CONTROL
    );
    const bool cross_dir_add_file_only_with_nul = run_case(
        source_dir, target_dir, L"cross-dir-root-handle-plus-add-file",
        L"cross-dir-root-handle-access-mask", true, false, false, true,
        FILE_TRAVERSE | FILE_READ_ATTRIBUTES | FILE_ADD_FILE
    );
    // Exact A/B against the WDK-minimum legacy case above: same source and
    // target paths, basename, HANDLE access/share flags, NUL-terminated buffer,
    // FileNameLength and buffer length. Only the Win32 information class and
    // its class-specific first DWORD change.
    const bool cross_dir_extended_info_minimal_access_with_nul = run_case(
        source_dir, target_dir, L"cross-dir-root-handle-file-rename-info-ex",
        L"cross-dir-root-handle-access-mask", true, false, false, true,
        FILE_TRAVERSE | FILE_READ_ATTRIBUTES, true, 0, true
    );
    // Repeat the exact cross-directory legacy and Ex inputs with the four
    // bytes needed to satisfy sizeof(FILE_RENAME_INFO) + FileNameLength.
    // The earlier cells used offset(FileName) + nameBytes + UTF-16 NUL.
    const size_t wdk_structure_tail_padding =
        sizeof(FILE_RENAME_INFO) - offsetof(FILE_RENAME_INFO, FileName);
    const bool cross_dir_legacy_wdk_minimum_buffer = run_case(
        source_dir, target_dir, L"cross-dir-root-handle-legacy-wdk-minimum-buffer",
        L"cross-dir-root-handle-access-mask", true, false, false, true,
        FILE_TRAVERSE | FILE_READ_ATTRIBUTES, false, 0, true,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT,
        wdk_structure_tail_padding
    );
    const bool cross_dir_ex_wdk_minimum_buffer = run_case(
        source_dir, target_dir, L"cross-dir-root-handle-ex-wdk-minimum-buffer",
        L"cross-dir-root-handle-access-mask", true, false, false, true,
        FILE_TRAVERSE | FILE_READ_ATTRIBUTES, true, 0, true,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT,
        wdk_structure_tail_padding
    );
    const bool renamed_root_directory_handle_reuse =
        run_renamed_root_directory_handle_reuse_case(source_dir, target_dir);
    const bool preopened_restricted_root_handle =
        run_preopened_restricted_root_handle_case(source_dir, target_dir);
    // Reproduce the same-parent access/buffer profile discussed in Microsoft
    // Q&A: 0x81 = FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES (no TRAVERSE),
    // source share READ, directory share READ|WRITE, no explicit NUL, and
    // 20 + FileNameLength bytes. Compare wrapper with Native class 10.
    const bool same_dir_root_handle_qna_0x81_no_nul = run_case(
        source_dir, target_dir, L"same-dir-root-handle-qna-0x81-no-nul",
        L"same-dir-root-handle-qna-0x81", true, true, false, false,
        FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES, false, 0, true,
        FILE_SHARE_READ,
        GENERIC_READ | GENERIC_WRITE | DELETE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        FILE_FLAG_BACKUP_SEMANTICS
    );
    // Identical Q&A profile and filename length, but satisfy the WDK DDI
    // minimum buffer length sizeof(FILE_RENAME_INFO) + FileName bytes.
    // On x64 this adds the four bytes between sizeof(struct)=24 and
    // offsetof(FileName)=20; the zero-filled trailing padding is not a NUL.
    const bool same_dir_root_handle_qna_0x81_no_nul_wdk_min_buffer = run_case(
        source_dir, target_dir, L"same-dir-root-handle-qna-0x81-no-nul-wdk-min-buffer",
        L"same-dir-root-handle-qna-0x81", true, true, false, false,
        FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES, false, 0, true,
        FILE_SHARE_READ,
        GENERIC_READ | GENERIC_WRITE | DELETE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        FILE_FLAG_BACKUP_SEMANTICS,
        sizeof(FILE_RENAME_INFO) - offsetof(FILE_RENAME_INFO, FileName)
    );

    // Full 2x2 on the two independent directory-HANDLE dimensions:
    // DesiredAccess contains DELETE or not; ShareMode contains FILE_SHARE_DELETE
    // or not. This avoids attributing a mixed-factor failure to either factor.
    const DWORD profile_base_access =
        FILE_LIST_DIRECTORY | FILE_TRAVERSE | FILE_READ_ATTRIBUTES | SYNCHRONIZE;
    const DWORD profile_base_share = FILE_SHARE_READ | FILE_SHARE_WRITE;
    const DWORD profile_open_flags =
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT;
    const bool profile_no_delete_access_no_delete_share =
        run_reopened_root_handle_access_profile_case(
            source_dir, target_dir, L"no-delete-access-no-delete-share",
            profile_base_access, profile_base_share, profile_open_flags);
    const bool profile_delete_access_only =
        run_reopened_root_handle_access_profile_case(
            source_dir, target_dir, L"delete-access-only",
            profile_base_access | DELETE, profile_base_share, profile_open_flags);
    const bool profile_delete_share_only =
        run_reopened_root_handle_access_profile_case(
            source_dir, target_dir, L"delete-share-only",
            profile_base_access, profile_base_share | FILE_SHARE_DELETE,
            profile_open_flags);
    const bool profile_delete_access_and_share =
        run_reopened_root_handle_access_profile_case(
            source_dir, target_dir, L"delete-access-and-share",
            profile_base_access | DELETE,
            profile_base_share | FILE_SHARE_DELETE, profile_open_flags);
    const bool profile_wdk_minimum = run_reopened_root_handle_access_profile_case(
        source_dir, target_dir, L"wdk-minimum-access",
        FILE_TRAVERSE | FILE_READ_ATTRIBUTES,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT);

    std::wprintf(
        L"\nSUMMARY absolute_null_root=%d same_dir_null_root_no_nul=%d "
        L"same_dir_null_root_with_nul=%d same_dir_root_handle_no_nul=%d "
        L"same_dir_root_handle_with_nul=%d cross_dir_root_handle_no_nul=%d "
        L"cross_dir_root_handle_with_nul=%d "
        L"cross_dir_root_handle_minimal_access_with_nul=%d "
        L"cross_dir_root_handle_plus_read_control=%d "
        L"cross_dir_root_handle_plus_add_file=%d "
        L"cross_dir_extended_info_minimal_access_with_nul=%d "
        L"cross_dir_legacy_wdk_minimum_buffer=%d "
        L"cross_dir_ex_wdk_minimum_buffer=%d "
        L"renamed_root_directory_handle_reuse=%d "
        L"preopened_restricted_root_handle=%d "
        L"same_dir_root_handle_qna_0x81_no_nul=%d "
        L"same_dir_root_handle_qna_0x81_no_nul_wdk_min_buffer=%d "
        L"profile_no_delete_access_no_delete_share=%d "
        L"profile_delete_access_only=%d profile_delete_share_only=%d "
        L"profile_delete_access_and_share=%d profile_wdk_minimum=%d\n",
        absolute_ok ? 1 : 0, same_dir_no_nul ? 1 : 0,
        same_dir_with_nul ? 1 : 0, same_dir_root_no_nul ? 1 : 0,
        same_dir_root_with_nul ? 1 : 0, cross_dir_no_nul ? 1 : 0,
        cross_dir_with_nul ? 1 : 0, cross_dir_minimal_access_with_nul ? 1 : 0,
        cross_dir_read_control_only_with_nul ? 1 : 0,
        cross_dir_add_file_only_with_nul ? 1 : 0,
        cross_dir_extended_info_minimal_access_with_nul ? 1 : 0,
        cross_dir_legacy_wdk_minimum_buffer ? 1 : 0,
        cross_dir_ex_wdk_minimum_buffer ? 1 : 0,
        renamed_root_directory_handle_reuse ? 1 : 0,
        preopened_restricted_root_handle ? 1 : 0,
        same_dir_root_handle_qna_0x81_no_nul ? 1 : 0,
        same_dir_root_handle_qna_0x81_no_nul_wdk_min_buffer ? 1 : 0,
        profile_no_delete_access_no_delete_share ? 1 : 0,
        profile_delete_access_only ? 1 : 0,
        profile_delete_share_only ? 1 : 0,
        profile_delete_access_and_share ? 1 : 0,
        profile_wdk_minimum ? 1 : 0
    );
    fs::remove_all(root, ec);
    std::wprintf(L"PROBE_ROOT_CLEANUP_OK=%d ERROR=%lu\n",
        ec ? 0 : 1, static_cast<unsigned long>(ec.value()));

    // Diagnostic variants may produce documented or environment-specific errors.
    // Only the absolute-path positive control is a CI pass/fail requirement.
    return absolute_ok ? 0 : 1;
}
