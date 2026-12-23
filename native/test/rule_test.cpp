// Offline check of Goblin Beatdown's rule and its detour (not shipped): rule_test [<ff7rebirth_.exe> ...]
//
// 1. A stand-in damage formula that starts with the same instructions as the game's (5 bytes moved by the detour) is
//    taken over by the real detour and rule. Punches are thrown ahead, behind, level and with no HP to read; every
//    result, argument and the row's Power afterwards are checked, then again from several threads at once.
// 2. For each game executable given: maps it (nothing in it runs) and checks that the code behind the game's own
//    GetPower, GetHitBonusParameter and GetHPPercent gives the offsets the rule reads, and that the detour can be
//    written over both functions the patterns find.
#include <cstdio>
#include <algorithm>
#include <iterator>
#include <thread>
#include <vector>

#include "../src/detour.hpp"
#include "../src/rule.hpp"
#include "../src/settings.hpp"
#include "../src/sites.hpp"

using namespace OGEnemySkill;
static int failed = 0;
static void Check(bool ok, const char* what) { std::printf("%s %s\n", ok ? "ok  " : "FAIL", what); if (!ok) ++failed; }

// ---- The stand-ins ----
struct Battle { uint8_t pad[0x10]; void** table; int32_t now, max; };
struct Chara { Battle* battle; };
static uint8_t* __fastcall BattleOf(void* c) { return reinterpret_cast<uint8_t*>(static_cast<Chara*>(c)->battle); }
static int32_t __fastcall Now(void* s) { return reinterpret_cast<Battle*>(static_cast<uint8_t*>(s) - 0x10)->now; }
static int32_t __fastcall Max(void* s) { return reinterpret_cast<Battle*>(static_cast<uint8_t*>(s) - 0x10)->max; }
static void* table[0x40];
struct Row { uint8_t b[0x400]{}; int32_t& At(uint32_t o) { return *reinterpret_cast<int32_t*>(b + o); } };
static std::atomic<int> bad_args{0};
static void __fastcall Impl(void* result, uint8_t* accessor, void*, void*, void* a5, void* a6, void* a7)
{
    if (a5 != reinterpret_cast<void*>(5) || a6 != reinterpret_cast<void*>(6) || a7 != reinterpret_cast<void*>(7)) ++bad_args;
    Row* row = *reinterpret_cast<Row**>(accessor + 8);
    const float damage = float(row->At(0x2B8));
    std::memcpy(static_cast<uint8_t*>(result) + 0x38, &damage, 4);
}
static Beatdown::FormulaFn game = nullptr;
static float Throw(Row* row, Chara* a, Chara* b)
{
    uint8_t result[0x40]{}, accessor[0x20]{};
    std::memcpy(accessor + 8, &row, 8);
    game(result, accessor, a, b, reinterpret_cast<void*>(5), reinterpret_cast<void*>(6), reinterpret_cast<void*>(7));
    float d;
    std::memcpy(&d, result + 0x38, 4);
    return d;
}

// The natives registered under a name in a mapped executable (pairs of name pointer, function pointer).
static std::vector<const uint8_t*> Natives(const uint8_t* base, size_t size, const char* name)
{
    std::vector<const uint8_t*> out;
    const size_t n = std::strlen(name) + 1;
    for (size_t i = 1; i + n < size; ++i) {
        if (base[i - 1] || base[i] != uint8_t(name[0]) || std::memcmp(base + i, name, n)) continue;
        const uint64_t at = uint64_t(base + i);
        for (size_t k = 0; k + 16 <= size; k += 8)
            if (*reinterpret_cast<const uint64_t*>(base + k) == at) {
                const auto* f = *reinterpret_cast<const uint8_t* const*>(base + k + 8);
                if (f > base && f < base + size) out.push_back(f);
            }
    }
    return out;
}

