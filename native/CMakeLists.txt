cmake_minimum_required(VERSION 3.22)
# OG Enemy Skill. Use Build.ps1. MOD_BASE: the Rebirth mod base, compiled into the DLL.
project(OGEnemySkill LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded")
add_subdirectory("${MOD_BASE}" modbase EXCLUDE_FROM_ALL)
add_library(OGEnemySkill SHARED "src/dllmain.cpp")
target_include_directories(OGEnemySkill PRIVATE "${MOD_BASE}/third_party")
target_link_libraries(OGEnemySkill PRIVATE rebirth_mod_base)
target_compile_options(OGEnemySkill PRIVATE /W4)
set_target_properties(OGEnemySkill PROPERTIES OUTPUT_NAME "OGEnemySkill.mod")
rebirth_relink_helper(OGEnemySkill)   # OGEnemySkill-reLink.dll: reLink starts the mod through it

# Offline checks (native/test, run by tests/test_offline.py); not shipped.
# save_test: who holds Enemy Skill and the learned list, on real save files. rule_test: Goblin Beatdown's rule, the settings, and what the
# mod reads from the game's code. tables_test (tests/tables_check.py) and animset_test: what the mod adds to the game's tables and motion sets.
foreach(test save_test tables_test animset_test rule_test)
    add_executable(${test} "test/${test}.cpp")
    target_compile_definitions(${test} PRIVATE NOMINMAX)
    target_compile_options(${test} PRIVATE /utf-8)
endforeach()
target_include_directories(rule_test PRIVATE "${MOD_BASE}/third_party" "${MOD_BASE}/src")
target_link_libraries(rule_test PRIVATE rebirth_mod_base)
