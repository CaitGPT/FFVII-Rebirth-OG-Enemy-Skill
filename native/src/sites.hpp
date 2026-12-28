// OG Enemy Skill: the game functions it calls, found by a byte pattern that matches exactly once in the EXE file
// (rb::FindCode, so another mod's changes in memory don't matter). No address table: displacements that differ between builds are ?? in the
// patterns. If one of the first three matches nowhere or more than once, nothing is called and the mod stays off, naming the
// pattern in OGEnemySkill.log. tools/check_patterns.py checks the patterns offline (Epic and Steam 1.005: one match each).
//
// What the routines do (static RE of ff7rebirth_.exe 1.005, 2026-12-20; docs/HOW-IT-WORKS.md):
// - LearnEnemySkill(FName skill) is the only caller of the game's learn routine, and the game calls it only from its
//   reward code, for reward items that are LearningSkill rows: that is how Biological Intel gives its skills. It looks
//   the skill up in BattleAbility, returns false when the row is missing or the skill is already learned, otherwise
//   writes the skill's UniqueId into the first free place of the learned list, fires the game's own notification,
//   updates the menus' new-item marks and rebuilds the list the Materia's command menu shows, and returns true.
// - SkillUnlearned(FName* skill) is the game's own check, used by its menus: false when the skill is in the learned
//   list, true otherwise (also when the row is missing). It reads the list's offset in the save block from its own
//   code (lea rdx,[rax+disp32]), which the mod reads too, for its log.
// - SaveData() returns the resident save block, or null while no save is loaded (Mastering Materia and Materia Loadouts
//   use the same function).
#pragma once

#include <rb.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

namespace OGEnemySkill::Sites
{
    enum SiteIndex { SaveData, LearnEnemySkill, SkillUnlearned, RegisterTables, DamageFormula, TextLookup };
    // The last three are taken over (rb::Hook). Without them only a part of the mod is off:
    // - RegisterTables(slot, id, level) adds the tables a level brings to the game's lists (additions.hpp). Its twin, which takes
    //   them out again, differs in the length of the first jump.
    // - DamageFormula(result, row accessor, attacker, target, ...): what one hit does, as a float at result + 0x38 (beatdown.hpp).
    // - TextLookup(table, FString* key, FString* language): the text table's entry behind a key (null when there is none), its
    //   FString first (beatdown.hpp). Every reader ends here: the text widgets through the table's own virtual functions, and the two
    //   functions the rest of the game calls (one copies the entry, one only the string; 245 and 735 callers in 1.005).
    //   Taking over either of those two left the battle menu's help bar blank: the widget calls neither.
    inline rb::Site sites[] = {
        {"SaveData", "33 C9 48 39 0D ?? ?? ?? ?? 74 13 83 3D ?? ?? ?? ?? 0E 48 8D 05 ?? ?? ?? ?? 48 0F 45 C1 C3 33 C0 C3"},
        {"LearnEnemySkill", "48 89 4C 24 08 B8 28 00 00 00 E8 ?? ?? ?? ?? 48 2B E0 E8 ?? ?? ?? ?? 48 8D 54 24 30 48 8B C8 E8 ?? ?? ?? ?? 3C 02 74 04"},
        {"SkillUnlearned", "B8 48 00 00 00 E8 ?? ?? ?? ?? 48 2B E0 48 8B 12 48 8D 4C 24 20 E8 ?? ?? ?? ?? 48 8B 44 24 28 48 85 C0 74 3B 44 8B 80 78 01 00 00 E8 ?? ?? ?? ?? 48 85 C0 74 2A 33 C9 48 8D 90 ?? ?? ?? ?? 8D 41 01 44 39 02 74 0D 03 C8 48 83 C2 04 83 F9 64 7C F0"},
        {"RegisterTables", "4D 85 C0 0F 84 CE 04 00 00 48 89 54 24 10 88 4C 24 08 55 53 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 E1 B8 D8 00 00 00"},
        {"DamageFormula", "48 89 5C 24 08 4C 89 4C 24 20 4C 89 44 24 18 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 A0 B8 60 01 00 00"},
        {"TextLookup", "48 89 5C 24 10 48 89 4C 24 08 55 56 57 41 54 41 55 41 56 41 57 48 8B EC B8 70 00 00 00 E8 ?? ?? ?? ?? 48 2B E0 8B 41 64"},
    };
    constexpr int Needed = 3;             // without these the mod stays off
    constexpr size_t ListDispAt = 0x3A;   // SkillUnlearned + 0x37: 48 8D 90 <disp32> (lea rdx,[rax+disp32])

    inline bool ready = false;
    inline uint32_t list_offset = 0;      // the learned list's offset in the save block, from the game's code

    template <class F> F At(SiteIndex i) { return reinterpret_cast<F>(sites[i].at); }

    // In the mod's search. False when the mod has to stay off; the log says why.
    inline bool Find()
    {
        rb::FindCode(sites);
        for (int i = 0; i < Needed; ++i) if (!sites[i].at) return false;
        // The list must lie inside the resident block, below the Materia records (0x4471C in 1.005).
        if (!rb::FileBytes(sites[SkillUnlearned].at + ListDispAt, &list_offset, 4) || list_offset < 0x1000 || list_offset > 0xBF000) {
            rb::Log("the learned list's offset could not be read from the game's code");
            return false;
        }
        std::string where;
        const auto exe = reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr));
        char line[64];
        for (const rb::Site& s : sites) {
            std::snprintf(line, sizeof(line), "%s +0x%llx, ", s.name, (unsigned long long)(s.at ? s.at - exe : 0));
            where += line;
        }
        rb::Log("functions: %slearned list +0x%x", where.c_str(), list_offset);
        return ready = true;
    }

    using SaveDataFn = uint8_t*(__fastcall*)();
    using LearnFn = uint8_t(__fastcall*)(uint64_t skill);   // FName passed by value (8 bytes in rcx)
    using UnlearnedFn = uint8_t(__fastcall*)(void* unused, const uint64_t* skill);

    inline uint8_t* Save()
    {
        if (!ready) return nullptr;
        __try { return At<SaveDataFn>(SaveData)(); } __except (1) { return nullptr; }
    }
    // Game thread only. 1 when the game learned the skill now, 0 when it didn't (already learned or unknown row),
    // -1 when the call faulted.
    inline int Learn(uint64_t skill)
    {
        if (!ready) return -1;
        __try { return At<LearnFn>(LearnEnemySkill)(skill) ? 1 : 0; } __except (1) { return -1; }
    }
    // 1 when the skill isn't learned yet, 0 when it is, -1 when the call faulted.
    inline int Unlearned(uint64_t skill)
    {
        if (!ready) return -1;
        __try { return At<UnlearnedFn>(SkillUnlearned)(nullptr, &skill) ? 1 : 0; } __except (1) { return -1; }
    }
}
