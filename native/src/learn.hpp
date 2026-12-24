// OG Enemy Skill: learning an Enemy Skill by being hit, as in the 1997 original (CaitGPT/FFVII-Modding#906).
//
// 1. Every hit of a fight goes through the battle scene's OnTakeDamage event, which UE4SS's ProcessEvent hook sees
//    (Battle Meters' native probe: 505 of 505 hits in a field fight, enemy self-buffs included: Levrikon's Roar arrives
//    as a 0-damage bHeal hit on the Levrikon). A ProcessEvent pre-callback, registered once at load, compares the
//    called function's name index with OnTakeDamage's: one integer compare per call. For a matching call it reads
//    AbilityId (then DamageSourceID) from the event's parameters, at the offsets the game's reflection gives, and looks
//    the name up in skills.hpp's table of enemy abilities. Only a hit by one of those is queued.
// 2. The queue is served on the game thread (GameThread::On) right after the event (a post-callback of OnTakeDamage),
//    or failing that at a frame-level safe point (a Blueprint ReceiveTick or a camera modifier's BlueprintModifyCamera,
//    Mastering Materia's approach):
//    - the game's own check says whether the skill is learned already (then nothing happens);
//    - Hit skills: the hit character must be a party member (EndBattleAPI.GetCharaFromActorName, matched against
//      GetPlayerCharacter for each EPlayerType) with an Enemy Skill copy equipped (the save block's Materia records,
//      read only); Use skills: the first party member in the fight (GetPartyMembersIgnoreDead) with one equipped;
//    - the game's own learn routine (sites.hpp) learns it: the routine Biological Intel's rewards use, and
//      the game itself then shows "Learned" over the character being controlled.
//    With LearnTiming=After battle the skill is learned when the fight ends (OnExitBattleScene), at the next frame safe point: a fallback in case learning mid-fight misbehaves.
#pragma once

#include <Windows.h>
#include <Mod/CppUserModBase.hpp>
#include <Unreal/UObject.hpp>
#include <Unreal/UObjectGlobals.hpp>
#include <Unreal/UFunction.hpp>
#include <Unreal/FProperty.hpp>
#include <Unreal/Property/FBoolProperty.hpp>
#include <Unreal/NameTypes.hpp>
#include <Unreal/Hooks.hpp>

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <deque>
#include <functional>
#include <mutex>
#include <random>
#include <string>
#include <unordered_map>
#include <vector>

#include "game_thread.hpp"
#include "save.hpp"
#include "sites.hpp"
#include "skills.hpp"

namespace OGEnemySkill::Learning
{
    using namespace RC::Unreal;
    static_assert(sizeof(FName) == 8, "the game takes an 8-byte FName");

    struct Settings
    {
        std::atomic<int> chance = 100;                  // percent; 100 as in 1997
        std::atomic<bool> when_knocked_out = true;      // learn even when the skill knocks the character out
        std::atomic<bool> support_skills = true;        // learn Use skills (Soothing Breeze, Gorgon Shield) when an enemy uses them
        std::atomic<bool> after_battle = false;         // learn when the fight ends instead of at once
    };
    inline Settings settings;
    inline std::function<void(const std::string&)> log;

    constexpr ULONGLONG KnockoutWait = 400; // ms before a hit is judged when knocked-out characters don't learn

    inline uint64_t Raw(const FName& n) { uint64_t v; std::memcpy(&v, &n, 8); return v; }
    inline FName FromRaw(uint64_t v) { FName n{}; std::memcpy(&n, &v, 8); return n; }
    inline std::string Narrow(const std::wstring& w)
    {
        std::string s;
        for (wchar_t c : w) s.push_back(c >= 32 && c < 127 ? char(c) : '?');
        return s;
    }
    inline std::string NameText(uint64_t raw) { return raw ? Narrow(FromRaw(raw).ToString()) : std::string("None"); }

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
    struct Layout
    {
        bool usable{};
        int32_t ability{-1}, source{-1}, damaged{-1}, causer{-1}, heal{-1}, damage{-1};
        FBoolProperty* heal_property{};
    };

