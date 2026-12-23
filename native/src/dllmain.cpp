// OG Enemy Skill: the Enemy Skill Materia learns by being hit, as in the 1997 original (CaitGPT/FFVII-Modding#906).
//
// A UE4SS C++ mod for UE4SS 3.0.1 on FINAL FANTASY VII REBIRTH 1.005 (Epic or Steam). When an enemy hits a party member
// who has Enemy Skill equipped with an ability that matches an Enemy Skill (skills.hpp), the game's own learn routine
// learns it: the routine Biological Intel's rewards use, which writes the game's own list of learned skills (learn.hpp).
// The mod writes no save data itself. Every game function it calls is found by a byte pattern that must match exactly
// once (sites.hpp); otherwise the mod stays off and says why in OGEnemySkill.log.
//
// Settings: OGEnemySkill.ini in End\Mods\OGEnemySkill (where reLink's menu edits it) or else beside this mod. A background thread reads
// it again when it changes; without the file the defaults hold.
//
// TEST ONLY (dev.txt beside the mod): a file learn.txt naming a skill row (M_CMD_003_atk003_01) or its name
// (Self-Destruct) makes the mod learn it through the game's routine at the next frame safe point, so a game test can
// check the routine and the list without finding the enemy first. Never in a release.
#include <Windows.h>
#include <Mod/CppUserModBase.hpp>

#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <deque>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <string>
#include <thread>

#include "additions.hpp"
#include "beatdown.hpp"
#include "doom.hpp"
#include "learn.hpp"
#include "settings.hpp"
#include "sites.hpp"

namespace OGEnemySkill
{
    constexpr const char* Version = "1.0.1";

    // ---- Log (OGEnemySkill.log beside the mod, at most 2 MB a session). Lines are queued and written by a thread
    // of their own, so the game thread never waits on the disk. ----
    std::filesystem::path mod_dir;
    std::mutex log_mutex;
    std::condition_variable log_wake;
    std::deque<std::string> log_lines;
    bool log_stop = false;
    void Log(const std::string& line)
    {
        SYSTEMTIME t;
        GetSystemTime(&t);
        char stamp[32];
        std::snprintf(stamp, sizeof(stamp), "%02d:%02d:%02d.%03dZ ", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds);
        {
            std::lock_guard guard(log_mutex);
            if (log_lines.size() > 4096) return;
            log_lines.push_back(stamp + line);
        }
        log_wake.notify_one();
    }
    void LogWriter()
    {
        size_t written = 0;
        std::unique_lock lock(log_mutex);
        while (!log_stop) {
            log_wake.wait(lock, [] { return log_stop || !log_lines.empty(); });
            std::deque<std::string> batch;
            batch.swap(log_lines);
            lock.unlock();
            if (written < (2u << 20) && !batch.empty()) {
                std::ofstream f(mod_dir / "OGEnemySkill.log", std::ios::app);
                for (const std::string& line : batch) {
                    f << line << "\n";
                    written += line.size() + 1;
                }
            }
            lock.lock();
        }
    }

    std::string Trim(std::string s)
    {
        const auto a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
        return a == std::string::npos ? std::string() : s.substr(a, b - a + 1);
    }

