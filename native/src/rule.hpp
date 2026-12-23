// OG Enemy Skill: Goblin Beatdown's rule without UE4SS, so native/test/rule_test.cpp can run it. beatdown.hpp explains it.
#pragma once
#include <Windows.h>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <mutex>
#include <string>

namespace OGEnemySkill::Beatdown
{
    constexpr int32_t Marker = 1906008;   // HitBonusParameter of our damage rows (data/og-enemy-skill.json): the skill's UniqueId
    inline std::atomic<int> multiplier = 8;   // setting GoblinBeatdownBonus; 1 turns the rule off
    inline std::atomic<int> lead = 40;        // setting GoblinBeatdownLead: how many percentage points of HP ahead; 0: any lead
    inline bool verbose = false;          // dev.txt: log every punch
    inline std::function<void(const std::string&)> log;

    // ---- Read from the game's code ----
    inline uint32_t power_at = 0, marker_at = 0, hp_at = 0, hp_max_at = 0;
    inline uintptr_t battle_of = 0;       // the battle object of a character (null when it has none)
    inline bool ready = false;

    inline bool Match(const uint8_t* p, const int* want, size_t n)
    {
        for (size_t i = 0; i < n; ++i) if (want[i] >= 0 && p[i] != want[i]) return false;
        return true;
    }
    template <size_t N> inline const uint8_t* FindIn(const uint8_t* p, size_t size, const int (&want)[N])
    {
        for (size_t i = 0; i + N <= size; ++i) if (Match(p + i, want, N)) return p + i;
        return nullptr;
    }
    inline uint32_t U32(const uint8_t* p) { uint32_t v; std::memcpy(&v, p, 4); return v; }
    // mov rax,[rcx+8]; test rax,rax; je; mov ebx,[rax+disp32]; mov [rsi],ebx
    inline uint32_t FieldOf(const uint8_t* native)
    {
        static constexpr int want[] = {0x48, 0x8B, 0x41, 0x08, 0x48, 0x85, 0xC0, 0x74, -1, 0x8B, 0x98, -1, -1, -1, -1, 0x89, 0x1E};
        __try { const uint8_t* p = FindIn(native, 0xC0, want); return p ? U32(p + 11) : 0; } __except (1) { return 0; }
    }
    // call BattleOf; test rax,rax; je; lea rdi,[rax+10h]; mov rax,[rdi]; mov rcx,rdi; call [rax+max]; ... call [rax+now]
    inline bool HpCalls(const uint8_t* native)
    {
        static constexpr int first[] = {0xE8, -1, -1, -1, -1, 0x48, 0x85, 0xC0, 0x74, -1, 0x48, 0x8D, 0x78, 0x10, 0x48, 0x8B, 0x07, 0x48, 0x8B, 0xCF, 0xFF, 0x90, -1, -1, -1, -1};
        static constexpr int second[] = {0x48, 0x8B, 0x07, 0x48, 0x8B, 0xCF, 0xFF, 0x90, -1, -1, -1, -1};
        __try {
            const uint8_t* a = FindIn(native, 0x120, first);
            if (!a) return false;
            const uint8_t* b = FindIn(a + sizeof(first) / sizeof(int), 0x40, second);
            if (!b) return false;
            battle_of = uintptr_t(a + 5) + int32_t(U32(a + 1));
            hp_max_at = U32(a + 22);
            hp_at = U32(b + 8);
            return hp_max_at < 0x1000 && hp_at < 0x1000 && hp_at != hp_max_at;
        } __except (1) { return false; }
    }
    inline std::once_flag resolved;
    inline void (*resolve)() = nullptr;   // beatdown.hpp: finds the reflected functions the offsets are read from

    // ---- The damage formula ----
    using FormulaFn = void(__fastcall*)(void*, uint8_t*, void*, void*, void*, void*, void*);
    inline FormulaFn formula = nullptr;
    inline std::recursive_mutex punch;    // held for our rows only, so two threads can't both raise and restore Power
    inline int depth = 0;

    struct Hp { int32_t now = 0, max = 0; };
    inline bool HpOf(void* chara, Hp* out)
    {
        __try {
            if (!chara) return false;
            auto* battle = reinterpret_cast<uint8_t*(__fastcall*)(void*)>(battle_of)(chara);
            if (!battle) return false;
            void* status = battle + 0x10;
            auto* table = *reinterpret_cast<uint8_t**>(status);
            using Get = int32_t(__fastcall*)(void*);
            out->max = (*reinterpret_cast<Get*>(table + hp_max_at))(status);
            out->now = (*reinterpret_cast<Get*>(table + hp_at))(status);
            return out->max > 0;
        } __except (1) { return false; }
    }
    inline bool Ours(const uint8_t* accessor, uint8_t** row)
    {
        __try {
            *row = accessor ? *reinterpret_cast<uint8_t* const*>(accessor + 8) : nullptr;
            return *row && *reinterpret_cast<const int32_t*>(*row + marker_at) == Marker;
        } __except (1) { return false; }
    }
    inline bool SetPower(uint8_t* row, int32_t value, int32_t* before)
    {
        __try {
            auto* p = reinterpret_cast<int32_t*>(row + power_at);
            if (before) *before = *p;
            *p = value ? value : *p;
            return true;
        } __except (1) { return false; }
    }
    // The upper hand: at least `lead` percentage points of HP ahead of the target (40: 100% against 60% or less, 70% against
    // 30% or less). Compared exactly, not in rounded percents: whole numbers, which a double holds for any HP in the game.
    inline bool Ahead(const Hp& a, const Hp& b)
    {
        const double by = double(a.now) * b.max - double(b.now) * a.max;
        return by > 0 && by * 100 >= double(lead) * a.max * b.max;
    }

    inline void Punch(void* result, uint8_t* accessor, uint8_t* row, void* attacker, void* target, void* a5, void* a6, void* a7)
    {
        std::lock_guard guard(punch);
        const int times = multiplier;                               // one value for the whole hit; the settings can change
        Hp a, b;
        const bool known = HpOf(attacker, &a) && HpOf(target, &b);
        int32_t base = 0;
        const bool raise = known && !depth && times > 1 && Ahead(a, b) && SetPower(row, 0, &base) && base > 0 &&
                           SetPower(row, base * times, nullptr);
        ++depth;
        formula(result, accessor, attacker, target, a5, a6, a7);
        --depth;
        if (raise) SetPower(row, base, nullptr);
        if (verbose && log) {
            float damage = 0;
            std::memcpy(&damage, static_cast<uint8_t*>(result) + 0x38, 4);
            char line[200];
            std::snprintf(line, sizeof(line), "Goblin Beatdown: attacker %d/%d, target %d/%d%s: x%d, damage %.0f", a.now, a.max, b.now, b.max,
                          known ? "" : " (HP unknown)", raise ? times : 1, damage);
            log(line);
        }
    }
    inline void __fastcall OnFormula(void* result, uint8_t* accessor, void* attacker, void* target, void* a5, void* a6, void* a7)
    {
        std::call_once(resolved, resolve);
        uint8_t* row = nullptr;
        if (ready && Ours(accessor, &row)) Punch(result, accessor, row, attacker, target, a5, a6, a7);
        else formula(result, accessor, attacker, target, a5, a6, a7);
    }
}