    inline std::mutex mutex;                                    // queue
    inline std::deque<Hit> queue;
    inline std::atomic<bool> work{false};                       // queue, battle end or test waiting
    inline std::atomic<bool> battle_ended{false};
    inline std::atomic<uint64_t> hits_seen{0}, hits_matched{0}, learned_count{0};
    inline std::unordered_map<uint64_t, uint8_t> by_name;      // ability FName (8 bytes) -> index into Sources; read only
    inline std::mutex layout_mutex;
    inline std::unordered_map<UFunction*, Layout> layouts;
    inline uint32_t take_damage = 0, receive_tick = 0, modify_camera = 0, exit_battle = 0;
    // Our own skills' hits (doom.hpp): asked first about every hit, served with the queue.
    inline bool (*our_hit)(uint64_t ability, uint64_t source, uint64_t victim, uint64_t causer) = nullptr;
    inline void (*serve_ours)() = nullptr;
    inline void (*every_frame)() = nullptr;                     // additions.hpp, at each frame safe point
    inline bool (*ours_waiting)() = nullptr;                    // under mutex
    inline thread_local bool inside = false;                    // our own ProcessEvent calls
    struct Inside { bool was; Inside() : was(inside) { inside = true; } ~Inside() { inside = was; } };
    inline std::atomic<int> test_skill{-1};

    inline uint32_t NameIndex(const void* object) { return *reinterpret_cast<const uint32_t*>(reinterpret_cast<uintptr_t>(object) + 0x18); }
    inline void UpdateWork()
    {
        work = !queue.empty() || battle_ended.load() || test_skill.load() >= 0 || (ours_waiting && ours_waiting());
    }

    inline Layout LayoutOf(UFunction* function)
    {
        std::lock_guard guard(layout_mutex);
        auto found = layouts.find(function);
        if (found != layouts.end()) return found->second;
        Layout l{};
        for (FProperty* p : function->ForEachProperty()) {
            const std::wstring name = p->GetName();
            const std::wstring type = p->GetClass().GetName();
            const int32_t at = p->GetOffset_Internal();
            if (name == L"AbilityId" && type == L"NameProperty") l.ability = at;
            else if (name == L"DamageSourceID" && type == L"NameProperty") l.source = at;
            else if (name == L"DamagedCharaName" && type == L"NameProperty") l.damaged = at;
            else if (name == L"CauserCharaName" && type == L"NameProperty") l.causer = at;
            else if (name == L"Damage" && type == L"IntProperty") l.damage = at;
            else if (name == L"bHeal" && type == L"BoolProperty") { l.heal = at; l.heal_property = static_cast<FBoolProperty*>(p); }
        }
        l.usable = l.ability >= 0 && l.damaged >= 0 && l.causer >= 0;
        if (log) log("OnTakeDamage " + Narrow(function->GetFullName()) + (l.usable ? ": parameters found" : ": parameters not as expected, ignored"));
        layouts.emplace(function, l);
        return l;
    }

    inline void Queue(const Hit& h, bool hit_skill)
    {
        ++hits_matched;
        std::lock_guard guard(mutex);
        // Multi-hit attacks queue once: one entry per skill and hit character (per skill for Use skills).
        for (const Hit& q : queue)
            if (Sources[q.source].skill == Sources[h.source].skill && (!hit_skill || q.damaged == h.damaged)) return;
        if (queue.size() >= 64) return;
        queue.push_back(h);
        work = true;
    }

    // TEST ONLY (dev.txt): each new pair of names that reaches us, once, so a test shows what an attack arrives as.
    inline bool verbose = false;
    inline void Trace(const char* what, uint64_t a, uint64_t b, uint64_t victim, uint64_t causer)
    {
        static std::mutex trace_mutex;
        static std::unordered_map<uint64_t, uint8_t> told;
        {
            std::lock_guard guard(trace_mutex);
            if (told.size() > 1000 || !told.emplace(a * 1000003ull ^ b * 31ull ^ victim, uint8_t(1)).second) return;
        }
        if (log) log(std::string("TEST ") + what + " " + NameText(a) + " / " + NameText(b) + " on " + NameText(victim) + " by " + NameText(causer));
    }

