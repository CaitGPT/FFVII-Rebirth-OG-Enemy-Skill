// Offline check of animset.hpp (not shipped): a map built the way the engine builds one, small (all inline) and as big as a real motion set.
#include <cstdio>
#include <cstdlib>
#include <string>

#include "../src/animset.hpp"

using namespace OGEnemySkill::AnimSet;
static int failed = 0;
static void Check(bool ok, const std::string& what) { std::printf("%s %s\n", ok ? "ok  " : "FAIL", what.c_str()); if (!ok) ++failed; }

static uint64_t Name(int i) { return uint64_t(uint32_t((3 + i % 7) << 16 | (i * 26) & 0xFFFE)) | uint64_t(i % 5) << 32; }
static Map Make(int n, int spare_bits)
{
    Map m{};
    m.elements = static_cast<Element*>(std::malloc(sizeof(Element) * size_t(n + 3)));
    m.max = n + 3;
    m.bucket_count = 1;
    if (n >= 4) { while (m.bucket_count < n / 2 + 8) m.bucket_count *= 2; }
    if (m.bucket_count > 1) m.buckets = static_cast<int32_t*>(std::malloc(4 * size_t(m.bucket_count)));
    for (int i = 0; i < m.bucket_count; ++i) m.Buckets()[i] = -1;
    m.bit_max = n + spare_bits > 128 ? (n + spare_bits + 31) / 32 * 32 : 128;
    if (m.bit_max > 128) m.bits = static_cast<uint32_t*>(std::calloc(size_t(m.bit_max / 32), 4));
    m.first_free = -1;
    for (int i = 0; i < n; ++i) {
        const int32_t b = int32_t(Hash(Name(i)) & uint32_t(m.bucket_count - 1));
        m.elements[i] = {Name(i), reinterpret_cast<void*>(uintptr_t(0x1000 + i)), m.Buckets()[b], b};
        m.Buckets()[b] = i;
        m.Bits()[i / 32] |= 1u << (i % 32);
    }
    m.count = m.bit_count = n;
    return m;
}
int main()
{
    // The hash as the game computes it (0x140f31e90 in Steam 1.005), step by step.
    const uint64_t n = 0x0000000200123456ull;
    uint32_t r8 = 0x3456 >> 4, r9 = 0x12;
    r8 += 0x3456; r8 += (0x3456 + r9 * 8) << 16;
    Check(Hash(n) == 2 + r8 + r9, "the hash is the game's");
    for (const int size : {3, 40, 125, 128, 326, 512}) {
        for (const int spare : {0, 40}) {
            Map m = Make(size, spare);
            std::vector<Entry> ours;
            for (int i = 0; i < 9; ++i) ours.push_back({Name(100000 + i * 11) ^ 1, reinterpret_cast<void*>(uintptr_t(0x9000 + i))});
            std::vector<void*> old;
            const auto alloc = [](size_t b) { return std::malloc(b); };
            const std::string what = std::to_string(size) + " entries, room for " + std::to_string(m.bit_max);
            Check(Add(m, ours, alloc, old) == 9 && Usable(m) && m.count == size + 9, what + ": nine added");
            bool all = true;
            for (int i = 0; i < size; ++i) all = all && Find(m, Name(i)) == reinterpret_cast<void*>(uintptr_t(0x1000 + i)) && (m.Bits()[i / 32] >> (i % 32) & 1);
            for (int i = 0; i < 9; ++i) all = all && Find(m, ours[size_t(i)].name) == ours[size_t(i)].asset && (m.Bits()[(size + i) / 32] >> ((size + i) % 32) & 1);
            Check(all && !Find(m, Name(77777) ^ 1), what + ": every entry found, old and new");
            Check(Add(m, ours, alloc, old) == 0 && m.count == size + 9, what + ": nothing the second time");
            m.elements[size / 2].bucket ^= 1;
            if (m.bucket_count > 1) { ours[0].name ^= 0x40; Check(Add(m, ours, alloc, old) == -1, what + ": a map that hashes another way is refused"); }
        }
    }
    std::printf("%s\n", failed ? "FAILED" : "all ok");
    return failed ? 1 : 0;
}
