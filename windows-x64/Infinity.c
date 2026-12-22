// SPDX-License-Identifier: GPL-2.0-or-later
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <bcrypt.h>
#include <shellapi.h>
#include <shlobj.h>
#include <strsafe.h>
#include <winhttp.h>
#include "payload.h"

static int error(const WCHAR *message) {
    MessageBoxW(NULL, message, L"Infinity • Windows QA", MB_OK | MB_ICONERROR);
    return 1;
}

// Compare every selected file with pins compiled into this build. SHA-256
// checks installation consistency. It does not authenticate an unsigned EXE.
static BOOL matches(BCRYPT_ALG_HANDLE alg, const WCHAR *path, const BYTE *pin) {
    HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                           FILE_FLAG_SEQUENTIAL_SCAN | FILE_FLAG_OPEN_REPARSE_POINT, NULL);
    if (f == INVALID_HANDLE_VALUE) return FALSE;
    BCRYPT_HASH_HANDLE hash = NULL;
    BYTE digest[32], buffer[65536];
    DWORD count;
    BOOL ok = FALSE;
    if (BCryptCreateHash(alg, &hash, NULL, 0, NULL, 0, 0) >= 0) {
        while (ReadFile(f, buffer, sizeof(buffer), &count, NULL)) {
            if (count == 0) {
                ok = BCryptFinishHash(hash, digest, sizeof(digest), 0) >= 0 &&
                     !memcmp(digest, pin, sizeof(digest));
                break;
            }
            if (BCryptHashData(hash, buffer, count, 0) < 0) break;
        }
        BCryptDestroyHash(hash);
    }
    CloseHandle(f);
    return ok;
}

static BOOL verify(void) {
    BCRYPT_ALG_HANDLE alg = NULL;
    if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, NULL, 0) < 0) return FALSE;
    BOOL ok = TRUE;
    for (size_t i = 0; i < ARRAYSIZE(pins); ++i) {
        if (!matches(alg, pins[i].path, pins[i].sha256)) {
            ok = FALSE;
            break;
        }
    }
    BCryptCloseAlgorithmProvider(alg, 0);
    return ok;
}