    inline void OnTakeDamage(UFunction* function, void* parms)
    {
        const Layout l = LayoutOf(function);
        if (!l.usable) return;
        ++hits_seen;
        if (verbose) {
            uint64_t n[4]{};
            const auto* from = static_cast<const uint8_t*>(parms);
            std::memcpy(&n[0], from + l.ability, 8);
            if (l.source >= 0) std::memcpy(&n[1], from + l.source, 8);
            std::memcpy(&n[2], from + l.damaged, 8);
            std::memcpy(&n[3], from + l.causer, 8);
            Trace("hit", n[0], n[1], n[2], n[3]);
        }
        auto* base = static_cast<uint8_t*>(parms);
        uint64_t ability{}, source{};
        std::memcpy(&ability, base + l.ability, 8);
        if (our_hit && l.source >= 0) {
            uint64_t row{}, victim{}, causer{};
            std::memcpy(&row, base + l.source, 8);
            std::memcpy(&victim, base + l.damaged, 8);
            std::memcpy(&causer, base + l.causer, 8);
            if (our_hit(ability, row, victim, causer)) return;
        }
        auto it = by_name.find(ability);
        if (it == by_name.end() && l.source >= 0) {
            std::memcpy(&source, base + l.source, 8);
            it = by_name.find(source);
        }
        if (it == by_name.end()) return;
        Hit h{};
        h.source = it->second;
        std::memcpy(&h.damaged, base + l.damaged, 8);
        std::memcpy(&h.causer, base + l.causer, 8);
        if (l.damage >= 0) std::memcpy(&h.damage, base + l.damage, 4);
        h.heal = l.heal_property ? l.heal_property->GetPropertyValue(base + l.heal) : false;
        const bool hit_skill = Sources[h.source].learn == Learn::Hit;
        h.due = GetTickCount64() + (hit_skill && !settings.when_knocked_out ? KnockoutWait : 0);
        Queue(h, hit_skill);
    }

    // ---- Reflected calls (Mastering Materia's Call, from Junon Colosseum's helper) ----
    struct Call
    {
        UFunction* fn{};
        std::vector<uint8_t> bytes;
        std::vector<FProperty*> fields;
        explicit Call(UFunction* f) : fn(f)
        {
            if (!fn) return;
            bytes.assign(fn->GetPropertiesSize(), 0);
            for (FProperty* p : fn->ForEachProperty()) {
                if (!p->HasAnyPropertyFlags(CPF_Parm)) continue;
                if (p->GetOffset_Internal() < 0 || p->GetOffset_Internal() + p->GetElementSize() > int(bytes.size())) { fn = nullptr; return; }
                p->InitializeValue_InContainer(bytes.data());
                fields.push_back(p);
            }
        }
        ~Call() { for (auto it = fields.rbegin(); it != fields.rend(); ++it) (*it)->DestroyValue_InContainer(bytes.data()); }
        FProperty* Field(const wchar_t* name)
        {
            for (FProperty* p : fields) if (p->GetName() == name) return p;
            return nullptr;
        }
        template <class T> T* At(const wchar_t* name)
        {
            FProperty* p = Field(name);
            return p && p->GetElementSize() == int32_t(sizeof(T)) ? p->ContainerPtrToValuePtr<T>(bytes.data()) : nullptr;
        }
        template <class T> T* Return()
        {
            for (FProperty* p : fields)
                if (p->HasAnyPropertyFlags(CPF_ReturnParm)) return p->GetElementSize() == int32_t(sizeof(T)) ? p->ContainerPtrToValuePtr<T>(bytes.data()) : nullptr;
            return nullptr;
        }
        bool SetBool(const wchar_t* name, bool value)
        {
            FProperty* p = Field(name);
            if (!p || p->GetClass().GetName() != L"BoolProperty") return false;
            static_cast<FBoolProperty*>(p)->SetPropertyValueInContainer(bytes.data(), value);
            return true;
        }
        std::string Shape() const
        {
            std::string s;
            for (FProperty* p : fields) s += Narrow(p->GetName()) + "@" + std::to_string(p->GetOffset_Internal()) + ":" + std::to_string(p->GetElementSize()) + (p->HasAnyPropertyFlags(CPF_ReturnParm) ? "r " : " ");
            return s;
        }
        bool Run(UObject* on)
        {
            if (!fn || !on) return false;
            Inside guard;
            on->ProcessEvent(fn, bytes.data());
            return true;
        }
    };

