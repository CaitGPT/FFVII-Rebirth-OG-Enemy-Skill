// OG Enemy Skill: learning an Enemy Skill by being hit, as in the 1997 original (CaitGPT/FFVII-Modding#906).
//
// 1. Every hit of a fight goes through the battle scene's OnTakeDamage event, a Blueprint function that loads with the fight (enemy
//    self-buffs included: Levrikon's Roar arrives as a 0-damage bHeal hit on the Levrikon). rb::HookEvery takes each function of that name
//    as it loads. From its parameters we read AbilityId (then DamageSourceID) and look the name up in skills.hpp's table of enemy
//    abilities. Only a hit by one of those is queued.
// 2. The queue is served right after the event, and in each frame for what has to wait:
//    - the game's own check says whether the skill is learned already (then nothing happens);
//    - Hit skills: the hit character must be a party member (EndBattleAPI.GetCharaFromActorName, matched against
//      GetPlayerCharacter for each EPlayerType) with an Enemy Skill copy equipped (the save block's Materia records,
//      read only); Use skills: the first party member in the fight (GetPartyMembersIgnoreDead) with one equipped;
//    - the game's own learn routine (sites.hpp) learns it: the routine Biological Intel's rewards use, and
//      the game itself then shows "Learned" over the character being controlled.
//    With LearnTiming=After battle the skill is learned within half a second of the fight's end. EndBattleAPI's IsInBattle tells: the battle scene's
//    OnExitBattleScene event only runs in the few scenes that have a graph for it.
// Everything here but the settings is for the game's thread.
#pragma once

#include <rb.h>

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <deque>
#include <random>
#include <string>
#include <unordered_map>
#include <vector>

#include "save.hpp"
#include "sites.hpp"
#include "skills.hpp"

namespace OGEnemySkill::Learning
{
    struct Settings
    {
        std::atomic<int> chance = 100;                  // percent; 100 as in 1997
        std::atomic<bool> when_knocked_out = true;      // learn even when the skill knocks the character out
        std::atomic<bool> support_skills = true;        // learn Use skills (Soothing Breeze, Gorgon Shield) when an enemy uses them
        std::atomic<bool> after_battle = false;         // learn when the fight ends instead of at once
    };
    inline Settings settings;
    inline void Log(const std::string& line) { rb::Log("%s", line.c_str()); }

    constexpr ULONGLONG KnockoutWait = 400; // ms before a hit is judged when knocked-out characters don't learn

    inline uint64_t Raw(rb::Name n) { uint64_t v; std::memcpy(&v, &n, 8); return v; }
    inline uint64_t Raw(std::wstring_view text) { return Raw(rb::MakeName(text)); }
    inline std::string NameText(uint64_t raw) { rb::Name n; std::memcpy(&n, &raw, 8); return raw ? rb::NameText(n) : std::string("None"); }

    // ---- The hot path: OnTakeDamage -> queue ----
    struct Hit
    {
        uint8_t source{};       // index into Sources
        uint64_t damaged{};     // DamagedCharaName
        uint64_t causer{};      // CauserCharaName
        int32_t damage{};
        bool heal{};
        ULONGLONG due{};        // served from this time on
    };
    inline std::deque<Hit> queue;
    inline std::unordered_map<uint64_t, uint8_t> by_name;       // ability FName (8 bytes) -> index into Sources

    inline void Queue(const Hit& h, bool hit_skill)
    {
        // Multi-hit attacks queue once: one entry per skill and hit character (per skill for Use skills).
        for (const Hit& q : queue)
            if (Sources[q.source].skill == Sources[h.source].skill && (!hit_skill || q.damaged == h.damaged)) return;
        if (queue.size() >= 64) return;
        queue.push_back(h);
    }

