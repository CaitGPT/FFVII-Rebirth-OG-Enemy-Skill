// OG Enemy Skill: Goblin Beatdown's rule. The punch does eight times the damage while the character who throws it is at
// least 40 percentage points of HP ahead of the target: the target is on the ropes and this finishes it (the owner's
// design, 2026-12-21; in 1997 Goblin Punch did eight times the damage to a target of the same level, which in Rebirth
// would nearly always hold: Hard and Dynamic set enemy levels).
//
// 1. The game works out every hit in one function, DamageFormula(result, accessor, attacker, target, ...), where the
//    accessor's second field is the hit's BattleDamageSource row. For our rows only (marked by HitBonusParameter =
//    Marker, which the game ignores while HitBonusType is 0, and no vanilla row does that), a detour compares the two
//    characters' HP and, when the attacker is that far ahead, multiplies the row's Power for the length of that one call.
//    So the game's own formula does the rest: defence, stagger, criticals, and its limit of 9,999 (99,999 for a
//    character who can break the limit). Every other hit costs one pointer read and one compare.
// 2. The skill's help line is ours. Every text the game shows by key comes from one lookup, TextLookup(table, key, language),
//    which returns the table's entry (it starts with the text); a detour answers HelpKey with an entry of ours. No text
//    table is replaced. English and Japanese have our own line; other languages show the game's own "Finish off an enemy."
//    in their language, and so does every language when the rule is off or the settings change the 8 or the 40.
// The offsets of the row's fields and the HP calls are read from the game's own code: the functions behind the reflected
// GetPower, GetHitBonusParameter and GetHPPercent. If anything isn't as expected, the rule stays off and the log says so.
#pragma once

#include <Windows.h>
#include <Mod/CppUserModBase.hpp>
#include <Unreal/UObjectGlobals.hpp>
#include <Unreal/UFunction.hpp>

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <functional>
#include <iterator>
#include <string>

#include "detour.hpp"
#include "rule.hpp"
#include "sites.hpp"

namespace OGEnemySkill::Beatdown
{
    using namespace RC::Unreal;

