#pragma once
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <chrono>
#include <filesystem>
#include <string>
#include <vector>
#include <algorithm>
#include <cstdint>

class GenerationProcess {
    HANDLE process = nullptr, job = nullptr;
    std::chrono::steady_clock::time_point started;
    static std::wstring environment(const wchar_t* name) {
        const DWORD size = GetEnvironmentVariableW(name, nullptr, 0);
        if (!size) return {};
        std::wstring value(size, L'\0');
        value.resize(GetEnvironmentVariableW(name, value.data(), size));
        return value;
    }
    static std::filesystem::path python(const std::filesystem::path& root) {
        const auto overridePath = environment(L"GAME_PYTHON");
        if (!overridePath.empty()) return overridePath;
        return root / "GenerationMAP/runtime/python/python.exe";
    }
    static std::wstring quote(const std::wstring& value) {

        std::wstring result = L"\"";
        unsigned slashes = 0;
        for (wchar_t c : value) {
            if (c == L'\\') { ++slashes; continue; }
            result.append(c == L'\"' ? slashes * 2 + 1 : slashes, L'\\');
            slashes = 0;
            result += c;
        }
        result.append(slashes * 2, L'\\');
        return result + L"\"";
    }
    void close() {
        if (job) { CloseHandle(job); job = nullptr; }
        if (process) { CloseHandle(process); process = nullptr; }
    }
public:
    enum class Result { Running, Succeeded, Failed };
    std::uint64_t seed = 0;
    DWORD exitCode = 0;
    GenerationProcess() = default;
    GenerationProcess(const GenerationProcess&) = delete;
    GenerationProcess& operator=(const GenerationProcess&) = delete;
    ~GenerationProcess() { close(); }
    bool start(const std::filesystem::path& root) {
        if (process) return false;
        const auto interpreter = python(root);
        const auto script = root / "GenerationMAP/generate.py";
        if (interpreter.empty() || !std::filesystem::is_regular_file(interpreter) || !std::filesystem::is_regular_file(script))
            return false;
        seed = std::max(seed + 1, static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::system_clock::now().time_since_epoch()).count()));
        const auto command = quote(interpreter.wstring()) + L" -I -B " + quote(script.wstring()) +
                             L" --seed " + std::to_wstring(seed);
        std::vector<wchar_t> writable(command.begin(), command.end());
        writable.push_back(0);
        SECURITY_ATTRIBUTES security{sizeof(SECURITY_ATTRIBUTES), nullptr, TRUE};
        HANDLE output = CreateFileW(L"NUL", GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE, &security, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
        HANDLE input = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
            &security, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (output == INVALID_HANDLE_VALUE || input == INVALID_HANDLE_VALUE) {
            if (output != INVALID_HANDLE_VALUE) CloseHandle(output);
            if (input != INVALID_HANDLE_VALUE) CloseHandle(input);
            return false;
        }
        job = CreateJobObjectW(nullptr, nullptr);
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        if (!job || !SetInformationJobObject(job, JobObjectExtendedLimitInformation, &limits, sizeof(limits))) {
            CloseHandle(output); CloseHandle(input); close(); return false;
        }
        STARTUPINFOW startup{};
        startup.cb = sizeof(startup);
        startup.dwFlags = STARTF_USESTDHANDLES;
        startup.hStdOutput = startup.hStdError = output;
        startup.hStdInput = input;
        PROCESS_INFORMATION info{};
        const BOOL created = CreateProcessW(interpreter.c_str(), writable.data(), nullptr, nullptr, TRUE,
            CREATE_NO_WINDOW | CREATE_SUSPENDED, nullptr, root.c_str(), &startup, &info);
        CloseHandle(output); CloseHandle(input);
        if (!created) { close(); return false; }
        process = info.hProcess;
        if (!AssignProcessToJobObject(job, process)) {
            TerminateProcess(process, 1); CloseHandle(info.hThread); close(); return false;
        }
        if (ResumeThread(info.hThread) == DWORD(-1)) {
            CloseHandle(info.hThread); close(); return false;
        }
        CloseHandle(info.hThread);
        started = std::chrono::steady_clock::now();
        return true;
    }
    Result poll() {
        if (!process) return Result::Failed;
        const DWORD status = WaitForSingleObject(process, 0);
        if (status == WAIT_TIMEOUT) {
            if (std::chrono::steady_clock::now() - started < std::chrono::minutes(5)) return Result::Running;
            exitCode = ERROR_TIMEOUT; close(); return Result::Failed;
        }
        if (status != WAIT_OBJECT_0 || !GetExitCodeProcess(process, &exitCode)) {
            close(); return Result::Failed;
        }
        const auto result = exitCode == 0 ? Result::Succeeded : Result::Failed;
        close();
        return result;
    }
};
