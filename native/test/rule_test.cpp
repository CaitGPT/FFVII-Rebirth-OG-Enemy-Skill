// Offline check of Goblin Beatdown's rule and of what the mod reads from the game's code (not shipped): rule_test [<ff7rebirth_.exe>]
//
// Without a file: a stand-in damage formula behind the real rule. Punches are thrown ahead, behind, level and with no HP to read; every
// result, argument and the row's Power afterwards are checked, then again from several threads at once. Then the settings file.
// With a game executable: maps it (nothing in it runs) and checks that the mod's search finds everything, that the code behind the game's own
// GetPower, GetHitBonusParameter and GetHPPercent gives the offsets the rule reads, that the three functions the mod takes over can be hooked, and
// that the game registers the functions the mod calls by name.
#include <cstdio>
#include <algorithm>
#include <iterator>
#include <thread>
#include <vector>

#include <internal.h>
#include "../src/beatdown.hpp"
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

static void Executable(const char* path)
{
    std::printf("%s\n", path);
    rb::exe = reinterpret_cast<uintptr_t>(LoadLibraryExA(path, nullptr, DONT_RESOLVE_DLL_REFERENCES));
    if (!rb::exe) { Check(false, "the executable maps"); return; }
    rebirth_addr::bind_module(rb::exe);
    Check(Sites::Find(), "the functions the mod needs, and the learned list");
    Beatdown::Resolve(rb::exe);
    std::printf("     Power +0x%x, marker +0x%x, HP +0x%x of +0x%x, battle object at +0x%llx\n", Beatdown::power_at, Beatdown::marker_at, Beatdown::hp_at, Beatdown::hp_max_at,
                (unsigned long long)(Beatdown::battle_of - rb::exe));
    Check(Beatdown::ready && Beatdown::power_at == 0x2B8 && Beatdown::marker_at == 0x29C && Beatdown::hp_at == 0xA8 && Beatdown::hp_max_at == 0xB0, "offsets read from the game's code");
    for (const auto i : {Sites::RegisterTables, Sites::DamageFormula, Sites::TextLookup}) {
        const rb::Site& s = Sites::sites[i];
        void* original = nullptr;
        const auto* code = reinterpret_cast<const uint8_t*>(s.at);
        Check(s.at && rb::Hook(s.name, s.at, reinterpret_cast<const void*>(&Impl), &original) && original && code[0] == 0xE9, s.name);
    }
    const auto battle = rebirth_addr::class_sites("EndBattleAPI"), kismet = rebirth_addr::class_sites("KismetSystemLibrary");
    for (const char* f : {"GetCharaFromActorName", "GetPlayerCharacter", "GetPartyMembersIgnoreDead", "AddStatusChangeID", "HasStatusChangeID", "RemoveStatusChangeID",
                          "GetBattleCharaSpec_DataTableID", "GetCharaSpecName"})
        Check(bool(rebirth_addr::function(battle, f)), f);
    Check(bool(rebirth_addr::function(kismet, "LoadAsset_Blocking")), "LoadAsset_Blocking");
}

int main(int argc, char** argv)
{
    if (argc > 1) {
        Executable(argv[1]);
        std::printf("%d failed\n", failed);
        return failed ? 1 : 0;
    }
    table[0xA8 / 8] = &Now;
    table[0xB0 / 8] = &Max;
    Beatdown::power_at = 0x2B8; Beatdown::marker_at = 0x29C; Beatdown::hp_at = 0xA8; Beatdown::hp_max_at = 0xB0;
    Beatdown::battle_of = uintptr_t(&BattleOf);
    Beatdown::ready = true;
    Beatdown::formula = &Impl;
    game = &Beatdown::OnFormula;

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
    std::printf("%d failed\n", failed);
    return failed ? 1 : 0;
}
