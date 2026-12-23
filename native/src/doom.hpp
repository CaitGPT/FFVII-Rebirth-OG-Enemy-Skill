// OG Enemy Skill: Doom, 1997's Death Sentence, Gi Nattak's attack.
//
// The skill's hit marks the victim; then this gives it the Doom status, with the call the game has for scripts
// (EndBattleAPI.AddStatusChangeID). Its last-but-two argument passes over resistance, which is needed: the game's tables make nearly
// every enemy immune to Doom, because no player can cast it. The countdown, the icon and the ending are the game's own.
// Status rows of ours differ only in that ending. BSC_OGES_Doom is instant death. The enemies in bosses.hpp, which the game protects
// from that, get one heavy hit by the ATB bars the caster spent, after which this takes the status away: 1 bar, 9,999 less their
// resistance (BSC_OGES_DoomBoss); 2 bars, 9,999 (...Boss2); 3 bars, 99,999 (...Boss3). The game itself casts the version for the bars at
// hand, as it does for Barret's Maximum Fury, because the ability's name has _ATB in it; each version's hit has its own row.
// A victim that is counting already keeps the count it has, unless this cast ends in a stronger hit: that one starts anew.
#pragma once

#include <iterator>
#include <string>
#include <unordered_set>

#include "bosses.hpp"
#include "learn.hpp"

namespace OGEnemySkill::Doom
{
    using namespace Learning;
    struct Struck { uint64_t victim{}, causer{}; int bars{}; };   // bars 0: a count has ended
    inline std::deque<Struck> struck;                   // under Learning::mutex
    inline uint64_t hit_rows[3]{}, boss_ends[3]{}, mortal = 0, boss[3]{};   // by bars, from one
    inline int IndexOf(const uint64_t (&rows)[3], uint64_t row)
    {
        for (int i = 0; i < 3; ++i) if (row && rows[i] == row) return i;
        return -1;
    }
    inline std::unordered_set<uint64_t> bosses;
    inline UFunction *add_status = nullptr, *has_status = nullptr, *remove_status = nullptr, *override_of = nullptr, *chara_spec_of = nullptr;

    inline bool Resolve(bool quiet = false)
    {
        if (add_status && has_status && remove_status && override_of && chara_spec_of) return true;
        add_status = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/EndGame.EndBattleAPI:AddStatusChangeID"));
        has_status = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/EndGame.EndBattleAPI:HasStatusChangeID"));
        remove_status = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/EndGame.EndBattleAPI:RemoveStatusChangeID"));
        override_of = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/EndGame.EndBattleAPI:GetBattleCharaSpec_DataTableID"));
        chara_spec_of = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/EndGame.EndBattleAPI:GetCharaSpecName"));
        const bool ok = add_status && has_status && remove_status && override_of && chara_spec_of;
        if (log && (ok || !quiet)) log(std::string("Doom: game functions ") + (ok ? "found: " + Call(add_status).Shape() : "MISSING, the skill only hits"));
        return ok;
    }

    // From the hook, for every hit: true when it was ours.
    inline bool OnHit(uint64_t, uint64_t source, uint64_t victim, uint64_t causer)
    {
        const int bars = IndexOf(hit_rows, source) + 1;
        if (!bars && IndexOf(boss_ends, source) < 0) return false;
        std::lock_guard guard(mutex);
        if (struck.size() < 16) struck.push_back({victim, causer, bars});
        work = true;
        return true;
    }

