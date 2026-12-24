// OG Enemy Skill: puts our rows (rows.bin) and animations into the running game, so the pak replaces none of its files and the mod works beside
// others that do (Ultimate Soldier, Cloud Unleashed). tables.hpp and animset.hpp do the work on memory; this finds what to give them.
//
// Tables: at start-up the game registers its core tables and then builds its own lists from them (the Materia's commands, ids to rows). The
// registering routine is found by pattern and taken over just before that, on the game thread: each of our seven tables that is loaded gets a block with
// our rows added. An asset keeps its block's address at +0x38 (UMemoryMappedAsset; +0x30 says that the block isn't the asset's to free), and the
// object that answers row lookups, at +0x58, keeps it at +0x60 and the address of its row list at +0x68. All three are checked before they are changed.
//
// Animations: the clips are loaded once, one character at a time at frame safe points, and kept. Twice a second each party member's
// battle motion set is looked up by path (the engine's own table of names, no search); a set that has just loaded gets our nine entries.
#pragma once
#include <Windows.h>
#include <Unreal/FMemory.hpp>
#include <Unreal/Property/FSoftObjectProperty.hpp>
#include <Unreal/UClass.hpp>

#include <array>
#include <filesystem>
#include <fstream>
#include <iterator>

#include "animset.hpp"
#include "detour.hpp"
#include "learn.hpp"
#include "sites.hpp"
#include "tables.hpp"

namespace OGEnemySkill::Additions
{
    using namespace RC::Unreal;
    inline std::function<void(const std::string&)> log;
    inline void Say(const std::string& s) { if (log) log(s); }

    // ---- Tables ----
    inline std::vector<Tables::Table> tables;
    constexpr size_t ImageAt = 0x38, RowsObjectAt = 0x58, RowsImageAt = 0x60, RowsListAt = 0x68, ListInImage = 0x48;

    inline bool Peek(uintptr_t at, void* out, size_t n)
    {
        if (at < 0x10000) return false;
        __try { std::memcpy(out, reinterpret_cast<const void*>(at), n); return true; } __except (1) { return false; }
    }
    inline uint64_t NameOf(const std::string& s)
    {
        const std::wstring w(s.begin(), s.end());
        return Learning::Raw(FName(w.c_str(), FNAME_Add));
    }
    inline bool MergeInto(const uint8_t* image, const Tables::Table* table, Tables::Block* block, std::string* why) { return Tables::Merge(image, *table, NameOf, *block, *why); }
    inline int GuardedMerge(const uint8_t* image, const Tables::Table* table, Tables::Block* block, std::string* why)
    {
        __try { return MergeInto(image, table, block, why) ? 1 : 0; } __except (1) { return -1; }
    }
    inline bool Swap(uintptr_t asset, uintptr_t rows_object, uintptr_t image)
    {
        __try {
            *reinterpret_cast<uintptr_t*>(rows_object + RowsListAt) = image + ListInImage;
            *reinterpret_cast<uintptr_t*>(rows_object + RowsImageAt) = image;
            *reinterpret_cast<uintptr_t*>(asset + ImageAt) = image;
            return true;
        } __except (1) { return false; }
    }
    // One table: "" when done, otherwise why not.
    inline std::string AddRows(uintptr_t asset, const Tables::Table& table, int& added)
    {
        uintptr_t image = 0, rows_object = 0, seen = 0, list = 0;
        uint8_t mapped = 0;
        if (!Peek(asset + ImageAt, &image, 8) || image < 0x10000 || !Peek(asset + RowsObjectAt, &rows_object, 8) || !Peek(asset + 0x30, &mapped, 1) ||
            !Peek(rows_object + RowsImageAt, &seen, 8) || !Peek(rows_object + RowsListAt, &list, 8)) return "unreadable";
        if (seen != image || list != image + ListInImage || mapped != 1) return "kept another way than expected";
        Tables::Block block;
        std::string why;
        const int ok = GuardedMerge(reinterpret_cast<const uint8_t*>(image), &table, &block, &why);
        if (ok < 0) return "unreadable rows";
        if (!ok) return why;
        added = block.added;
        if (!added) return "";
        const uintptr_t now = reinterpret_cast<uintptr_t>(block.memory.release());   // the game's from here on, for the session
        return Swap(asset, rows_object, now) ? "" : "could not be changed";
    }
    // Game thread. Finds the seven assets in one walk over the object list, comparing name numbers (they load early, so it ends early).
    inline int AddAllRows(const char* when)
    {
        if (tables.empty()) return 0;
        const ULONGLONG start = GetTickCount64();
        std::vector<uint32_t> names;
        std::vector<uintptr_t> at(tables.size());
        for (const auto& t : tables) names.push_back(uint32_t(NameOf(t.name)));
        size_t left = tables.size();
        UObjectGlobals::ForEachUObject([&](UObject* object, int32_t, int32_t) {
            uint32_t name = 0;
            if (!Peek(reinterpret_cast<uintptr_t>(object) + 0x18, &name, 4)) return RC::LoopAction::Continue;
            for (size_t i = 0; i < names.size(); ++i) {
                if (name != names[i] || at[i]) continue;
                UObject* outer = object->GetOuterPrivate();
                const std::wstring wide(tables[i].name.begin(), tables[i].name.end());
                if (!outer || outer->GetOuterPrivate() || outer->GetName() != L"/Game/DataObject/Resident/" + wide) break;
                at[i] = reinterpret_cast<uintptr_t>(object);
                --left;
                break;
            }
            return left ? RC::LoopAction::Continue : RC::LoopAction::Break;
        });
        std::string line;
        int total = 0;
        bool all = true;
        for (size_t i = 0; i < tables.size(); ++i) {
            int added = 0;
            const std::string why = at[i] ? AddRows(at[i], tables[i], added) : "not loaded";
            total += added;
            all = all && why.empty();
            line += (i ? ", " : "") + tables[i].name + " " + (why.empty() ? "+" + std::to_string(added) : "NOT ADDED (" + why + ")");
        }
        if (left == tables.size()) return 0;                       // none is loaded yet: the takeover will do it
        if (total || !all) Say(std::string("rows ") + when + ": " + line + "; " + std::to_string(GetTickCount64() - start) + " ms");
        return total;
    }

