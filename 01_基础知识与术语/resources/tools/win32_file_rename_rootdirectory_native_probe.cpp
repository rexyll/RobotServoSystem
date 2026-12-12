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

static HANDLE open_directory(const fs::path& path, DWORD desired_access) {
    return CreateFileW(
        path.c_str(),
        desired_access,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        nullptr,
        OPEN_EXISTING,
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT,
        nullptr
    );
}

static HANDLE create_source(const fs::path& path) {
    return CreateFileW(
        path.c_str(),
        GENERIC_READ | GENERIC_WRITE | DELETE | READ_CONTROL,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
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
    const ULONG mapped_error = rtl_nt_status_to_dos_error
        ? rtl_nt_status_to_dos_error(status)
        : ERROR_MR_MID_NOT_FOUND;

    std::wprintf(
        L"NATIVE_NTSET_%ls AVAILABLE=1 INFORMATION_CLASS=%lu "
        L"RETURN_NTSTATUS=0x%08lX IO_STATUS_VALID=%d "
        L"IO_STATUS_NTSTATUS=0x%08lX IO_INFORMATION=%llu "
        L"NTSTATUS_TO_DOS_ERROR=%lu PENDING=%d\n",
        label, static_cast<unsigned long>(native_information_class),
        static_cast<unsigned long>(status), pending ? 0 : 1,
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
    bool run_native_diagnostic = false
) {
    const size_t name_bytes = name.size() * sizeof(wchar_t);
    const size_t prefix = offsetof(FILE_RENAME_INFO, FileName);
    const size_t total = prefix + name_bytes + (append_terminator ? sizeof(wchar_t) : 0);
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
    bool run_native_diagnostic = false
) {
    const fs::path actual_source_dir = same_directory ? target_dir : source_dir;
    const fs::path source_path =
        actual_source_dir / (std::wstring(L"source-") + file_stem + L".tmp");
    const fs::path target_path =
        target_dir / (std::wstring(L"target-") + file_stem + L".tmp");

    HANDLE source = create_source(source_path);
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
        target_directory = open_directory(target_dir, root_directory_access);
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
        run_native_diagnostic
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

    std::wprintf(
        L"\nSUMMARY absolute_null_root=%d same_dir_null_root_no_nul=%d "
        L"same_dir_null_root_with_nul=%d same_dir_root_handle_no_nul=%d "
        L"same_dir_root_handle_with_nul=%d cross_dir_root_handle_no_nul=%d "
        L"cross_dir_root_handle_with_nul=%d "
        L"cross_dir_root_handle_minimal_access_with_nul=%d "
        L"cross_dir_root_handle_plus_read_control=%d "
        L"cross_dir_root_handle_plus_add_file=%d "
        L"cross_dir_extended_info_minimal_access_with_nul=%d\n",
        absolute_ok ? 1 : 0, same_dir_no_nul ? 1 : 0,
        same_dir_with_nul ? 1 : 0, same_dir_root_no_nul ? 1 : 0,
        same_dir_root_with_nul ? 1 : 0, cross_dir_no_nul ? 1 : 0,
        cross_dir_with_nul ? 1 : 0, cross_dir_minimal_access_with_nul ? 1 : 0,
        cross_dir_read_control_only_with_nul ? 1 : 0,
        cross_dir_add_file_only_with_nul ? 1 : 0,
        cross_dir_extended_info_minimal_access_with_nul ? 1 : 0
    );
    fs::remove_all(root, ec);
    std::wprintf(L"PROBE_ROOT_CLEANUP_OK=%d ERROR=%lu\n",
        ec ? 0 : 1, static_cast<unsigned long>(ec.value()));

    // Diagnostic variants may produce documented or environment-specific errors.
    // Only the absolute-path positive control is a CI pass/fail requirement.
    return absolute_ok ? 0 : 1;
}