// Explicit Start menu action only. Read a small decimal Windows build
// number, never an arbitrary URL, command or installer from the network.
static int checkUpdates(void) {
    HINTERNET http = WinHttpOpen(L"Infinity Windows QA", WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,
                                WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    HINTERNET server = NULL, request = NULL;
    char raw[16] = {0};
    DWORD status = 0, length = sizeof(status), n = 0, used = 0;
    int version = 0;
    if (!http) goto done;
    WinHttpSetTimeouts(http, 6000, 6000, 6000, 6000);
    server = WinHttpConnect(http, L"raw.githubusercontent.com", INTERNET_DEFAULT_HTTPS_PORT, 0);
    if (!server) goto done;
    request = WinHttpOpenRequest(server, L"GET",
        L"/mahfouzhassine8-ops/project-infinity/infinity-windows-x64/windows-x64/channel.txt",
        NULL, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES, WINHTTP_FLAG_SECURE);
    if (!request || !WinHttpSendRequest(request, NULL, 0, NULL, 0, 0, 0) ||
        !WinHttpReceiveResponse(request, NULL) ||
        !WinHttpQueryHeaders(request, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
                             NULL, &status, &length, NULL) || status != 200) goto done;
    do {
        if (used >= sizeof(raw) || !WinHttpReadData(request, raw+used, sizeof(raw)-used, &n)) goto done;
        used += n;
    } while (n);
    if (used < 2 || used > 9 || raw[used-1] != '\n') goto done;
    for (DWORD i = 0; i < used-1; ++i) {
        if (raw[i] < '0' || raw[i] > '9') { version = 0; break; }
        version = version*10 + raw[i]-'0';
    }
done:
    if (request) WinHttpCloseHandle(request);
    if (server) WinHttpCloseHandle(server);
    if (http) WinHttpCloseHandle(http);
    if (!version) return error(L"Unable to read the Infinity Windows QA channel. Try again later.");
    if (version <= QA_BUILD) {
        MessageBoxW(NULL, L"No newer Windows QA build is listed.", L"Infinity", MB_OK);
    } else if (MessageBoxW(NULL, L"A newer Infinity Windows QA build is available. Open its release page?",
                           L"Infinity", MB_YESNO | MB_ICONINFORMATION) == IDYES) {
        WCHAR url[256];
        StringCchPrintfW(url, ARRAYSIZE(url),
            L"https://github.com/mahfouzhassine8-ops/project-infinity/releases/tag/infinity-windows-x64-qa-%d", version);
        if ((INT_PTR)ShellExecuteW(NULL, L"open", url, NULL, NULL, SW_SHOWNORMAL) <= 32)
            return error(L"The release page could not be opened.");
    }
    return 0;
}

static BOOL CALLBACK brandWindow(HWND hwnd, LPARAM pid) {
    DWORD owner;
    WCHAR name[64];
    GetWindowThreadProcessId(hwnd, &owner);
    if (owner != (DWORD)pid || !IsWindowVisible(hwnd) ||
        !GetClassNameW(hwnd, name, ARRAYSIZE(name)) || lstrcmpiW(name, L"Kodi")) return TRUE;
    DWORD_PTR unused;
    SendMessageTimeoutW(hwnd, WM_SETTEXT, 0, (LPARAM)L"Infinity", SMTO_ABORTIFHUNG, 500, &unused);
    HICON icon = LoadIconW(GetModuleHandleW(NULL), MAKEINTRESOURCEW(1));
    for (int i = ICON_SMALL; i <= ICON_BIG; ++i)
        SendMessageTimeoutW(hwnd, WM_SETICON, i, (LPARAM)icon, SMTO_ABORTIFHUNG, 500, &unused);
    return FALSE;
}

int WINAPI wWinMain(HINSTANCE app, HINSTANCE previous, LPWSTR args, int show) {
    (void)app; (void)previous; (void)show;
    SetCurrentProcessExplicitAppUserModelID(L"ProjectInfinity.Windows.x64");
    if (lstrcmpiW(args, L"--updates") == 0) return checkUpdates();
    WCHAR dir[MAX_PATH], exe[MAX_PATH], cmd[2 * MAX_PATH];
    DWORD len = GetModuleFileNameW(NULL, dir, ARRAYSIZE(dir));
    if (!len || len >= ARRAYSIZE(dir) || !wcsrchr(dir, L'\\')) return error(L"Invalid install path.");
    *wcsrchr(dir, L'\\') = 0;
    HANDLE lock = CreateMutexW(NULL, FALSE, L"Local\\ProjectInfinity.Windows.x64");
    if (!lock || GetLastError() == ERROR_ALREADY_EXISTS)
        return error(L"Infinity is already running or updating.");
    HANDLE kodi = OpenMutexW(SYNCHRONIZE, FALSE, L"Kodi Media Center");
    if (kodi || GetLastError() != ERROR_FILE_NOT_FOUND)
        return error(L"Close the other Kodi or Infinity window before starting Infinity.");
    if (!SetCurrentDirectoryW(dir) ||
        FAILED(StringCchPrintfW(exe, ARRAYSIZE(exe), L"%ls\\InfinityEngine.bin", dir)) ||
        FAILED(StringCchPrintfW(cmd, ARRAYSIZE(cmd), L"\"%ls\" -p", exe)))
        return error(L"Unable to locate the private Windows engine.");
    if (!verify()) return error(L"Infinity files are missing or changed. Reinstall this QA build. Your profile is preserved.");
    if (!CreateDirectoryW(L"portable_data", NULL) && GetLastError() != ERROR_ALREADY_EXISTS)
        return error(L"Could not create the private Infinity profile.");
    DWORD attrs = GetFileAttributesW(L"portable_data");
    if (attrs == INVALID_FILE_ATTRIBUTES || !(attrs & FILE_ATTRIBUTE_DIRECTORY) ||
        (attrs & FILE_ATTRIBUTE_REPARSE_POINT))
        return error(L"Infinity requires its own local profile directory.");
    SetEnvironmentVariableW(L"KODI_HOME", NULL);
    SetEnvironmentVariableW(L"PYTHONPATH", NULL);
    SetEnvironmentVariableW(L"PYTHONHOME", NULL);
    SetEnvironmentVariableW(L"PYTHONDONTWRITEBYTECODE", L"1");
    STARTUPINFOW si = {0};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi;
    if (!CreateProcessW(exe, cmd, NULL, NULL, FALSE, 0, NULL, dir, &si, &pi))
        return error(L"The x64 engine could not start. Check Microsoft Visual C++ x64 and reinstall Infinity.");
    CloseHandle(pi.hThread);
    for (unsigned i=0; i<120 && WaitForSingleObject(pi.hProcess, 250)==WAIT_TIMEOUT; i++)
        if (!EnumWindows(brandWindow, pi.dwProcessId)) break;
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD result = 1;
    GetExitCodeProcess(pi.hProcess, &result);
    CloseHandle(pi.hProcess);
    CloseHandle(lock);
    return (int)result;
}
