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

#include <deque>
#include <string>
#include <unordered_set>

#include "bosses.hpp"
#include "learn.hpp"

namespace OGEnemySkill::Doom
{
    using namespace Learning;
    struct Struck { uint64_t victim{}, causer{}; int bars{}; };   // bars 0: a count has ended
    inline std::deque<Struck> struck;
    inline uint64_t hit_rows[3]{}, boss_ends[3]{}, mortal = 0, boss[3]{};   // by bars, from one
    inline int IndexOf(const uint64_t (&rows)[3], uint64_t row)
    {
        for (int i = 0; i < 3; ++i) if (row && rows[i] == row) return i;
        return -1;
    }
    inline std::unordered_set<uint64_t> bosses;

    // From the hook, for every hit: true when it was ours.
    inline bool OnHit(const Names& n)
    {
        const int bars = IndexOf(hit_rows, n.source) + 1;
        if (!bars && IndexOf(boss_ends, n.source) < 0) return false;
        if (struck.size() < 16) struck.push_back({n.victim, n.causer, bars});
        return true;
    }

    inline bool Has(rb::Object chara, uint64_t status)
    {
        rb::Call c(battle_api, "HasStatusChangeID");
        c.Set("Character", chara).Set("statusChangeID", status);
        return Run(c) && c["ReturnValue"].Get<bool>();
    }
    inline uint64_t NameFrom(const char* function, const char* parameter, rb::Object chara)
    {
        rb::Call c(battle_api, function);
        c.Set(parameter, chara);
        return Run(c) ? c["ReturnValue"].Get<uint64_t>() : 0;
    }
    // The row of battle data an enemy fights with. The game answers "None" here unless the fight gave the enemy another row than its
    // own; then the row has the name of its character data, which the game gives as CharaSpec_<name>.
    inline uint64_t SpecOf(rb::Object chara)
    {
        static const uint64_t none = Raw(L"None");
        if (const uint64_t given = NameFrom("GetBattleCharaSpec_DataTableID", "InChara", chara); given && given != none) return given;
        const uint64_t own = NameFrom("GetCharaSpecName", "Character", chara);
        const std::string name = NameText(own), prefix = "CharaSpec_";
        if (!name.starts_with(prefix)) return own;
        return Raw(rb::Wide(name.substr(prefix.size())));
    }
    inline int Counting(rb::Object chara)                 // which of the heavy hits is on its way: 0 to 2, or -1
    {
        for (int i = 0; i < 3; ++i) if (Has(chara, boss[i])) return i;
        return -1;
    }
    inline bool Remove(rb::Object chara, uint64_t status)
    {
        rb::Call c(battle_api, "RemoveStatusChangeID");
        c.Set("Character", chara).Set("statusChangeID", status);
        return Run(c) && !Has(chara, status);
    }
    // A boss lives through its ending, and the game would start the count again, for a hit every 30 seconds. One is the deal.
    inline void Lift(const Struck& s)
    {
        const rb::Object victim = CharaFromName(s.victim);
        const int on = victim ? Counting(victim) : -1;
        if (on < 0) return;
        const bool gone = Remove(victim, boss[on]);
        Log("Doom: the count on " + NameText(s.victim) + " has ended" + (gone ? ", lifted" : ", NOT lifted"));
    }
    inline void Sentence(const Struck& s)
    {
        const rb::Object victim = CharaFromName(s.victim), causer = CharaFromName(s.causer);
        const std::string who = NameText(s.victim);
        if (!victim) { Log("Doom: no character " + who); return; }
        const int on = Counting(victim), now = s.bars - 1;
        if (Has(victim, mortal) || on >= now) { Log("Doom: " + who + " is counting down already"); return; }
        if (on >= 0 && !Remove(victim, boss[on])) return;
        const uint64_t spec = SpecOf(victim);
        const bool strong = bosses.contains(spec);
        const uint64_t status = strong ? boss[now] : mortal;
        rb::Call c(battle_api, "AddStatusChangeID");
        c.Set("Character", victim).Set("causeCharacter", causer).Set("statusChangeID", status).Set("ignoreResist", true);
        c.Set("timeType", uint8_t(0));                                              // Short; all three lengths of our rows are the same
        const bool ran = Run(c);
        Log("Doom: " + who + " (" + NameText(spec) + (strong ? ", boss" : "") + "), by " + NameText(s.causer) + ", " + std::to_string(s.bars) + " ATB" + (ran && Has(victim, status) ? ": counting" : ": NOT given"));
    }
    inline void Serve()
    {
        while (!struck.empty()) {
            const Struck s = struck.front();
            struck.pop_front();
            s.bars ? Sentence(s) : Lift(s);
        }
    }

    // After Learning::Start.
    inline void Start()
    {
        hit_rows[0] = Raw(L"M_CMD_003_atk012_ATB_1");
        hit_rows[1] = Raw(L"M_CMD_003_atk012_ATB_2");
        hit_rows[2] = Raw(L"M_CMD_003_atk012_ATB_3");
        boss_ends[0] = Raw(L"M_CMD_003_atk012_03");
        boss_ends[1] = Raw(L"M_CMD_003_atk012_04");
        boss_ends[2] = Raw(L"M_CMD_003_atk012_05");
        mortal = Raw(L"BSC_OGES_Doom");
        boss[0] = Raw(L"BSC_OGES_DoomBoss");
        boss[1] = Raw(L"BSC_OGES_DoomBoss2");
        boss[2] = Raw(L"BSC_OGES_DoomBoss3");
        for (const wchar_t* n : Bosses) bosses.insert(Raw(n));
        for (const char* f : {"AddStatusChangeID", "HasStatusChangeID", "RemoveStatusChangeID", "GetBattleCharaSpec_DataTableID", "GetCharaSpecName"})
            if (!rb::FindFunction(rb::ClassOf(battle_api), f)) Log(std::string("Doom only hits: EndBattleAPI.") + f + " is missing");
    }
}
