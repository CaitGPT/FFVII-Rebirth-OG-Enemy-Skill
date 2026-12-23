// OG Enemy Skill: adds entries to a loaded motion set (UEndAnimSet.AnimationAssets, a TMap<FName, UAnimationAsset*>). The game looks an animation up in
// it by name each time it plays one, so an entry added at any time counts, and another mod's set (Ultimate Soldier's Cloud, say) gets ours as well.
// UE 4.26's layout, as the game's own lookup reads it (static RE of 1.005):
//   +0x00 elements {pointer, count, max}: 24 bytes each (FName, asset, next in the bucket, bucket)
//   +0x10 which are in use: 16 bytes inline, or +0x20 a pointer to more; +0x28 count, +0x2C max; +0x30 first free, +0x34 how many free
//   +0x38 buckets: one inline, or +0x40 a pointer; +0x48 count (a power of two)
// No Windows or UE4SS here: native/test/animset_test.cpp runs it.
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>

namespace OGEnemySkill::AnimSet
{
    struct Entry { uint64_t name; void* asset; };
    struct Element { uint64_t name; void* asset; int32_t next, bucket; };
    static_assert(sizeof(Element) == 24);
    struct Map
    {
        Element* elements; int32_t count, max;
        uint32_t inline_bits[4]; uint32_t* bits; int32_t bit_count, bit_max;
        int32_t first_free, free;
        int32_t inline_bucket, pad; int32_t* buckets; int32_t bucket_count, pad2;
        uint32_t* Bits() { return bits ? bits : inline_bits; }
        int32_t* Buckets() { return buckets ? buckets : &inline_bucket; }
    };
    static_assert(sizeof(Map) == 0x50 && offsetof(Map, bit_count) == 0x28 && offsetof(Map, free) == 0x34 && offsetof(Map, buckets) == 0x40);

    // The engine's hash of an FName: its index is block << 16 | offset.
    inline uint32_t Hash(uint64_t name)
    {
        const uint32_t index = uint32_t(name), block = index >> 16, offset = index & 0xFFFF;
        return (block << 19) + block + (offset << 16) + offset + (offset >> 4) + uint32_t(name >> 32);
    }
    // A map that is as described, every element in the bucket its name gives.
    inline bool Usable(Map& m)
    {
        if (!m.elements || m.count <= 0 || m.count > 20000 || m.max < m.count || m.bit_count != m.count || m.bit_max < m.count || m.free < 0 || m.free >= m.count ||
            m.bucket_count <= 0 || m.bucket_count > 65536 || (m.bucket_count & (m.bucket_count - 1)) || (!m.bits && m.bit_max > 128) || (!m.buckets && m.bucket_count > 1)) return false;
        for (int32_t i = 0; i < m.count; ++i)
            if (m.Bits()[i / 32] >> (i % 32) & 1 && uint32_t(m.elements[i].bucket) != (Hash(m.elements[i].name) & uint32_t(m.bucket_count - 1))) return false;
        return true;
    }
    inline void* Find(Map& m, uint64_t name)
    {
        if (!m.elements || m.bucket_count <= 0) return nullptr;
        int32_t at = m.Buckets()[Hash(name) & uint32_t(m.bucket_count - 1)];
        for (int32_t steps = 0; at >= 0 && at < m.count && steps < m.count; ++steps) {
            if (m.elements[at].name == name) return m.elements[at].asset;
            at = m.elements[at].next;
        }
        return nullptr;
    }
    // Adds the entries whose name isn't there. `allocate` must be the engine's own (the map frees its memory when the set goes); the replaced
    // blocks are handed back in `old`, to be freed once nothing can still be reading them. Returns how many were added, -1 when the map isn't usable.
    template <class Allocate> int Add(Map& m, const std::vector<Entry>& entries, Allocate&& allocate, std::vector<void*>& old)
    {
        if (!Usable(m)) return -1;
        std::vector<Entry> add;
        for (const Entry& e : entries) if (e.name && e.asset && !Find(m, e.name)) add.push_back(e);
        if (add.empty()) return 0;
        const int32_t total = m.count + int32_t(add.size()), words = (total + 31) / 32;
        auto* elements = static_cast<Element*>(allocate(sizeof(Element) * size_t(total)));
        uint32_t* bits = nullptr;
        if (total > m.bit_max) bits = static_cast<uint32_t*>(allocate(4 * size_t(words)));
        if (!elements || (total > m.bit_max && !bits)) return -1;
        std::memcpy(elements, m.elements, sizeof(Element) * size_t(m.count));
        if (bits) { std::memset(bits, 0, 4 * size_t(words)); std::memcpy(bits, m.Bits(), 4 * size_t((m.count + 31) / 32)); }
        uint32_t* const used = bits ? bits : m.Bits();
        std::vector<std::pair<int32_t, int32_t>> heads;           // bucket -> its new first element
        for (size_t k = 0; k < add.size(); ++k) {
            const int32_t i = m.count + int32_t(k), bucket = int32_t(Hash(add[k].name) & uint32_t(m.bucket_count - 1));
            int32_t first = m.Buckets()[bucket];
            for (const auto& h : heads) if (h.first == bucket) first = h.second;
            elements[i] = {add[k].name, add[k].asset, first, bucket};
            used[i / 32] |= 1u << (i % 32);
            heads.push_back({bucket, i});
        }
        // A reader on another thread sees the old map or the new one: the elements first, the way to ours last.
        old.push_back(m.elements);
        m.elements = elements;
        m.count = m.max = total;
        if (bits) { if (m.bits) old.push_back(m.bits); m.bits = bits; m.bit_max = words * 32; }
        m.bit_count = total;
        for (const auto& h : heads) m.Buckets()[h.first] = h.second;
        return int(add.size());
    }
}
