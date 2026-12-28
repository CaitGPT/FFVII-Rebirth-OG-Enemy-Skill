// OG Enemy Skill: puts our rows (rows.bin) and animations into the running game, so the pak replaces none of its files and the mod works beside
// others that do (Ultimate Soldier, Cloud Unleashed). tables.hpp and animset.hpp do the work on memory; this finds what to give them.
//
// Tables: at start-up the game registers its core tables and then builds its own lists from them (the Materia's commands, ids to rows). The
// registering routine is taken over, and just before it runs each of our seven tables gets a block with our rows added. If the game has registered them
// before we are ready, they go in at once, which works as well. An asset keeps its block's address at +0x38 (UMemoryMappedAsset; +0x30 says that the
// block isn't the asset's to free), and the object that answers row lookups, at +0x58, keeps it at +0x60 and the address of its row list at +0x68.
// All three are checked before they are changed.
//
// Animations: the clips are loaded once, one character a frame, and kept. Twice a second each party member's battle motion set is looked up by path
// (the engine's own table of names, no search); a set that has just loaded gets our nine entries.
#pragma once
#include <rb.h>

#include <array>
#include <fstream>
#include <iterator>

#include "animset.hpp"
#include "learn.hpp"
#include "sites.hpp"
#include "tables.hpp"

namespace OGEnemySkill::Additions
{
    using Learning::Log;

    // ---- Tables ----
    inline std::vector<Tables::Table> tables;
    constexpr size_t ImageAt = 0x38, RowsObjectAt = 0x58, RowsImageAt = 0x60, RowsListAt = 0x68, ListInImage = 0x48;

    inline bool Peek(uintptr_t at, void* out, size_t n) { return at >= 0x10000 && rb::Read(reinterpret_cast<const void*>(at), out, n); }
    inline uint64_t NameOf(const std::string& s) { return Learning::Raw(rb::Wide(s)); }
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
    // All seven tables in one go, once all are loaded: a list with a skill that another table doesn't know would crash the game.
    inline bool rows_in = false;
    inline void AddAllRows()
    {
        const ULONGLONG start = GetTickCount64();
        std::vector<rb::Object> at;
        for (const auto& t : tables) {
            const std::wstring name = rb::Wide(t.name);
            at.push_back(rb::Find(L"/Game/DataObject/Resident/" + name + L"." + name));
            if (!rb::Finished(at.back())) return;
        }
        rows_in = true;
        std::string line;
        int total = 0;
        bool all = true;
        for (size_t i = 0; i < tables.size(); ++i) {
            int added = 0;
            const std::string why = AddRows(reinterpret_cast<uintptr_t>(at[i]), tables[i], added);
            total += added;
            all = all && why.empty();
            line += (i ? ", " : "") + tables[i].name + " " + (why.empty() ? "+" + std::to_string(added) : "NOT ADDED (" + why + ")");
        }
        if (total || !all) Log("rows: " + line + "; " + std::to_string(GetTickCount64() - start) + " ms");
    }