    struct RawArray { UObject** data; int32_t num; int32_t max; };

    inline UObject* battle_api = nullptr;
    inline UFunction *chara_from_name = nullptr, *player_character = nullptr, *party_alive = nullptr;
    inline bool Resolve(bool quiet = false)
    {
        if (battle_api && chara_from_name && player_character && party_alive) return true;
        battle_api = UObjectGlobals::StaticFindObject<UObject*>(nullptr, nullptr, STR("/Script/EndGame.Default__EndBattleAPI"));
        chara_from_name = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/EndGame.EndBattleAPI:GetCharaFromActorName"));
        player_character = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/EndGame.EndBattleAPI:GetPlayerCharacter"));
        party_alive = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/EndGame.EndBattleAPI:GetPartyMembersIgnoreDead"));
        const bool ok = battle_api && chara_from_name && player_character && party_alive;
        if (log && (ok || !quiet)) {
            log(std::string("game functions ") + (ok ? "found" : "missing") + ": EndBattleAPI " + (battle_api ? "y" : "n") + ", GetCharaFromActorName " + (chara_from_name ? "y" : "n") + ", GetPlayerCharacter " +
                (player_character ? "y" : "n") + ", GetPartyMembersIgnoreDead " + (party_alive ? "y" : "n"));
            if (ok) {
                log("GetCharaFromActorName: " + Call(chara_from_name).Shape());
                log("GetPlayerCharacter: " + Call(player_character).Shape());
                log("GetPartyMembersIgnoreDead: " + Call(party_alive).Shape());
            }
        }
        return ok;
    }