    inline bool Has(UObject* chara, uint64_t status)
    {
        Call c(has_status);
        auto *who = c.At<UObject*>(L"Character");
        auto* id = c.At<uint64_t>(L"statusChangeID");
        auto* out = c.Return<bool>();
        if (!who || !id || !out) return false;
        *who = chara;
        *id = status;
        return c.Run(battle_api) && *out;
    }
    inline uint64_t NameFrom(UFunction* function, const wchar_t* parameter, UObject* chara)
    {
        Call c(function);
        auto* who = c.At<UObject*>(parameter);
        auto* out = c.Return<uint64_t>();
        if (!who || !out) return 0;
        *who = chara;
        return c.Run(battle_api) ? *out : 0;
    }
    // The row of battle data an enemy fights with. The game answers "None" here unless the fight gave the enemy another row than its
    // own; then the row has the name of its character data, which the game gives as CharaSpec_<name>.
    inline uint64_t SpecOf(UObject* chara)
    {
        static const uint64_t none = Raw(FName(STR("None"), FNAME_Add));
        if (const uint64_t given = NameFrom(override_of, L"InChara", chara); given && given != none) return given;
        const uint64_t own = NameFrom(chara_spec_of, L"Character", chara);
        const std::string name = NameText(own), prefix = "CharaSpec_";
        if (!name.starts_with(prefix)) return own;
        return Raw(FName(std::wstring(name.begin() + prefix.size(), name.end()).c_str(), FNAME_Add));
    }
    inline int Counting(UObject* chara)                 // which of the heavy hits is on its way: 0 to 2, or -1
    {
        for (int i = 0; i < 3; ++i) if (Has(chara, boss[i])) return i;
        return -1;
    }
    inline bool Remove(UObject* chara, uint64_t status)
    {
        Call c(remove_status);
        auto* who = c.At<UObject*>(L"Character");
        auto* id = c.At<uint64_t>(L"statusChangeID");
        if (!who || !id) return false;
        *who = chara;
        *id = status;
        return c.Run(battle_api) && !Has(chara, status);
    }
    // A boss lives through its ending, and the game would start the count again, for a hit every 30 seconds. One is the deal.
    inline void Lift(const Struck& s)
    {
        if (!Learning::Resolve() || !Resolve()) return;
        UObject* victim = CharaFromName(s.victim);
        const int on = victim ? Counting(victim) : -1;
        if (on < 0) return;
        const bool gone = Remove(victim, boss[on]);
        if (log) log("Doom: the count on " + NameText(s.victim) + " has ended" + (gone ? ", lifted" : ", NOT lifted"));
    }
    inline void Sentence(const Struck& s)
    {
        if (!Learning::Resolve() || !Resolve()) return;
        UObject *victim = CharaFromName(s.victim), *causer = CharaFromName(s.causer);
        const std::string who = NameText(s.victim);
        if (!victim) { if (log) log("Doom: no character " + who); return; }
        const int on = Counting(victim), now = s.bars - 1;
        if (Has(victim, mortal) || on >= now) { if (log) log("Doom: " + who + " is counting down already"); return; }
        if (on >= 0 && !Remove(victim, boss[on])) return;
        const uint64_t spec = SpecOf(victim);
        const bool strong = bosses.contains(spec);
        Call c(add_status);
        auto *chara = c.At<UObject*>(L"Character"), *cause = c.At<UObject*>(L"causeCharacter");
        auto* id = c.At<uint64_t>(L"statusChangeID");
        auto* time = c.At<uint8_t>(L"timeType");
        if (!chara || !cause || !id || !time || !c.SetBool(L"ignoreResist", true)) { if (log) log("Doom: AddStatusChangeID is not as expected"); return; }
        *chara = victim;
        *cause = causer;
        *id = strong ? boss[now] : mortal;
        *time = 0;                                                                  // Short; all three lengths of our rows are the same
        const bool ran = c.Run(battle_api);
        if (log) log("Doom: " + who + " (" + NameText(spec) + (strong ? ", boss" : "") + "), by " + NameText(s.causer) + ", " + std::to_string(s.bars) + " ATB" + (ran && Has(victim, *id) ? ": counting" : ": NOT given"));
    }
    inline void Serve()
    {
        for (;;) {
            Struck s{};
            {
                std::lock_guard guard(mutex);
                if (struck.empty()) return;
                s = struck.front();
                struck.pop_front();
            }
            Guarded("Doom", [&] { s.bars ? Sentence(s) : Lift(s); });
        }
    }
    inline bool Waiting() { return !struck.empty(); }

    // Before Learning::Start.
    inline void Start()
    {
        hit_rows[0] = Raw(FName(STR("M_CMD_003_atk012_ATB_1"), FNAME_Add));
        hit_rows[1] = Raw(FName(STR("M_CMD_003_atk012_ATB_2"), FNAME_Add));
        hit_rows[2] = Raw(FName(STR("M_CMD_003_atk012_ATB_3"), FNAME_Add));
        boss_ends[0] = Raw(FName(STR("M_CMD_003_atk012_03"), FNAME_Add));
        boss_ends[1] = Raw(FName(STR("M_CMD_003_atk012_04"), FNAME_Add));
        boss_ends[2] = Raw(FName(STR("M_CMD_003_atk012_05"), FNAME_Add));
        mortal = Raw(FName(STR("BSC_OGES_Doom"), FNAME_Add));
        boss[0] = Raw(FName(STR("BSC_OGES_DoomBoss"), FNAME_Add));
        boss[1] = Raw(FName(STR("BSC_OGES_DoomBoss2"), FNAME_Add));
        boss[2] = Raw(FName(STR("BSC_OGES_DoomBoss3"), FNAME_Add));
        for (const wchar_t* n : Bosses) bosses.insert(Raw(FName(n, FNAME_Add)));
        our_hit = OnHit;
        serve_ours = Serve;
        ours_waiting = Waiting;
    }
}