    // TEST ONLY (dev.txt): each new pair of names that reaches us, once, so a test shows what an attack arrives as.
    inline bool verbose = false;
    inline void Trace(const char* what, uint64_t a, uint64_t b, uint64_t victim, uint64_t causer)
    {
        static std::unordered_map<uint64_t, uint8_t> told;
        if (told.size() > 1000 || !told.emplace(a * 1000003ull ^ b * 31ull ^ victim, uint8_t(1)).second) return;
        Log(std::string("TEST ") + what + " " + NameText(a) + " / " + NameText(b) + " on " + NameText(victim) + " by " + NameText(causer));
    }

    // One call of an OnTakeDamage: what hit whom. False when its parameters aren't as expected.
    struct Names { uint64_t ability{}, source{}, victim{}, causer{}; };
    inline bool Read(const rb::Event& e, Names* n)
    {
        const auto name = [&](const char* parameter, uint64_t* out) {
            const rb::Field f = e[parameter];
            if (f && f.property->kind == rb::Kind::Name) *out = f.Get<uint64_t>();
            return f && f.property->kind == rb::Kind::Name;
        };
        const bool ok = name("AbilityId", &n->ability) & name("DamagedCharaName", &n->victim) & name("CauserCharaName", &n->causer);
        name("DamageSourceID", &n->source);
        static std::vector<rb::Object> told;
        if (told.size() < 64 && std::find(told.begin(), told.end(), e.function) == told.end()) {
            told.push_back(e.function);
            Log("OnTakeDamage " + rb::Path(e.function) + (ok ? ": parameters found" : ": parameters not as expected, ignored"));
        }
        if (ok && verbose) Trace("hit", n->ability, n->source, n->victim, n->causer);
        return ok;
    }
    inline void OnHit(const rb::Event& e, const Names& n)
    {
        auto it = by_name.find(n.ability);
        if (it == by_name.end()) it = by_name.find(n.source);
        if (it == by_name.end()) return;
        Hit h{};
        h.source = it->second;
        h.damaged = n.victim;
        h.causer = n.causer;
        h.damage = e["Damage"].Get<int32_t>();
        h.heal = e["bHeal"].Get<bool>();
        const bool hit_skill = Sources[h.source].learn == Learn::Hit;
        h.due = GetTickCount64() + (hit_skill && !settings.when_knocked_out ? KnockoutWait : 0);
        Queue(h, hit_skill);
    }

    // ---- The game's functions for scripts ----
    inline rb::Object battle_api = nullptr;
    // Runs the call; false, with a line in the log (each kind once), when it can't be made.
    inline bool Run(rb::Call& c)
    {
        if (c.Run()) return true;
        static std::vector<std::string> told;
        if (told.size() < 32 && std::find(told.begin(), told.end(), c.Error()) == told.end()) { told.push_back(c.Error()); Log("call failed: " + c.Error()); }
        return false;
    }
    inline rb::Object CharaFromName(uint64_t name)
    {
        for (bool pop : {false, true}) {
            rb::Call c(battle_api, "GetCharaFromActorName");
            c.Set("InActorName", name).Set("bAllowFindCharaPopManager", pop);
            if (!Run(c)) return nullptr;
            if (const rb::Object o = c["ReturnValue"].AsObject()) return o;
        }
        return nullptr;
    }
    inline rb::Object PlayerCharacter(int type)
    {
        rb::Call c(battle_api, "GetPlayerCharacter");
        c.Set("Type", uint8_t(type));
        return Run(c) ? c["ReturnValue"].AsObject() : nullptr;
    }
    // The EPlayerType of a party character, or -1.
    inline int TypeOf(rb::Object chara)
    {
        if (!chara) return -1;
        for (int t = 0; t < SaveLayout::PartyTypes; ++t)
            if (PlayerCharacter(t) == chara) return t;
        return -1;
    }
    inline std::vector<rb::Object> PartyAlive()
    {
        rb::Call c(battle_api, "GetPartyMembersIgnoreDead");
        return Run(c) ? c.Objects("ReturnValue") : std::vector<rb::Object>();
    }
    // ---- Save reads (guarded; the block can go away during a load) ----
    inline std::vector<uint8_t> records;
    inline bool Holders(uint32_t* mask, int* copies)
    {
        uint8_t* save = Sites::Save();
        if (!save) return false;
        records.resize(SaveLayout::RecordsSpan);
        if (!rb::Read(save + SaveLayout::MateriaRecords, records.data(), records.size())) return false;
        *mask = SaveLayout::HoldersMask(records.data(), EnemySkillItem);
        *copies = SaveLayout::Copies(records.data(), EnemySkillItem);
        return true;
    }
    inline std::string LearnedText()
    {
        uint8_t* save = Sites::Save();
        int32_t list[SaveLayout::LearnedPlaces]{};
        if (!save || !rb::Read(save + Sites::list_offset, list, sizeof(list))) return "unreadable";
        std::string s;
        int used = 0;
        for (int32_t id : list) if (id) { s += (used++ ? "," : "") + std::to_string(id); }
        return std::to_string(used) + " [" + s + "]";
    }

