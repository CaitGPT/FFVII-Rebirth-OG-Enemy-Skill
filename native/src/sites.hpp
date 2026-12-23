// OG Enemy Skill: the game functions it calls, found in the running game by a byte pattern that matches exactly once in
// .text (Mastering Materia's approach). No address table: displacements that differ between builds are ?? in the
// patterns. If any pattern matches nowhere or more than once, nothing is called and the mod stays off, naming the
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

#include <Windows.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

#include "scan.hpp"

namespace OGEnemySkill::Sites
{
    struct Site { const char* name; const char* pattern; };

    constexpr Site Patterns[] = {
        {"SaveData", "33 C9 48 39 0D ?? ?? ?? ?? 74 13 83 3D ?? ?? ?? ?? 0E 48 8D 05 ?? ?? ?? ?? 48 0F 45 C1 C3 33 C0 C3"},
        {"LearnEnemySkill", "48 89 4C 24 08 B8 28 00 00 00 E8 ?? ?? ?? ?? 48 2B E0 E8 ?? ?? ?? ?? 48 8D 54 24 30 48 8B C8 E8 ?? ?? ?? ?? 3C 02 74 04"},
        {"SkillUnlearned", "B8 48 00 00 00 E8 ?? ?? ?? ?? 48 2B E0 48 8B 12 48 8D 4C 24 20 E8 ?? ?? ?? ?? 48 8B 44 24 28 48 85 C0 74 3B 44 8B 80 78 01 00 00 E8 ?? ?? ?? ?? 48 85 C0 74 2A 33 C9 48 8D 90 ?? ?? ?? ?? 8D 41 01 44 39 02 74 0D 03 C8 48 83 C2 04 83 F9 64 7C F0"},
    };
    constexpr size_t SiteCount = std::size(Patterns);

    // For Goblin Beatdown's rule (beatdown.hpp): without them only the rule is off. Each starts with whole instructions
    // that work anywhere (the "steal" count), which the detour moves.
    // - DamageFormula(result, row accessor, attacker, target, ...): what one hit does, as a float at result + 0x38.
    // - TextLookup(table, FString* key, FString* language): the text table's entry behind a key (null when there is none), its
    //   FString first. Every reader ends here: the text widgets through the table's own virtual functions, and the two
    //   functions the rest of the game calls (one copies the entry, one only the string; 245 and 735 callers in 1.005).
    //   Taking over either of those two left the battle menu's help bar blank: the widget calls neither.
    constexpr const char* DamageFormulaPattern = "48 89 5C 24 08 4C 89 4C 24 20 4C 89 44 24 18 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 A0 B8 60 01 00 00";
    constexpr const char* TextLookupPattern = "48 89 5C 24 10 48 89 4C 24 08 55 56 57 41 54 41 55 41 56 41 57 48 8B EC B8 70 00 00 00 E8 ?? ?? ?? ?? 48 2B E0 8B 41 64";
    constexpr size_t DamageFormulaSteal = 5, TextLookupSteal = 5;
    // For our rows (additions.hpp): RegisterTables(slot, id, level) adds the tables a level brings to the game's lists. It starts with a test and a jump
    // when there is no level; the detour starts at the first instruction after those (+9), where the arguments are still in place. Its twin, which takes
    // them out again, differs in that jump's length.
    constexpr const char* RegisterTablesPattern = "4D 85 C0 0F 84 CE 04 00 00 48 89 54 24 10 88 4C 24 08 55 53 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 E1 B8 D8 00 00 00";
    constexpr size_t RegisterTablesAt = 9, RegisterTablesSteal = 5;
    enum SiteIndex { SaveData, LearnEnemySkill, SkillUnlearned };
    constexpr size_t ListDispAt = 0x3A;   // SkillUnlearned + 0x37: 48 8D 90 <disp32> (lea rdx,[rax+disp32])

    inline uintptr_t base = 0;
    inline uintptr_t found[SiteCount]{};
    inline bool ready = false;
    inline std::string build = "unchecked";
    inline uint32_t list_offset = 0;   // the learned list's offset in the save block, from the game's code

    template <class F> F At(SiteIndex i) { return reinterpret_cast<F>(base + found[i]); }

    inline uintptr_t Find(const char* pattern, int* count)
    {
        __try { return Scan::UniqueInText(base, pattern, count); } __except (1) { *count = -1; return 0; }
    }
    inline bool ReadDisp(uintptr_t at, uint32_t* out)
    {
        __try { std::memcpy(out, reinterpret_cast<const void*>(at), 4); return true; } __except (1) { return false; }
    }
    // Empty when every pattern matched once; otherwise why the mod stays off. `build` lists the addresses found.
    inline std::string Check()
    {
        base = reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr));
        std::string where, why;
        for (size_t i = 0; i < SiteCount; ++i) {
            int count = 0;
            const uintptr_t rva = Find(Patterns[i].pattern, &count);
            found[i] = rva;
            char line[96];
            std::snprintf(line, sizeof(line), "%s%s +0x%llx", where.empty() ? "" : ", ", Patterns[i].name, (unsigned long long)rva);
            where += line;
            if (!rva && why.empty())
                why = std::string(Patterns[i].name) + (count > 1 ? " matched more than once" : count < 0 ? " could not be scanned" : " was not found") +
                      " in this game build; OG Enemy Skill stays off";
        }
        if (why.empty()) {
            uint32_t disp = 0;
            // The list must lie inside the resident block, below the Materia records (0x4471C in 1.005).
            if (!ReadDisp(base + found[SkillUnlearned] + ListDispAt, &disp) || disp < 0x1000 || disp > 0xBF000)
                why = "the learned list's offset could not be read from the game's code; OG Enemy Skill stays off";
            else
                list_offset = disp;
            char line[48];
            std::snprintf(line, sizeof(line), ", learned list +0x%x", list_offset);
            where += line;
        }
        ready = why.empty();
        build = where;
        return why;
    }
    inline const std::string& Build() { return build; }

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
