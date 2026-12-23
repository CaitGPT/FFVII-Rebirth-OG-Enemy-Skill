// Offline check of save.hpp on real save files (not shipped).
//
//   save_test <ff7rebirthNNN.sav> <holders mask> <Enemy Skill copies> <learned skills> [<file> ...]
//
// For each file: reads the resident block (file offset 0x10), then compares HoldersMask (bit = EPlayerType holding an
// Enemy Skill copy equipped), Copies and the learned list's used places with the expected numbers. Exit code 0 when
// every file matches. tests/test_offline.py picks the files and expectations from the save library.
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <vector>

#include "../src/save.hpp"
#include "../src/skills.hpp"

int main(int argc, char** argv)
{
    using namespace OGEnemySkill;
    if (argc < 5 || (argc - 1) % 4 != 0) {
        std::fprintf(stderr, "usage: save_test <file.sav> <holders mask> <copies> <learned> [...]\n");
        return 2;
    }
    int failed = 0;
    for (int a = 1; a + 3 < argc; a += 4) {
        std::ifstream f(argv[a], std::ios::binary);
        std::vector<uint8_t> file((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        const size_t block = 0x10;
        if (file.size() < block + SaveLayout::MateriaRecords + SaveLayout::RecordsSpan) {
            std::printf("FAIL %s: too short (%zu bytes)\n", argv[a], file.size());
            ++failed;
            continue;
        }
        const uint8_t* b = file.data() + block;
        const uint32_t mask = SaveLayout::HoldersMask(b + SaveLayout::MateriaRecords, EnemySkillItem);
        const int copies = SaveLayout::Copies(b + SaveLayout::MateriaRecords, EnemySkillItem);
        int32_t list[SaveLayout::LearnedPlaces];
        const int learned = SaveLayout::Learned(b + SaveLayout::LearnedListAt, list);
        const bool ok = mask == std::strtoul(argv[a + 1], nullptr, 0) && copies == std::atoi(argv[a + 2]) && learned == std::atoi(argv[a + 3]);
        std::printf("%s %s: holders 0x%x, copies %d, learned %d [", ok ? "ok  " : "FAIL", argv[a], mask, copies, learned);
        for (int i = 0; i < learned; ++i) std::printf("%s%d", i ? "," : "", list[i]);
        std::printf("]\n");
        failed += !ok;
    }
    return failed ? 1 : 0;
}
