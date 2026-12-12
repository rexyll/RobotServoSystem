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

static HANDLE open_directory(const fs::path& path) {
    return CreateFileW(
        path.c_str(),
        FILE_TRAVERSE | FILE_READ_ATTRIBUTES | READ_CONTROL | FILE_ADD_FILE,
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

static bool rename_with_sdk_layout(
    HANDLE source,
    HANDLE root_directory,
    const std::wstring& name,
    const wchar_t* label,
    bool append_terminator = false
) {
    const size_t name_bytes = name.size() * sizeof(wchar_t);
    const size_t prefix = offsetof(FILE_RENAME_INFO, FileName);
    const size_t total = prefix + name_bytes + (append_terminator ? sizeof(wchar_t) : 0);
    std::vector<unsigned char> storage(total, 0);

    auto* info = reinterpret_cast<FILE_RENAME_INFO*>(storage.data());
    info->ReplaceIfExists = FALSE;
    info->RootDirectory = root_directory;
    info->FileNameLength = static_cast<DWORD>(name_bytes);
    if (name_bytes != 0) {
        std::memcpy(info->FileName, name.data(), name_bytes);
    }
    if (append_terminator) info->FileName[name.size()] = L'\0';

    std::wprintf(L"\nCASE %ls (append_terminator=%d)\n", label, append_terminator ? 1 : 0);
    std::wprintf(L"sizeof(FILE_RENAME_INFO)=%zu offsetof(FileName)=%zu total=%zu name_bytes=%zu\n",
        sizeof(FILE_RENAME_INFO), prefix, total, name_bytes);
    std::wprintf(L"RootDirectory=%p ReplaceIfExists=%u FileNameLength=%lu\n",
        root_directory, static_cast<unsigned>(info->ReplaceIfExists),
        static_cast<unsigned long>(info->FileNameLength));
    std::wprintf(L"BUFFER_HEX=");
    for (size_t i = 0; i < total; ++i) std::wprintf(L"%02X", storage[i]);
    std::wprintf(L"\n");

    SetLastError(ERROR_SUCCESS);
    const BOOL ok = SetFileInformationByHandle(
        source, FileRenameInfo, info, static_cast<DWORD>(total)
    );
    const DWORD error = ok ? ERROR_SUCCESS : GetLastError();
    std::wprintf(L"SetFileInformationByHandle=%ls\n", ok ? L"TRUE" : L"FALSE");
    print_error(L"GetLastError", error);
    return ok != FALSE;
}

static bool run_case(
    const fs::path& source_dir,
    const fs::path& target_dir,
    const wchar_t* case_name,
    bool use_root_handle,
    bool same_directory,
    bool use_absolute_name
) {
    const fs::path actual_source_dir = same_directory ? target_dir : source_dir;
    const fs::path source_path = actual_source_dir / (std::wstring(L"source-") + case_name + L".tmp");
    const fs::path target_path = target_dir / (std::wstring(L"target-") + case_name + L".tmp");
    HANDLE source = create_source(source_path);
    if (source == INVALID_HANDLE_VALUE) {
        print_error(L"CreateFileW(source)", GetLastError());
        return false;
    }

    HANDLE target = INVALID_HANDLE_VALUE;
    if (use_root_handle) {
        target = open_directory(target_dir);
        if (target == INVALID_HANDLE_VALUE) {
            print_error(L"CreateFileW(target directory)", GetLastError());
            CloseHandle(source);
            DeleteFileW(source_path.c_str());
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
            if (target != INVALID_HANDLE_VALUE) CloseHandle(target);
            CloseHandle(source);
            DeleteFileW(source_path.c_str());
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
        std::wprintf(L"RELATIVE_NAME_RESOLVES_TO=%ls\n", resolved_name);
    }
    std::wprintf(L"SOURCE_PATH=%ls\nTARGET_PATH=%ls\n",
        source_path.c_str(), target_path.c_str());
    const bool renamed = rename_with_sdk_layout(
        source, use_root_handle ? target : nullptr, file_name, case_name
    );

    if (changed_directory && !SetCurrentDirectoryW(previous_directory)) {
        print_error(L"SetCurrentDirectoryW(restore)", GetLastError());
    }
    if (target != INVALID_HANDLE_VALUE) CloseHandle(target);
    CloseHandle(source);
    if (!renamed) DeleteFileW(source_path.c_str());
    if (renamed) {
        SetLastError(ERROR_SUCCESS);
        const DWORD attributes = GetFileAttributesW(target_path.c_str());
        const DWORD attribute_error = attributes == INVALID_FILE_ATTRIBUTES
            ? GetLastError() : ERROR_SUCCESS;
        std::wprintf(L"TARGET_PATH_EXISTS=%d ATTRIBUTE_ERROR=%lu\n",
            attributes != INVALID_FILE_ATTRIBUTES, attribute_error);
    }
    return renamed;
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

    const bool absolute_ok = run_case(
        source_dir, target_dir, L"absolute-null-root", false, false, true
    );
    const bool current_relative_ok = run_case(
        target_dir, target_dir, L"same-dir-null-root", false, true, false
    );
    const bool root_relative_ok = run_case(
        source_dir, target_dir, L"cross-dir-root-handle", true, false, false
    );
    // NUL-terminated A/B variants: FileNameLength remains the UTF-16 byte
    // length excluding the terminator, while dwBufferSize includes it.
    const fs::path same_nul_source = target_dir / L"source-same-dir-null-root-nul.tmp";
    HANDLE same_nul_handle = create_source(same_nul_source);
    bool same_nul_ok = false;
    if (same_nul_handle != INVALID_HANDLE_VALUE) {
        wchar_t previous[MAX_PATH] = {};
        const DWORD n = GetCurrentDirectoryW(MAX_PATH, previous);
        if (n && n < MAX_PATH && SetCurrentDirectoryW(target_dir.c_str())) {
            same_nul_ok = rename_with_sdk_layout(
                same_nul_handle, nullptr, L"target-same-dir-null-root-nul.tmp",
                L"same-dir-null-root-with-nul", true
            );
            SetCurrentDirectoryW(previous);
        }
        CloseHandle(same_nul_handle);
        if (!same_nul_ok) DeleteFileW(same_nul_source.c_str());
    }
    const fs::path cross_nul_source = source_dir / L"source-cross-dir-root-handle-nul.tmp";
    HANDLE cross_nul_handle = create_source(cross_nul_source);
    bool cross_nul_ok = false;
    if (cross_nul_handle != INVALID_HANDLE_VALUE) {
        HANDLE target_nul = open_directory(target_dir);
        if (target_nul != INVALID_HANDLE_VALUE) {
            cross_nul_ok = rename_with_sdk_layout(
                cross_nul_handle, target_nul, L"target-cross-dir-root-handle-nul.tmp",
                L"cross-dir-root-handle-with-nul", true
            );
            CloseHandle(target_nul);
        }
        CloseHandle(cross_nul_handle);
        if (!cross_nul_ok) DeleteFileW(cross_nul_source.c_str());
    }
    std::wprintf(L"\nSUMMARY absolute_null_root=%d same_dir_null_root=%d cross_dir_root_handle=%d same_dir_null_root_nul=%d cross_dir_root_handle_nul=%d\n",
        absolute_ok, current_relative_ok, root_relative_ok, same_nul_ok, cross_nul_ok);
    fs::remove_all(root, ec);
    // The two NULL-root controls are expected to succeed. The HANDLE-relative
    // result is diagnostic: this probe records either result without assuming
    // that a hosted runner's error code establishes the API contract.
    // The absolute-path case is the required positive control. Relative cases
    // are diagnostic observations and may fail without failing this probe.
    return absolute_ok ? 0 : 1;
}