    inline UObject* CharaFromName(uint64_t name)
    {
        for (bool pop : {false, true}) {
            Call c(chara_from_name);
            auto* in = c.At<uint64_t>(L"InActorName");
            auto* out = c.Return<UObject*>();
            if (!in || !out) return nullptr;
            *in = name;
            c.SetBool(L"bAllowFindCharaPopManager", pop);
            if (!c.Run(battle_api)) return nullptr;
            if (*out) return *out;
        }
        return nullptr;
    }
    inline UObject* PlayerCharacter(int type)
    {
        Call c(player_character);
        auto* in = c.At<uint8_t>(L"Type");
        auto* out = c.Return<UObject*>();
        if (!in || !out) return nullptr;
        *in = uint8_t(type);
        return c.Run(battle_api) ? *out : nullptr;
    }
    // The EPlayerType of a party character, or -1.
    inline int TypeOf(UObject* chara)
    {
        if (!chara) return -1;
        for (int t = 0; t < SaveLayout::PartyTypes; ++t)
            if (PlayerCharacter(t) == chara) return t;
        return -1;
    }
    inline std::vector<UObject*> PartyAlive()
    {
        std::vector<UObject*> out;
        Call c(party_alive);
        auto* arr = c.Return<RawArray>();
        if (!arr || !c.Run(battle_api) || !arr->data) return out;
        for (int32_t i = 0; i < arr->num && i < 16; ++i) out.push_back(arr->data[i]);
        return out;
    }
    // ---- Save reads (guarded; the block can go away during a load) ----
    inline bool Copy(void* dst, const void* src, size_t n) { __try { std::memcpy(dst, src, n); return true; } __except (1) { return false; } }
    inline std::vector<uint8_t> records;
    inline bool Holders(uint32_t* mask, int* copies)
    {
        uint8_t* save = Sites::Save();
        if (!save) return false;
        records.resize(SaveLayout::RecordsSpan);
        if (!Copy(records.data(), save + SaveLayout::MateriaRecords, records.size())) return false;
        *mask = SaveLayout::HoldersMask(records.data(), EnemySkillItem);
        *copies = SaveLayout::Copies(records.data(), EnemySkillItem);
        return true;
    }
    inline std::string LearnedText()
    {
        uint8_t* save = Sites::Save();
        int32_t list[SaveLayout::LearnedPlaces]{};
        if (!save || !Copy(list, save + Sites::list_offset, sizeof(list))) return "unreadable";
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

        const std::string what = std::string(skill.name) + " (" + Narrow(src.ability) + ", by " + NameText(h.causer) + " on " +
                                 NameText(h.damaged) + ", damage " + std::to_string(h.damage) + (h.heal ? ", heal" : "") + ")";
        const FName key(skill.row, FNAME_Find);
        if (key.GetComparisonIndex() == 0) { if (log) log("skipped " + what + ": the game has no " + Narrow(skill.row)); return; }
        const uint64_t raw = Raw(key);
        const int unlearned = Sites::Unlearned(raw);
        if (unlearned == 0) {
            const uint32_t bit = 1u << (src.skill & 31);
            if (!(told_known & bit) && log) log("already learned: " + what);
            told_known |= bit;
            return;
        }
        if (unlearned < 0) { if (log) log("skipped " + what + ": the game's check faulted"); return; }
        if (settings.after_battle && std::find(after.begin(), after.end(), src.skill) != after.end()) return;
        if (!Resolve()) { if (log) log("skipped " + what + ": game functions missing"); return; }
        uint32_t holders = 0;
        int copies = 0;
        if (!Holders(&holders, &copies)) { if (log) log("skipped " + what + ": no save block"); return; }
        UObject* chara = nullptr;
        int type = -1;
        if (src.learn == Learn::Hit) {
            chara = CharaFromName(h.damaged);
            type = TypeOf(chara);
            if (type < 0) { if (log) log("not learned: " + what + ": not a party member"); return; }
            if (!(holders & (1u << type))) { if (log) log(std::string("not learned: ") + what + ": " + PlayerName(type) + " has no Enemy Skill equipped"); return; }
            if (!settings.when_knocked_out) {
                bool alive = false;
                for (UObject* m : PartyAlive()) alive |= m == chara;
                if (!alive) { if (log) log("not learned: " + what + ": knocked out (setting)"); return; }
            }
        } else {
            if (!settings.support_skills) { if (log) log("not learned: " + what + ": support skills are off (setting)"); return; }
            for (UObject* m : PartyAlive()) {
                const int t = TypeOf(m);
                if (t >= 0 && (holders & (1u << t))) { chara = m; type = t; break; }
            }
            if (!chara) { if (log) log("not learned: " + what + ": nobody in the fight has Enemy Skill equipped"); return; }
        }
        if (settings.chance < 100 && int(rng() % 100) >= settings.chance) {
            if (log) log("not learned: " + what + ": chance " + std::to_string(settings.chance) + "%");
            return;
        }
        if (settings.after_battle) {
            after.push_back(src.skill);
            if (log) log(std::string("to learn after the fight: ") + what + " by " + PlayerName(type));
        } else {
            const std::string before = LearnedText();
            const int r = Sites::Learn(raw);
            if (r != 1) { if (log) log("learn " + what + " returned " + std::to_string(r) + "; list " + before); return; }
            ++learned_count;
            if (log) log(std::string("LEARNED ") + what + " by " + PlayerName(type) + "; Enemy Skill copies " + std::to_string(copies) +
                         "; list " + before + " -> " + LearnedText());
        }
    }

    inline void LearnAfterBattle()
    {
        for (uint8_t s : after) {
            const FName key(Skills[s].row, FNAME_Find);
            const std::string before = LearnedText();
            const int r = key.GetComparisonIndex() ? Sites::Learn(Raw(key)) : -1;
            if (r == 1) ++learned_count;
            if (log) log(std::string(r == 1 ? "LEARNED after the fight: " : "after the fight, learn returned " + std::to_string(r) + ": ") +
                         Skills[s].name + "; list " + before + " -> " + LearnedText());
        }
        after.clear();
    }