    using RegisterFn = void(__fastcall*)(uint8_t slot, void* id, void* level);
    inline RegisterFn register_tables = nullptr;
    inline void __fastcall OnRegister(uint8_t slot, void* id, void* level)
    {
        // Slot 0 is the core tables; an area's own come and go in another.
        if (slot == 0 && level) {
            Log(std::string("the game registers its tables") + (rb::OnGameThread() ? "" : ", on another thread"));
            try { AddAllRows(); } catch (...) { Log("rows: exception"); }   // the game is our caller here
        }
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
    struct Who { std::wstring set; std::vector<AnimSet::Entry> clips; bool loaded = false, told = false; };
    inline std::array<Who, std::size(Members)> who;
    inline rb::Object kismet = nullptr;
    inline bool animations = false;
    inline std::vector<std::pair<void*, ULONGLONG>> spare;         // replaced blocks, freed 10 s later
    inline ULONGLONG next_look = 0, clips_from = 0;               // no loading of ours while the game itself starts

    struct SoftPointer { int32_t weak[2], tag, pad; uint64_t path; rb::String sub_path; };   // TSoftObjectPtr
    static_assert(sizeof(SoftPointer) == 40);
    inline rb::Object Load(const std::wstring& path)
    {
        rb::Call c(kismet, "LoadAsset_Blocking");
        const rb::Field asset = c["Asset"];
        if (!asset || asset.property->kind != rb::Kind::SoftObject || asset.property->size != int(sizeof(SoftPointer))) return nullptr;
        reinterpret_cast<SoftPointer*>(asset.at)->path = Learning::Raw(path);
        return Learning::Run(c) ? c["ReturnValue"].AsObject() : nullptr;
    }
    inline void LoadClips(size_t i)
    {
        Who& w = who[i];
        w.loaded = true;
        const ULONGLONG start = GetTickCount64();
        const std::wstring folder = std::wstring(L"/Game/Motion/Player/") + Members[i].clips + L"/Battle00";
        for (const wchar_t* clip : Clips) {
            const rb::Object o = Load(folder + L"/" + clip + L"." + clip);
            if (!o) { Log("animation NOT FOUND: " + rb::Utf8(folder + L"/" + clip)); continue; }
            rb::KeepLoaded(o);
            w.clips.push_back({Learning::Raw(clip), o});
        }
        Log("animations of " + rb::Utf8(Members[i].set) + ": " + std::to_string(w.clips.size()) + " loaded in " + std::to_string(GetTickCount64() - start) + " ms");
    }
    inline int AddTo(AnimSet::Map* map, const std::vector<AnimSet::Entry>* clips, std::vector<void*>* old)
    {
        return AnimSet::Add(*map, *clips, [](size_t n) { return rb::Alloc(n); }, *old);
    }
    inline int GuardedAdd(AnimSet::Map* map, const std::vector<AnimSet::Entry>* clips, std::vector<void*>* old) { __try { return AddTo(map, clips, old); } __except (1) { return -2; } }
    inline bool Has(AnimSet::Map* map, uint64_t name) { __try { return AnimSet::Find(*map, name) != nullptr; } __except (1) { return false; } }
    inline void Look(ULONGLONG now)
    {
        while (!spare.empty() && spare.front().second <= now) { rb::Free(spare.front().first); spare.erase(spare.begin()); }
        for (size_t i = 0; i < who.size(); ++i)
            if (!who[i].loaded && !Members[i].guest) { LoadClips(i); return; }          // one character a time, on frames of their own
        next_look = now + 500;
        for (size_t i = 0; i < who.size(); ++i) {
            Who& w = who[i];
            if (w.loaded && w.clips.empty()) continue;
            const rb::Object set = rb::Find(w.set);
            if (!rb::Finished(set)) continue;
            if (!w.loaded) { LoadClips(i); next_look = now + 16; return; }     // a guest has come
            const rb::Field assets = rb::Get(set, "AnimationAssets");
            if (!assets || assets.property->kind != rb::Kind::Map || assets.property->size != int(sizeof(AnimSet::Map))) { Log("animations OFF: a motion set isn't kept as expected"); animations = false; return; }
            auto* map = reinterpret_cast<AnimSet::Map*>(assets.at);
            if (Has(map, w.clips.back().name)) continue;
            std::vector<void*> old;
            const int added = GuardedAdd(map, &w.clips, &old);
            for (void* block : old) spare.push_back({block, now + 10000});
            if (added < 0 && w.told) continue;
            w.told = added < 0;
            Log("motion set of " + rb::Utf8(Members[i].set) + (added < 0 ? ": NOT ADDED, not as expected" : ": +" + std::to_string(added) + " animations, " + std::to_string(map->count) + " in all"));
        }
    }
    // Every frame; almost always only the comparison.
    inline void Tick()
    {
        if (tables.empty()) return;
        const ULONGLONG now = GetTickCount64();
        if (now < next_look) return;
        next_look = now + 16;
        if (!rows_in) { AddAllRows(); if (!rows_in) next_look = now + 100; }
        else if (animations && now >= clips_from) Look(now);
    }

    // In the mod's search: reads the rows.
    inline void ReadRows()
    {
        std::ifstream f(rb::ModFolder() + L"\\rows.bin", std::ios::binary);
        const std::string bytes((std::istreambuf_iterator<char>(f)), {});
        if (Tables::Load(bytes, tables)) return;
        tables.clear();
        Log(std::string("NEW SKILLS OFF: rows.bin is ") + (bytes.empty() ? "missing" : "damaged") + "; install the mod again");
    }
    inline void Start()
    {
        if (tables.empty()) return;
        const rb::Site& site = Sites::sites[Sites::RegisterTables];
        const bool taken = site.at && rb::Hook(site.name, site.at, OnRegister, &register_tables);
        Log(std::to_string(tables.size()) + " tables to add to" + (taken ? "" : "; the registering routine is NOT taken over"));
        Tick();                                                    // if the tables are there already, the rows go in now
        kismet = rb::Find(L"/Script/Engine.Default__KismetSystemLibrary");
        if (!kismet) { Log("animations OFF: the engine's loading function wasn't found"); return; }
        for (size_t i = 0; i < who.size(); ++i) who[i].set = std::wstring(L"/Game/Motion/Player/") + Members[i].set + L"/Battle00.Battle00";
        animations = true;
        clips_from = GetTickCount64() + 15000;
    }
}