    using RegisterFn = void(__fastcall*)(uint8_t slot, void* id, void* level);
    inline RegisterFn register_tables = nullptr;
    inline void __fastcall OnRegister(uint8_t slot, void* id, void* level)
    {
        // Slot 0 is the core tables; an area's own come and go in another.
        if (slot == 0) Learning::Guarded("rows", [] { AddAllRows("before the game reads its tables"); });
        register_tables(slot, id, level);
    }

    // ---- Animations ----
    // Whose motion set gets which clips. The guests are party members only with another mod (Zack and Sephiroth, who has a second set for his winged
    // form): their clips are loaded when their motion set is, so they cost nothing in a game without them.
    struct Member { const wchar_t *set, *clips; bool guest; };
    constexpr Member Members[] = {{L"PC0000_Cloud", L"PC0000_Cloud", false}, {L"PC0001_Barret", L"PC0001_Barret", false}, {L"PC0002_Tifa", L"PC0002_Tifa", false},
                                  {L"PC0003_Aerith", L"PC0003_Aerith", false}, {L"PC0004_RedXIII", L"PC0004_RedXIII", false}, {L"PC0005_Yuffie", L"PC0005_Yuffie", false},
                                  {L"PC0007_CaitSith", L"PC0007_CaitSith", false}, {L"PC0009_Zack", L"PC0009_Zack", true}, {L"PC0010_Sephiroth", L"PC0010_Sephiroth", true},
                                  {L"PC0010_Sephiroth_Transform", L"PC0010_Sephiroth", true}};
    constexpr const wchar_t* Clips[] = {L"B_AtkGoblinPunch01", L"B_AtkGiDoom01", L"B_AtkRouletteSmile01", L"B_AtkRouletteScowl01", L"B_AtkFrogTune01",
                                        L"B_AtkIncinerate01", L"B_AtkTrine01", L"B_AtkBeta01", L"B_AtkSaturation01"};
    struct Who { FName set; std::vector<AnimSet::Entry> clips; bool loaded = false, told = false; };
    inline std::array<Who, std::size(Members)> who;
    inline UObject* kismet = nullptr;
    inline UFunction *load_now = nullptr, *if_loaded = nullptr;
    inline int map_at = -1;                                       // AnimationAssets in UEndAnimSet, from the game's own description of it
    inline std::atomic<bool> animations{false};
    inline std::vector<std::pair<void*, ULONGLONG>> spare;         // replaced blocks, freed 10 s later
    inline ULONGLONG next_look = 0;

