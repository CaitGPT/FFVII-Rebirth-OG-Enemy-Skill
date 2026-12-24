// OG Enemy Skill: what the mod reads from the game's resident save block. Read only: the mod never writes save data;
// skills are learned through the game's own routine (sites.hpp). No UE4SS or Windows dependency, so
// native/test/save_test.cpp checks it offline on real save files.
//
// Materia records (layout from Mastering Materia's detector.hpp and the 2026-12-06 static RE notes): 4096 records of
// 32 bytes at block + 0xBFA58; +0 copy id (part * 10,000,000 + 600000 + slot, -1 when free), +4 the item's UniqueId
// (Enemy Skill is 12003), +0x11 the owner: the party member who has it equipped, numbered as EPlayerType (Cloud 0,
// Barret 1, Tifa 2, Aerith 3, Red XIII 4, Yuffie 5, Cait Sith 6, Zack 7, Sephiroth 8), 0x10 when nobody does. Materia
// Loadouts uses the same numbering for this byte and proved it in game; 500 library saves: Enemy Skill copies held 0 or 0x10.
//
// The learned list (found 2026-12-20, OG Enemy Skill research): 100 int32 at block + 0x4471C, each the BattleAbility
// UniqueId of a learned Enemy Skill in the order learned, 0 for a free place; one list for every copy of the Materia.
// The game's own learn routine fills the first free place; the mod reads the offset from that routine's code at runtime
// (sites.hpp) and uses this constant only in the offline test.
#pragma once

#include <cstddef>
#include <cstdint>
#include <cstring>

namespace OGEnemySkill::SaveLayout
{
    constexpr size_t MateriaRecords = 0xBFA58, MateriaSize = 32, ItemAt = 4, OwnerAt = 0x11;
    constexpr int32_t CopyBase = 600000, MaxCopies = 4096, PartSize = 1024, PartStride = 10000000;
    constexpr int32_t ExpectedId(int i) { return (i / PartSize) * PartStride + CopyBase + i % PartSize; }
    constexpr uint8_t NoOwner = 0x10;
    constexpr int PartyTypes = 9;   // EPlayerType CLOUD .. CAITSITH, then ZACK and SEPHIROTH, whom other mods put in the party
    constexpr size_t RecordsSpan = size_t(MaxCopies) * MateriaSize;

    constexpr size_t LearnedListAt = 0x4471C;   // offline test only; the mod reads it from the game's code
    constexpr int LearnedPlaces = 100;

    inline int32_t I32(const uint8_t* b, size_t at) { int32_t v; std::memcpy(&v, b + at, 4); return v; }

    // Bit t is set when the character of EPlayerType t has a copy of `item` equipped. `records` is a copy of the
    // RecordsSpan bytes at block + MateriaRecords.
    inline uint32_t HoldersMask(const uint8_t* records, int32_t item)
    {
        uint32_t mask = 0;
        for (int i = 0; i < MaxCopies; ++i) {
            const uint8_t* at = records + size_t(i) * MateriaSize;
            if (I32(at, 0) != ExpectedId(i) || I32(at, ItemAt) != item) continue;
            const uint8_t owner = at[OwnerAt];
            if (owner < PartyTypes) mask |= 1u << owner;
        }
        return mask;
    }

    // How many copies of `item` the records hold, equipped or not.
    inline int Copies(const uint8_t* records, int32_t item)
    {
        int n = 0;
        for (int i = 0; i < MaxCopies; ++i) {
            const uint8_t* at = records + size_t(i) * MateriaSize;
            n += I32(at, 0) == ExpectedId(i) && I32(at, ItemAt) == item;
        }
        return n;
    }

    // The learned list: fills `out` (LearnedPlaces entries) and returns how many places are used.
    inline int Learned(const uint8_t* list, int32_t* out)
    {
        int used = 0;
        for (int i = 0; i < LearnedPlaces; ++i) {
            out[i] = I32(list, size_t(i) * 4);
            used += out[i] != 0;
        }
        return used;
    }
}