    // ---- TEST ONLY (dev.txt beside the mod): learn.txt names a skill to learn at the next safe point ----
    inline void ServeTest(int index)
    {
        const Skill& skill = Skills[index];
        const FName key(skill.row, FNAME_Find);
        if (key.GetComparisonIndex() == 0) { if (log) log(std::string("TEST: no name ") + Narrow(skill.row)); return; }
        const std::string before = LearnedText();
        const int un = Sites::Unlearned(Raw(key));
        const int r = Sites::Learn(Raw(key));
        if (log) log(std::string("TEST learn ") + skill.name + ": unlearned " + std::to_string(un) + ", learn " + std::to_string(r) + "; list " + before + " -> " + LearnedText());
    }

    inline void RequestTest(int index)
    {
        test_skill = index;
        work = true;
    }

    // ---- Serving (game thread only) ----
    inline ULONGLONG last_frame_serve = 0;
    template <class F> void Guarded(const char* what, F&& f)
    {
        try { f(); } catch (...) { if (log) log(std::string(what) + ": exception"); }
    }
    inline void ServeNow(bool frame)
    {
        if (!GameThread::On()) return;
        const ULONGLONG now = GetTickCount64();
        if (frame) {
            if (now - last_frame_serve < 16) return;
            last_frame_serve = now;
            const int t = test_skill.exchange(-1);
            if (t >= 0) Guarded("TEST", [&] { ServeTest(t); });
            if (battle_ended.exchange(false) && !after.empty()) Guarded("after the fight", [] { LearnAfterBattle(); });
        }
        if (serve_ours) serve_ours();
        for (int i = 0; i < 8; ++i) {
            Hit h{};
            {
                std::lock_guard guard(mutex);
                auto due = std::find_if(queue.begin(), queue.end(), [&](const Hit& q) { return q.due <= now; });
                if (due == queue.end()) { UpdateWork(); break; }
                h = *due;
                queue.erase(due);
                UpdateWork();
            }
            Guarded("serve", [&] { Serve(h); });
        }
    }

    // ---- Registration (once, at load) ----
    inline void Start(std::function<void(const std::string&)> l)
    {
        log = std::move(l);
        GameThread::Find(Sites::base);
        if (log) log("game thread check: " + GameThread::how);
        for (size_t i = 0; i < std::size(Sources); ++i) {
            const FName n(Sources[i].ability, FNAME_Add);
            if (n.GetComparisonIndex()) by_name[Raw(n)] = uint8_t(i);
        }
        take_damage = FName(STR("OnTakeDamage"), FNAME_Add).GetComparisonIndex();
        receive_tick = FName(STR("ReceiveTick"), FNAME_Add).GetComparisonIndex();
        modify_camera = FName(STR("BlueprintModifyCamera"), FNAME_Add).GetComparisonIndex();
        exit_battle = FName(STR("OnExitBattleScene"), FNAME_Add).GetComparisonIndex();
        if (log) log("watching " + std::to_string(by_name.size()) + " enemy abilities for " + std::to_string(std::size(Skills)) +
                     " skills; OnTakeDamage " + std::to_string(take_damage != 0) + ", OnExitBattleScene " + std::to_string(exit_battle != 0) +
                     ", safe points " + std::to_string(receive_tick != 0) + "/" + std::to_string(modify_camera != 0));
        Hook::RegisterProcessEventPreCallback([](UObject*, UFunction* function, void* parms) {
            if (!function) return;
            const uint32_t n = NameIndex(function);
            if (n == take_damage) {
                if (parms && !inside) OnTakeDamage(function, parms);
                return;
            }
            if (n == exit_battle) {
                if (!inside && settings.after_battle) { battle_ended = true; work = true; }
                return;
            }
            if (!n || (n != receive_tick && n != modify_camera) || inside) return;
            if (work.load(std::memory_order_relaxed)) ServeNow(true);
            if (every_frame) every_frame();
        });
        Hook::RegisterProcessEventPostCallback([](UObject*, UFunction* function, void*) {
            if (!function || NameIndex(function) != take_damage || inside || !work.load(std::memory_order_relaxed)) return;
            ServeNow(false);
        });
    }
}