    inline UObject* ByPath(UFunction* fn, const wchar_t* parameter, const FName& path)
    {
        Learning::Call c(fn);
        auto* soft = c.At<FSoftObjectPtr>(parameter);
        auto* out = c.Return<UObject*>();
        if (!soft || !out) return nullptr;
        soft->ObjectID.AssetPathName = path;
        return c.Run(kismet) ? *out : nullptr;
    }
    inline void LoadClips(size_t i)
    {
        Who& w = who[i];
        w.loaded = true;
        const ULONGLONG start = GetTickCount64();
        const std::wstring folder = std::wstring(L"/Game/Motion/Player/") + Members[i].clips + L"/Battle00";
        for (const wchar_t* clip : Clips) {
            UObject* o = ByPath(load_now, L"Asset", FName((folder + L"/" + clip + L"." + clip).c_str(), FNAME_Add));
            if (!o) { Say("animation NOT FOUND: " + Learning::Narrow(folder + L"/" + clip)); continue; }
            if (!o->HasAnyInternalFlags(EInternalObjectFlags::RootSet)) o->SetRootSet();
            w.clips.push_back({Learning::Raw(FName(clip, FNAME_Add)), o});
        }
        Say("animations of " + Learning::Narrow(Members[i].set) + ": " + std::to_string(w.clips.size()) + " loaded in " + std::to_string(GetTickCount64() - start) + " ms");
    }
    inline int AddTo(AnimSet::Map* map, const std::vector<AnimSet::Entry>* clips, std::vector<void*>* old)
    {
        return AnimSet::Add(*map, *clips, [](size_t n) { return FMemory::Malloc(n, 16); }, *old);
    }
    inline int GuardedAdd(AnimSet::Map* map, const std::vector<AnimSet::Entry>* clips, std::vector<void*>* old) { __try { return AddTo(map, clips, old); } __except (1) { return -2; } }
    inline bool Has(AnimSet::Map* map, uint64_t name) { __try { return AnimSet::Find(*map, name) != nullptr; } __except (1) { return false; } }
    inline void Look(ULONGLONG now)
    {
        while (!spare.empty() && spare.front().second <= now) { FMemory::Free(spare.front().first); spare.erase(spare.begin()); }
        for (size_t i = 0; i < who.size(); ++i)
            if (!who[i].loaded && !Members[i].guest) { LoadClips(i); return; }          // one character a time, on frames of their own
        next_look = now + 500;
        for (size_t i = 0; i < who.size(); ++i) {
            Who& w = who[i];
            if (w.loaded && w.clips.empty()) continue;
            UObject* set = ByPath(if_loaded, L"SoftObject", w.set);
            if (!set) continue;
            if (!w.loaded) { LoadClips(i); next_look = now + 16; return; }     // a guest has come
            if (map_at < 0) {
                FProperty* p = nullptr;
                for (FProperty* each : set->GetClassPrivate()->ForEachProperty()) if (each->GetName() == L"AnimationAssets") p = each;
                if (!p || p->GetElementSize() != int32_t(sizeof(AnimSet::Map))) { Say("animations OFF: a motion set isn't kept as expected"); animations = false; return; }
                map_at = p->GetOffset_Internal();
            }
            auto* map = reinterpret_cast<AnimSet::Map*>(reinterpret_cast<uintptr_t>(set) + size_t(map_at));
            if (Has(map, w.clips.back().name)) continue;
            std::vector<void*> old;
            const int added = GuardedAdd(map, &w.clips, &old);
            for (void* block : old) spare.push_back({block, now + 10000});
            if (added < 0 && w.told) continue;
            w.told = added < 0;
            Say("motion set of " + Learning::Narrow(Members[i].set) + (added < 0 ? ": NOT ADDED, not as expected" : ": +" + std::to_string(added) + " animations, " + std::to_string(map->count) + " in all"));
        }
    }
    // Every frame safe point; almost always only the comparison.
    inline void Tick()
    {
        if (!animations.load(std::memory_order_relaxed)) return;
        const ULONGLONG now = GetTickCount64();
        if (now < next_look || !GameThread::On()) return;
        next_look = now + 16;
        Learning::Guarded("animations", [now] { Look(now); });
    }

    inline void Start(std::function<void(const std::string&)> l, const std::filesystem::path& folder)
    {
        log = std::move(l);
        std::ifstream f(folder / "rows.bin", std::ios::binary);
        const std::string bytes((std::istreambuf_iterator<char>(f)), {});
        if (!Tables::Load(bytes, tables)) { tables.clear(); Say(std::string("NEW SKILLS OFF: rows.bin is ") + (bytes.empty() ? "missing" : "damaged") + "; install the mod again"); return; }
        int count = 0;
        const uintptr_t site = Sites::Find(Sites::RegisterTablesPattern, &count);
        const uintptr_t target = Sites::base + site + Sites::RegisterTablesAt;
        if (site) register_tables = reinterpret_cast<RegisterFn>(Detour::Prepare(target, Sites::RegisterTablesSteal));
        const bool taken = register_tables && Detour::Commit(target, reinterpret_cast<const void*>(&OnRegister), Sites::RegisterTablesSteal);
        char line[120];
        std::snprintf(line, sizeof line, "new skills: %zu tables to add to, registering routine +0x%llx %s (%d)", tables.size(), (unsigned long long)site, taken ? "taken over" : "NOT taken over", count);
        Say(line);
        // If the tables are there already, the game has registered them: the rows go in now.
        AddAllRows("after the game read its tables");

        kismet = UObjectGlobals::StaticFindObject<UObject*>(nullptr, nullptr, STR("/Script/Engine.Default__KismetSystemLibrary"));
        load_now = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/Engine.KismetSystemLibrary:LoadAsset_Blocking"));
        if_loaded = UObjectGlobals::StaticFindObject<UFunction*>(nullptr, nullptr, STR("/Script/Engine.KismetSystemLibrary:Conv_SoftObjectReferenceToObject"));
        if (!kismet || !load_now || !if_loaded) { Say("animations OFF: the engine's loading functions weren't found"); return; }
        Say("loading functions: " + Learning::Call(load_now).Shape() + "/ " + Learning::Call(if_loaded).Shape());
        for (size_t i = 0; i < who.size(); ++i)
            who[i].set = FName((std::wstring(L"/Game/Motion/Player/") + Members[i].set + L"/Battle00.Battle00").c_str(), FNAME_Add);
        animations = true;
    }
}