    std::atomic<bool> stop{false};
    std::filesystem::path ini_path;
    std::filesystem::file_time_type ini_time{};
    void LoadSettings(bool first)
    {
        std::error_code ec;
        if (ini_path.empty()) {
            wchar_t exe[MAX_PATH]{};
            GetModuleFileNameW(nullptr, exe, MAX_PATH);
            const auto end = std::filesystem::path(exe).parent_path().parent_path().parent_path();   // End\Binaries\Win64\...
            for (const auto& p : {end / "Mods" / "OGEnemySkill" / "OGEnemySkill.ini", mod_dir / "OGEnemySkill.ini"})
                if (std::filesystem::exists(p, ec)) { ini_path = p; break; }
            if (ini_path.empty()) { if (first) Log("settings: no OGEnemySkill.ini; using the defaults"); return; }
        }
        const auto when = std::filesystem::last_write_time(ini_path, ec);
        if (ec || (!first && when == ini_time)) return;
        std::ifstream f(ini_path);
        if (!f) return;                                         // being written: tried again
        const std::string text((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        ini_time = when;
        std::string notes;
        const Ini::Values v = Ini::Parse(text, notes);
        auto& s = Learning::settings;
        s.chance = v.chance;
        s.when_knocked_out = v.knocked_out;
        s.support_skills = v.support;
        s.after_battle = v.after_battle;
        Beatdown::multiplier = v.bonus;
        Beatdown::lead = v.lead;
        Log(std::string(first ? "settings: " : "settings changed: ") + "chance " + std::to_string(v.chance) + "%, learn when knocked out " + std::to_string(v.knocked_out) +
            ", support skills " + std::to_string(v.support) + ", learn after battle " + std::to_string(v.after_battle) +
            ", Goblin Beatdown x" + std::to_string(v.bonus) + " from " + std::to_string(v.lead) + " points of HP ahead" + notes);
    }

    // ---- TEST ONLY: learn.txt (dev.txt must exist); checked once a second on its own thread ----
    void WatchTestFile()
    {
        while (!stop) {
            std::this_thread::sleep_for(std::chrono::seconds(1));
            const auto file = mod_dir / "learn.txt";
            std::error_code ec;
            if (!std::filesystem::exists(file, ec)) continue;
            std::ifstream in(file);
            std::string want;
            std::getline(in, want);
            in.close();
            want = Trim(want);
            int index = -1;
            for (size_t i = 0; i < std::size(Skills); ++i)
                if (Learning::Narrow(Skills[i].row) == want || want == Skills[i].name) index = int(i);
            std::filesystem::remove(mod_dir / "learn.done", ec);
            std::filesystem::rename(file, mod_dir / "learn.done", ec);
            Log("TEST learn.txt: " + want + (index < 0 ? " (unknown skill)" : " queued"));
            if (index >= 0) Learning::RequestTest(index);
        }
    }

    class Mod : public RC::CppUserModBase
    {
    public:
        Mod()
        {
            ModName = STR("OGEnemySkill");
            ModVersion = STR("1.0.1");
            ModAuthors = STR("CaitGPT");
            ModDescription = STR("OG Enemy Skill: the Enemy Skill Materia learns by being hit, as in the original");
            wchar_t path[MAX_PATH]{};
            HMODULE self{};
            GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                               reinterpret_cast<LPCWSTR>(&Log), &self);
            GetModuleFileNameW(self, path, MAX_PATH);
            mod_dir = std::filesystem::path(path).parent_path().parent_path();   // ...\OGEnemySkill\dlls\main.dll
            std::thread(LogWriter).detach();
        }
        ~Mod() override
        {
            stop = true;
            {
                std::lock_guard guard(log_mutex);
                log_stop = true;
            }
            log_wake.notify_one();
        }

        void on_unreal_init() override
        {
            Log(std::string("start: OG Enemy Skill ") + Version);
            const std::string why = Sites::Check();
            Log("functions: " + Sites::Build() + (why.empty() ? "" : " - " + why));
            if (!why.empty()) return;
            LoadSettings(true);
            std::thread([] {
                while (!stop) {
                    std::this_thread::sleep_for(std::chrono::seconds(2));
                    LoadSettings(false);
                }
            }).detach();
            Learning::every_frame = Additions::Tick;
            Doom::Start();
            Learning::Start(Log);
            Additions::Start(Log, mod_dir);
            // Find the game's functions now, while it starts: each lookup costs up to 50 ms, too much in a fight. Tried again when
            // first needed if something isn't there yet.
            if (Learning::Resolve(true)) Doom::Resolve(true);
            std::error_code ec;
            Beatdown::verbose = std::filesystem::exists(mod_dir / "dev.txt", ec);
            Learning::verbose = Beatdown::verbose;
            Beatdown::Start(Log);
            if (Beatdown::verbose) {
                Log("TEST ONLY: dev.txt present, learn.txt is read");
                std::thread(WatchTestFile).detach();
            }
        }
    };
}

#define MOD_EXPORT __declspec(dllexport)
extern "C"
{
    MOD_EXPORT RC::CppUserModBase* start_mod() { return new OGEnemySkill::Mod(); }
    MOD_EXPORT void uninstall_mod(RC::CppUserModBase* mod) { delete mod; }
}