    inline const uint8_t* Native(const wchar_t* path)
    {
        auto* f = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, path);
        return f ? reinterpret_cast<const uint8_t*>(f->GetFuncPtr()) : nullptr;
    }
    inline void Resolve()
    {
        const uint8_t* power = Native(STR("/Script/EndDataObject.EndDataObjectBattleDamageSourceBlueprint:GetPower"));
        const uint8_t* bonus = Native(STR("/Script/EndDataObject.EndDataObjectBattleDamageSourceBlueprint:GetHitBonusParameter"));
        const uint8_t* hp = Native(STR("/Script/EndGame.EndBattleAPI:GetHPPercent"));
        if (power) power_at = FieldOf(power);
        if (bonus) marker_at = FieldOf(bonus);
        const bool calls = hp && HpCalls(hp);
        ready = power_at > 0 && power_at < 0x1000 && marker_at > 0 && marker_at < 0x1000 && power_at != marker_at && calls;
        if (log) {
            char line[200];
            std::snprintf(line, sizeof(line), "Goblin Beatdown rule %s: Power +0x%x, marker +0x%x, HP +0x%x of +0x%x, natives %d%d%d, x%d from %d points ahead",
                          ready ? "on" : "OFF", power_at, marker_at, hp_at, hp_max_at, power != nullptr, bonus != nullptr, hp != nullptr, multiplier.load(), lead.load());
            log(line);
        }
    }

    // ---- The help lines ----
    struct Text { const wchar_t* data; int32_t num, max; };   // FString as the game passes it (num counts the ending 0)
    template <size_t N> constexpr Text Key(const wchar_t (&s)[N]) { return {s, int32_t(N), int32_t(N)}; }
    constexpr wchar_t VanillaKey[] = L"$menu_WeaponAbility_Learning_W_CLR_0002";   // "Finish off an enemy.": tells the language
    constexpr const wchar_t* Languages[] = {L"Finish off an enemy.", L"\u6575\u306B\u30C8\u30C9\u30E1\u3092\u3055\u3059\u3002"};
    // In a language we have no words for, the game's own nearest text is shown.
    struct Help { Text key, nearest; const wchar_t* ours[std::size(Languages)]; };
    constexpr Help Helps[] = {   // the Japanese lines await native review
        {Key(L"$OGEnemySkill_GoblinBeatdown_help"), Key(L"$menu_WeaponAbility_Learning_W_CLR_0002"),
         {L"Strike an enemy. Deal additional damage when you have them on the ropes.",
          // Strikes an enemy. When you have the enemy cornered, deals additional damage.
          L"\u6575\u3092\u6BB4\u308A\u3064\u3051\u307E\u3059\u3002\u6575\u3092\u8FFD\u3044\u8A70\u3081\u3066\u3044\u308B\u3068\u304D\u3001\u8FFD\u52A0\u30C0\u30E1\u30FC\u30B8\u3092\u4E0E\u3048\u307E\u3059\u3002"}},
        {Key(L"$OGEnemySkill_Doom_help"), Key(L"$status_icon_name_028"),
         {L"Consume all ATB charges to inflict Doom on an enemy, slaying it when the countdown ends. Foes that resist death take damage instead, based on the ATB spent.",
          // Consumes all ATB, dooms an enemy and fells it after the countdown. A foe that resists instant death takes damage according to the amount consumed.
          L"\uFF21\uFF34\uFF22\u3092\u5168\u6D88\u8CBB\u3057\u3001\u6575\u306B\u6B7B\u306E\u5BA3\u544A\u3092\u4E0E\u3048\u3001\u30AB\u30A6\u30F3\u30C8\u30C0\u30A6\u30F3\u5F8C\u306B\u5012\u3057\u307E\u3059\u3002\u5373\u6B7B\u304C\u52B9\u304B\u306A\u3044\u6575\u306B\u306F\u6D88\u8CBB\u91CF\u306B\u5FDC\u3058\u305F\u30C0\u30E1\u30FC\u30B8\u3092\u4E0E\u3048\u307E\u3059\u3002"}},
        {Key(L"$OGEnemySkill_Roulette_help"), Key(L"$bt_2Faced_RouletteChance"),
         {L"Take a gamble. A smile heals and enhances all allies, while a scowl blasts and enfeebles enemies. Costs 2 ATB.",
          // Leaves it to fate. A smile heals and strengthens the whole party; a scowl blasts and weakens enemies. Uses 2 ATB.
          L"\u904B\u3092\u5929\u306B\u4EFB\u305B\u307E\u3059\u3002\u7B11\u9854\u306A\u3089\u5473\u65B9\u5168\u54E1\u3092\u56DE\u5FA9\uFF0B\u5F37\u5316\u3001\u6012\u308A\u9854\u306A\u3089\u6575\u306B\u7BC4\u56F2\u30C0\u30E1\u30FC\u30B8\uFF0B\u5F31\u4F53\u5316\u3002\uFF21\uFF34\uFF22\uFF12\u6D88\u8CBB\u3002"}},
        {Key(L"$OGEnemySkill_FrogTune_help"), Key(L"$bt_TouchMe_FrogSing"),
         {L"Perform a croaky lullaby that puts enemies around the target to sleep.",
          // Sings a song that puts the target and enemies around it to sleep.
          L"\u5BFE\u8C61\u3068\u305D\u306E\u5468\u56F2\u306E\u6575\u3092\u7720\u3089\u305B\u308B\u6B4C\u3092\u3046\u305F\u3044\u307E\u3059\u3002"}},
        {Key(L"$OGEnemySkill_Beta_help"), Key(L"$bt_MidgarZolom_Beta"),
         {L"After a long windup, engulf the target and nearby enemies in a devastating blaze. Costs 2 ATB.",
          // After a long charge, a powerful fire magic attack on the target and around it. Uses 2 ATB.
          L"\u9577\u3044\u6E9C\u3081\u306E\u5F8C\u3001\u5BFE\u8C61\u3068\u305D\u306E\u5468\u56F2\u306B\u708E\u5C5E\u6027\u306E\u5F37\u529B\u306A\u9B54\u6CD5\u653B\u6483\u3092\u653E\u3061\u307E\u3059\u3002\uFF21\uFF34\uFF22\uFF12\u6D88\u8CBB\u3002"}},
        {Key(L"$OGEnemySkill_Trine_help"), Key(L"$bt_MateriaKeeper_Trine"),
         {L"Trap the target and nearby enemies in lightning that strikes three times. Costs 2 ATB.",
          // Three lightning magic attacks on the target and around it. Uses 2 ATB.
          L"\u5BFE\u8C61\u3068\u305D\u306E\u5468\u56F2\u306B\u96F7\u5C5E\u6027\u306E\u9B54\u6CD5\u653B\u6483\u3092\uFF13\u56DE\u884C\u3044\u307E\u3059\u3002\uFF21\uFF34\uFF22\uFF12\u6D88\u8CBB\u3002"}},
        {Key(L"$OGEnemySkill_Saturation_help"), Key(L"$bt_Sweeper_ChargeAttackMatra"),
         {L"Launch a volley of eight homing missiles.",
          // Fires eight missiles that follow the target.
          L"\u5BFE\u8C61\u3092\u8FFD\u5C3E\u3059\u308B\u30DF\u30B5\u30A4\u30EB\u3092\uFF18\u767A\u767A\u5C04\u3057\u307E\u3059\u3002"}},
        {Key(L"$OGEnemySkill_Incinerate_help"), Key(L"$bt_Dragon_FireBreath"),
         {L"Breathe a stream of fire that burns every enemy in its path.",
          // Breathes fire: a fire magic attack on every enemy in front.
          L"\u708E\u3092\u5410\u304D\u3001\u524D\u65B9\u306E\u6575\u3059\u3079\u3066\u306B\u708E\u5C5E\u6027\u306E\u9B54\u6CD5\u653B\u6483\u3092\u884C\u3044\u307E\u3059\u3002"}},
    };
    constexpr wchar_t OurPrefix[] = L"$OGEnemySkill_";
    // A text table entry: the text, then the text's tags (an empty map, as the game sets one up). The readers copy it.
    struct Entry
    {
        Text text{};
        uint64_t tags[2]{}, bits[2]{}, more = 0;
        int32_t bit_num = 0, bit_max = 0x80, free_first = -1, free_num = 0;
        uint64_t hash[2]{};
        int32_t hash_num = 0, unused = 0;
    };
    static_assert(sizeof(Entry) == 0x60 && offsetof(Entry, bit_max) == 0x3C && offsetof(Entry, free_first) == 0x40 && offsetof(Entry, hash_num) == 0x58);
    using TextFn = const Entry*(__fastcall*)(void*, const Text*, const Text*);
    inline TextFn text_lookup = nullptr;
    inline bool formula_ours = false;     // the damage formula was taken over
    inline Entry OurEntry(const wchar_t* line) { Entry e; const auto n = int32_t(std::wcslen(line) + 1); e.text = {line, n, n}; return e; }
    inline const Entry* __fastcall OnText(void* table, const Text* key, const Text* language)
    {
        constexpr size_t prefix = std::size(OurPrefix) - 1;
        if (!key || key->num <= int32_t(prefix) || !key->data || std::wmemcmp(key->data, OurPrefix, prefix) != 0) return text_lookup(table, key, language);
        for (size_t h = 0; h < std::size(Helps); ++h) {
            if (key->num != Helps[h].key.num || std::wmemcmp(key->data, Helps[h].key.data, size_t(key->num)) != 0) continue;
            const Text anchor = Key(VanillaKey);
            const Entry* line = text_lookup(table, &anchor, language);
            static std::atomic<int> asked{0};
            if (verbose && log && asked < 6 && ++asked <= 6) log("help line " + std::to_string(h) + (line ? " asked for" : " asked for, no vanilla line"));
            // Goblin Beatdown's line only while it is true: the damage formula is ours, its offsets were read, and the bonus is on.
            if (h == 0) {
                if (!formula_ours || multiplier <= 1) return line;
                std::call_once(resolved, resolve);
                if (!ready) return line;
            }
            static const auto entries = [] {
                std::array<std::array<Entry, std::size(Languages)>, std::size(Helps)> e;
                for (size_t i = 0; i < std::size(Helps); ++i)
                    for (size_t k = 0; k < std::size(Languages); ++k) e[i][k] = OurEntry(Helps[i].ours[k]);
                return e;
            }();
            if (line && line->text.data)
                for (size_t k = 0; k < std::size(Languages); ++k)
                    if (std::wcscmp(line->text.data, Languages[k]) == 0) return &entries[h][k];
            return text_lookup(table, &Helps[h].nearest, language);
        }
        return text_lookup(table, key, language);
    }

    inline void Start(std::function<void(const std::string&)> l)
    {
        log = std::move(l);
        resolve = Resolve;
        int count = 0;
        const uintptr_t f = Sites::Find(Sites::DamageFormulaPattern, &count);
        int count_text = 0;
        const uintptr_t t = Sites::Find(Sites::TextLookupPattern, &count_text);
        // The rule changes the damage, so it needs the text that says so, and the other way round.
        if (!f || !t) {
            if (log) log("Goblin Beatdown rule OFF: damage formula matched " + std::to_string(count) + ", text lookup " + std::to_string(count_text));
            return;
        }
        text_lookup = reinterpret_cast<TextFn>(Detour::Prepare(Sites::base + t, Sites::TextLookupSteal));
        formula = reinterpret_cast<FormulaFn>(Detour::Prepare(Sites::base + f, Sites::DamageFormulaSteal));
        const bool a = text_lookup && Detour::Commit(Sites::base + t, reinterpret_cast<const void*>(&OnText), Sites::TextLookupSteal);
        const bool b = formula && a && Detour::Commit(Sites::base + f, reinterpret_cast<const void*>(&OnFormula), Sites::DamageFormulaSteal);
        formula_ours = b;
        char line[160];
        std::snprintf(line, sizeof(line), "Goblin Beatdown: damage formula +0x%llx %s, text lookup +0x%llx %s", (unsigned long long)f, b ? "taken over" : "NOT taken over",
                      (unsigned long long)t, a ? "taken over" : "NOT taken over");
        if (log) log(line);
        // The three lookups cost the game thread up to 50 ms each, so they are done now, while the game starts. If its functions
        // aren't there yet, the first hit or help line does it, as before.
        if (b && Native(STR("/Script/EndGame.EndBattleAPI:GetHPPercent"))) std::call_once(resolved, resolve);
    }
}
