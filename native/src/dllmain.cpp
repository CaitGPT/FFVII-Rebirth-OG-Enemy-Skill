// OG Enemy Skill: the Enemy Skill Materia learns by being hit, as in the 1997 original (CaitGPT/FFVII-Modding#906).
//
// A mod for FINAL FANTASY VII REBIRTH 1.005 (Epic or Steam) on the Rebirth mod base (rb.h); no UE4SS. When an enemy hits a party member
// who has Enemy Skill equipped with an ability that matches an Enemy Skill (skills.hpp), the game's own learn routine
// learns it: the routine Biological Intel's rewards use, which writes the game's own list of learned skills (learn.hpp).
// The mod writes no save data itself. Every game function it calls is found by a byte pattern that must match exactly
// once (sites.hpp); otherwise the mod stays off and says why in OGEnemySkill.log.
//
// Everything is in End\Mods\OGEnemySkill: the DLL, rows.bin, OGEnemySkill.log and the settings, OGEnemySkill.ini, which reLink's menu edits too. A
// background thread reads the settings again when they change; without the file the defaults hold.
//
// TEST ONLY (dev.txt beside the mod): a file learn.txt naming a skill row (M_CMD_003_atk003_01) or its name
// (Self-Destruct) makes the mod learn it through the game's routine in the next frame, so a game test can
// check the routine and the list without finding the enemy first. Never in a release.
#include <rb.h>

#include <chrono>
#include <filesystem>
#include <fstream>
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
    constexpr const char* Version = "1.2.0";
    using Learning::Log;
    std::filesystem::path Beside(const wchar_t* file) { return std::filesystem::path(rb::ModFolder()) / file; }

    // One thread at a time: first the mod's search, then Watch
    void LoadSettings()
    {
        static std::filesystem::file_time_type seen{};
        static bool first = true;
        std::error_code ec;
        const auto path = Beside(L"OGEnemySkill.ini");
        const auto when = std::filesystem::last_write_time(path, ec);
        if (ec && first) Log("settings: no OGEnemySkill.ini; using the defaults");
        if (ec || (!first && when == seen)) { first = false; return; }
        std::ifstream f(path);
        if (!f) return;                                         // being written: tried again
        const std::string text((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        seen = when;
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
        first = false;
    }

    // ---- TEST ONLY: learn.txt ----
    void LoadTestFile()
    {
        const auto file = Beside(L"learn.txt");
        std::error_code ec;
        if (!std::filesystem::exists(file, ec)) return;
        std::string want;
        { std::ifstream in(file); std::getline(in, want); }
        while (!want.empty() && std::isspace(static_cast<unsigned char>(want.back()))) want.pop_back();
        std::filesystem::rename(file, Beside(L"learn.done"), ec);
        int index = -1;
        for (size_t i = 0; i < std::size(Skills); ++i)
            if (rb::Utf8(Skills[i].row) == want || want == Skills[i].name) index = int(i);
        Log("TEST learn.txt: " + want + (index < 0 ? " (unknown skill)" : " queued"));
        if (index >= 0) rb::NextFrame([index] { Learning::ServeTest(index); });
    }
    void Watch()
    {
        for (int n = 1;; ++n) try {
            std::this_thread::sleep_for(std::chrono::seconds(1));
            if (Learning::verbose) LoadTestFile();
            if (n % 2 == 0) LoadSettings();
        } catch (...) {}
    }

    bool Search()
    {
        if (!Sites::Find()) return false;
        LoadSettings();
        std::error_code ec;
        Learning::verbose = Beatdown::verbose = std::filesystem::exists(Beside(L"dev.txt"), ec);
        Additions::ReadRows();
        Beatdown::Resolve(reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr)));
        return true;
    }
    bool Ready()
    {
        if (!Learning::Start()) return false;
        Doom::Start();
        Additions::Start();
        Beatdown::Start();
        rb::HookEvery("OnTakeDamage",
            [](rb::Event& e) {
                Learning::Names n;
                if (Learning::Read(e, &n) && !Doom::OnHit(n)) Learning::OnHit(e, n);
            },
            [](rb::Event&) { Doom::Serve(); Learning::Serve(); });
        if (Learning::verbose) Log("TEST ONLY: dev.txt present, learn.txt is read");
        std::thread(Watch).detach();
        return true;
    }
    void Tick(float)
    {
        Doom::Serve();
        Learning::Tick();
        Additions::Tick();
    }
}

RB_START({
    .id = "OGEnemySkill", .name = "OG Enemy Skill", .version = OGEnemySkill::Version,
    .old_folders = {"OGEnemySkill"},
    .search = OGEnemySkill::Search,
    .ready = OGEnemySkill::Ready,
    .tick = OGEnemySkill::Tick,
})