    // ---- Serving one queued hit, on the game thread ----
    inline uint32_t told_known = 0;                             // skills logged as already learned, this session
    inline std::unordered_map<uint64_t, ULONGLONG> recent;      // (skill, character) judged lately: not judged again for 3 s
    inline std::vector<uint8_t> after;                          // LearnTiming=After battle: skills to learn when the fight ends
    inline std::mt19937 rng{std::random_device{}()};
    inline const char* PlayerName(int t)
    {
        static const char* names[] = {"Cloud", "Barret", "Tifa", "Aerith", "Red XIII", "Yuffie", "Cait Sith", "Zack", "Sephiroth"};
        return t >= 0 && t < SaveLayout::PartyTypes ? names[t] : "?";
    }

    inline void Serve(const Hit& h)
    {
        const Source& src = Sources[h.source];
        const Skill& skill = Skills[src.skill];
        const ULONGLONG now = GetTickCount64();
        const uint64_t recent_key = (uint64_t(src.skill) << 56) ^ (src.learn == Learn::Hit ? h.damaged : 0);
        if (auto r = recent.find(recent_key); r != recent.end() && now - r->second < 3000) return;
        recent[recent_key] = now;
        if (recent.size() > 256) recent.clear();

        const std::string what = std::string(skill.name) + " (" + rb::Utf8(src.ability) + ", by " + NameText(h.causer) + " on " +
                                 NameText(h.damaged) + ", damage " + std::to_string(h.damage) + (h.heal ? ", heal" : "") + ")";
        const rb::Name key = rb::FindName(skill.row);
        if (!key) { Log("skipped " + what + ": the game has no " + rb::Utf8(skill.row)); return; }
        const uint64_t raw = Raw(key);
        const int unlearned = Sites::Unlearned(raw);
        if (unlearned == 0) {
            const uint32_t bit = 1u << (src.skill & 31);
            if (!(told_known & bit)) Log("already learned: " + what);
            told_known |= bit;
            return;
        }
        if (unlearned < 0) { Log("skipped " + what + ": the game's check faulted"); return; }
        if (settings.after_battle && std::find(after.begin(), after.end(), src.skill) != after.end()) return;
        uint32_t holders = 0;
        int copies = 0;
        if (!Holders(&holders, &copies)) { Log("skipped " + what + ": no save block"); return; }
        rb::Object chara = nullptr;
        int type = -1;
        if (src.learn == Learn::Hit) {
            chara = CharaFromName(h.damaged);
            type = TypeOf(chara);
            if (type < 0) { Log("not learned: " + what + ": not a party member"); return; }
            if (!(holders & (1u << type))) { Log(std::string("not learned: ") + what + ": " + PlayerName(type) + " has no Enemy Skill equipped"); return; }
            if (!settings.when_knocked_out) {
                bool alive = false;
                for (rb::Object m : PartyAlive()) alive |= m == chara;
                if (!alive) { Log("not learned: " + what + ": knocked out (setting)"); return; }
            }
        } else {
            if (!settings.support_skills) { Log("not learned: " + what + ": support skills are off (setting)"); return; }
            for (rb::Object m : PartyAlive()) {
                const int t = TypeOf(m);
                if (t >= 0 && (holders & (1u << t))) { chara = m; type = t; break; }
            }
            if (!chara) { Log("not learned: " + what + ": nobody in the fight has Enemy Skill equipped"); return; }
        }
        if (settings.chance < 100 && int(rng() % 100) >= settings.chance) {
            Log("not learned: " + what + ": chance " + std::to_string(settings.chance) + "%");
            return;
        }
        if (settings.after_battle) {
            after.push_back(src.skill);
            Log(std::string("to learn after the fight: ") + what + " by " + PlayerName(type));
        } else {
            const std::string before = LearnedText();
            const int r = Sites::Learn(raw);
            if (r != 1) { Log("learn " + what + " returned " + std::to_string(r) + "; list " + before); return; }
            Log(std::string("LEARNED ") + what + " by " + PlayerName(type) + "; Enemy Skill copies " + std::to_string(copies) +
                         "; list " + before + " -> " + LearnedText());
        }
    }