static void Executable(const char* path)
{
    std::printf("%s\n", path);
    const HMODULE m = LoadLibraryExA(path, nullptr, DONT_RESOLVE_DLL_REFERENCES);
    if (!m) { Check(false, "the executable maps"); return; }
    const auto* base = reinterpret_cast<const uint8_t*>(m);
    const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + reinterpret_cast<const IMAGE_DOS_HEADER*>(base)->e_lfanew);
    size_t size = 0;   // sections up to the last readable one
    const auto* s = IMAGE_FIRST_SECTION(nt);
    std::vector<uint8_t> dummy;
    for (unsigned i = 0; i < nt->FileHeader.NumberOfSections; ++i, ++s)
        if (!std::strncmp(reinterpret_cast<const char*>(s->Name), ".rdata", 6) || !std::strncmp(reinterpret_cast<const char*>(s->Name), ".data", 6))
            size = std::max<size_t>(size, s->VirtualAddress + std::min(s->Misc.VirtualSize, s->SizeOfRawData));
    uint32_t power = 0, marker = 0;
    bool hp = false;
    for (const uint8_t* f : Natives(base, size, "GetPower")) if (!power) power = Beatdown::FieldOf(f);
    for (const uint8_t* f : Natives(base, size, "GetHitBonusParameter")) if (!marker) marker = Beatdown::FieldOf(f);
    for (const uint8_t* f : Natives(base, size, "GetHPPercent")) hp = hp || Beatdown::HpCalls(f);
    std::printf("     Power +0x%x, marker +0x%x, HP +0x%x of +0x%x, battle object at +0x%llx\n", power, marker, Beatdown::hp_at, Beatdown::hp_max_at,
                (unsigned long long)(Beatdown::battle_of - uintptr_t(base)));
    Check(power == 0x2B8 && marker == 0x29C && hp && Beatdown::hp_at == 0xA8 && Beatdown::hp_max_at == 0xB0, "offsets read from the game's code");
    Sites::base = uintptr_t(base);
    int a = 0, b = 0;
    const uintptr_t f = Sites::Find(Sites::DamageFormulaPattern, &a), t = Sites::Find(Sites::TextLookupPattern, &b);
    Check(a == 1 && b == 1, "damage formula and text by key found once each");
    if (!f || !t) return;
    Detour::page = nullptr;    // a new page near this module
    Detour::slot_count = 0;
    const uint8_t next_f = base[f + 5], next_t = base[t + 5];
    const bool done = Detour::Prepare(Sites::base + f, Sites::DamageFormulaSteal) && Detour::Prepare(Sites::base + t, Sites::TextLookupSteal) &&
                      Detour::Commit(Sites::base + f, &Impl, Sites::DamageFormulaSteal) && Detour::Commit(Sites::base + t, &Impl, Sites::TextLookupSteal);
    Check(done && base[f] == 0xE9 && base[t] == 0xE9 && base[f + 5] == next_f && base[t + 5] == next_t,
          "both functions can be taken over; the instruction after the moved ones is untouched");
}