    // Asked twice a second, and only while a skill waits. When the game can't say, the skill is learned.
    inline bool InBattle()
    {
        rb::Call c(battle_api, "IsInBattle");
        return Run(c) && c["ReturnValue"].Get<bool>();
    }
    inline void LearnAfterBattle()
    {
        static ULONGLONG next = 0;
        const ULONGLONG now = GetTickCount64();
        if (after.empty() || now < next) return;
        next = now + 500;
        if (InBattle()) return;
        for (uint8_t s : after) {
            const rb::Name key = rb::FindName(Skills[s].row);
            const std::string before = LearnedText();
            const int r = key ? Sites::Learn(Raw(key)) : -1;
            Log(std::string(r == 1 ? "LEARNED after the fight: " : "after the fight, learn returned " + std::to_string(r) + ": ") +
                         Skills[s].name + "; list " + before + " -> " + LearnedText());
        }
        after.clear();
    }

    // ---- TEST ONLY (dev.txt beside the mod): learn.txt names a skill to learn at the next safe point ----
    inline void ServeTest(int index)
    {
        const Skill& skill = Skills[index];
        const rb::Name key = rb::FindName(skill.row);
        if (!key) { Log(std::string("TEST: no name ") + rb::Utf8(skill.row)); return; }
        const std::string before = LearnedText();
        const int un = Sites::Unlearned(Raw(key));
        const int r = Sites::Learn(Raw(key));
        Log(std::string("TEST learn ") + skill.name + ": unlearned " + std::to_string(un) + ", learn " + std::to_string(r) + "; list " + before + " -> " + LearnedText());
    }

    // ---- Serving ----
    inline void Serve()
    {
        static bool serving = false;                            // what we do for one hit may cause another
        if (serving || queue.empty()) return;
        struct Busy { Busy() { serving = true; } ~Busy() { serving = false; } } busy;
        const ULONGLONG now = GetTickCount64();
        for (int i = 0; i < 8; ++i) {
            const auto due = std::find_if(queue.begin(), queue.end(), [&](const Hit& q) { return q.due <= now; });
            if (due == queue.end()) return;
            const Hit h = *due;
            queue.erase(due);
            Serve(h);
        }
    }
    inline void Tick()
    {
        LearnAfterBattle();
        Serve();
    }

    // In the mod's ready. False when the game lacks a function we need.
    inline bool Start()
    {
        battle_api = rb::Find(L"/Script/EndGame.Default__EndBattleAPI");
        for (const char* f : {"GetCharaFromActorName", "GetPlayerCharacter", "GetPartyMembersIgnoreDead"})
            if (!battle_api || !rb::FindFunction(rb::ClassOf(battle_api), f)) { Log(std::string("off: EndBattleAPI.") + f + " is missing"); return false; }
        for (size_t i = 0; i < std::size(Sources); ++i) by_name[Raw(Sources[i].ability)] = uint8_t(i);
        Log("watching " + std::to_string(by_name.size()) + " enemy abilities for " + std::to_string(std::size(Skills)) + " skills");
        return true;
    }
}