int main(int argc, char** argv)
{
    // The stand-in formula: mov [rsp+8],rbx (as the game's), then on to Impl.
    auto* code = static_cast<uint8_t*>(VirtualAlloc(nullptr, 0x1000, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE));
    const uint8_t first[5] = {0x48, 0x89, 0x5C, 0x24, 0x08};
    std::memcpy(code, first, 5);
    Detour::AbsoluteJump(code + 5, &Impl);
    game = reinterpret_cast<Beatdown::FormulaFn>(code);
    table[0xA8 / 8] = &Now;
    table[0xB0 / 8] = &Max;
    Beatdown::resolve = [] {
        Beatdown::power_at = 0x2B8; Beatdown::marker_at = 0x29C; Beatdown::hp_at = 0xA8; Beatdown::hp_max_at = 0xB0;
        Beatdown::battle_of = uintptr_t(&BattleOf);
        Beatdown::ready = true;
    };
    Beatdown::formula = reinterpret_cast<Beatdown::FormulaFn>(Detour::Prepare(uintptr_t(code), 5));
    Check(Beatdown::formula && Detour::Commit(uintptr_t(code), reinterpret_cast<const void*>(&Beatdown::OnFormula), 5), "the stand-in formula is taken over");

    Row punch, other;
    punch.At(0x2B8) = other.At(0x2B8) = 300;
    punch.At(0x29C) = Beatdown::Marker;
    other.At(0x29C) = 750;
    auto make = [](int32_t now, int32_t max) { return Battle{{}, table, now, max}; };
    Battle full = make(7000, 7000), high = make(4900, 7000), hurt = make(3500, 7000), low = make(2799, 7000), nearly = make(99000, 100000), boss = make(100000, 100000);
    Battle boss60 = make(60000, 100000), over60 = make(60001, 100000), boss50 = make(50000, 100000), boss30 = make(30000, 100000), over30 = make(30001, 100000);
    Battle boss10 = make(10000, 100000), last = make(1, 100000), huge60 = make(1260000000, 2100000000), over_huge60 = make(1260000001, 2100000000);
    Chara cfull{&full}, chigh{&high}, churt{&hurt}, clow{&low}, b99{&nearly}, b100{&boss}, b60{&boss60}, o60{&over60}, b50{&boss50}, b30{&boss30}, o30{&over30};
    Chara b10{&boss10}, b0{&last}, h60{&huge60}, oh60{&over_huge60}, none{nullptr};
    Check(Beatdown::lead == 40 && Beatdown::multiplier == 8, "the defaults are 40 points and 8 times");
    Check(Throw(&punch, &cfull, &b99) == 300, "100% against 99%: no bonus");
    Check(Throw(&punch, &cfull, &b60) == 2400 && Throw(&punch, &cfull, &o60) == 300, "100%: 8 times against 60%, not against 60.001%");
    Check(Throw(&punch, &chigh, &b30) == 2400 && Throw(&punch, &chigh, &o30) == 300, "70%: 8 times against 30%, not against 30.001%");
    Check(Throw(&punch, &churt, &b10) == 2400 && Throw(&punch, &clow, &b0) == 300, "50% against 10%: 8 times; under 40%: never");
    Check(Throw(&punch, &churt, &b50) == 300 && Throw(&punch, &cfull, &b100) == 300 && Throw(&punch, &churt, &b99) == 300, "level or behind: no bonus");
    Check(Throw(&punch, &cfull, &h60) == 2400 && Throw(&punch, &cfull, &oh60) == 300, "very large HP: still exact");
    Beatdown::lead = 0;
    Check(Throw(&punch, &cfull, &b99) == 2400 && Throw(&punch, &cfull, &b100) == 300, "GoblinBeatdownLead 0: any lead, not a tie");
    Beatdown::lead = 40;
    Check(Throw(&other, &cfull, &b50) == 300, "another ability's hit is left alone");
    Check(Throw(&punch, &cfull, &none) == 300 && Throw(&punch, nullptr, &b50) == 300, "a target or attacker without HP: no bonus, no fault");
    Check(punch.At(0x2B8) == 300, "the row's Power is put back");
    Beatdown::multiplier = 1;
    Check(Throw(&punch, &cfull, &b50) == 300, "GoblinBeatdownBonus 1 turns it off");
    Beatdown::multiplier = 8;
    std::atomic<int> wrong{0};
    std::vector<std::thread> threads;
    for (int t = 0; t < 4; ++t)
        threads.emplace_back([&, t] {
            for (int i = 0; i < 200000; ++i)
                if (Throw(&punch, t & 1 ? &cfull : &churt, &b50) != (t & 1 ? 2400.f : 300.f)) ++wrong;
        });
    for (auto& t : threads) t.join();
    Check(wrong == 0 && punch.At(0x2B8) == 300, "800,000 punches from four threads: every one right");
    Check(bad_args == 0, "all seven arguments arrive");
    {
        std::string notes;
        Ini::Values v = Ini::Parse("", notes);
        Check(v.chance == 100 && v.bonus == 8 && v.lead == 40 && v.knocked_out && v.support && !v.after_battle && notes.empty(), "no settings: the defaults");
        v = Ini::Parse("; a comment\r\n[EnemySkill]\r\nLearnChance=60\r\nLearnTiming=After battle\r\nlearnwhenknockedout = off ; knocked out\r\nLearnSupportSkills=0\r\nGoblinBeatdownBonus=3\r\nGoblinBeatdownLead=0", notes);
        Check(v.chance == 60 && v.after_battle && !v.knocked_out && !v.support && v.bonus == 3 && v.lead == 0 && notes.empty(), "every setting is read, with comments, spaces and Windows line ends");
        v = Ini::Parse("LearnChance=200\nGoblinBeatdownBonus=0\nLearnTiming=later\nNonsense=1\n", notes);
        Check(v.chance == 100 && v.bonus == 8 && !v.after_battle && notes.find("learnchance=200") != std::string::npos && notes.find("nonsense") != std::string::npos, "bad values keep the defaults and are named");
    }
    for (int i = 1; i < argc; ++i) Executable(argv[i]);
    std::printf("%d failed\n", failed);
    return failed ? 1 : 0;
}
