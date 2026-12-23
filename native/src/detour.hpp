// OG Enemy Skill: a detour on one game function, for the two places where the mod has to change what the game does
// (beatdown.hpp). The function's first whole instructions (at least 5 bytes, none of them position dependent: the
// patterns in sites.hpp pin them) move to a trampoline near the game's code; a 5-byte jump takes their place, written
// with one 8-byte store. Installed once at start-up, before any fight; never removed while the game runs.
#pragma once
#include <Windows.h>
#include <cstdint>
#include <cstring>
#include <iterator>

namespace OGEnemySkill::Detour
{
    // One page within reach of a rel32 jump from the game's code.
    inline uint8_t* page = nullptr;
    inline uint8_t* Near(uintptr_t target)
    {
        if (page) return page;
        SYSTEM_INFO info{};
        GetSystemInfo(&info);
        const uintptr_t step = info.dwAllocationGranularity, start = target & ~uintptr_t(step - 1);
        for (uintptr_t d = step; d < 0x70000000; d += step)
            for (const uintptr_t at : {start - d, start + d}) {
                if (at < step || (at < start) != (at == start - d)) continue;   // past either end of the address space
                if (void* p = VirtualAlloc(reinterpret_cast<void*>(at), 0x1000, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE))
                    return page = static_cast<uint8_t*>(p);
            }
        return nullptr;
    }
    inline void AbsoluteJump(uint8_t* at, const void* to)   // jmp [rip+0]; dq to
    {
        const uint8_t jump[6] = {0xFF, 0x25, 0, 0, 0, 0};
        std::memcpy(at, jump, 6);
        std::memcpy(at + 6, &to, 8);
    }
    // In two steps, so that the caller holds the way to the original before the jump exists.
    // `steal`: how many bytes the first whole instructions take (5 to 8). Prepare returns the trampoline to call the
    // original through (null when there is no memory near the game's code); Commit writes the jump. Commit is given the
    // slot of the target's own Prepare by looking it up.
    struct Slot { uintptr_t target; uint8_t* code; };
    inline Slot slots[8]{};
    inline size_t slot_count = 0;
    inline void* Prepare(uintptr_t target, size_t steal)
    {
        if (steal < 5 || steal > 8 || slot_count >= std::size(slots)) return nullptr;
        uint8_t* near_page = Near(target);
        if (!near_page) return nullptr;
        uint8_t* slot = near_page + 64 * slot_count;
        auto* code = reinterpret_cast<uint8_t*>(target);
        std::memcpy(slot, code, steal);                       // the original's first instructions, then back into it
        AbsoluteJump(slot + steal, code + steal);
        slots[slot_count++] = {target, slot};
        return slot;
    }
    inline bool Commit(uintptr_t target, const void* replacement, size_t steal)
    {
        uint8_t* slot = nullptr;
        for (size_t i = 0; i < slot_count; ++i) if (slots[i].target == target) slot = slots[i].code;
        if (!slot) return false;
        auto* code = reinterpret_cast<uint8_t*>(target);
        uint8_t* relay = slot + 32;                           // on to the replacement
        AbsoluteJump(relay, replacement);
        const int64_t distance = int64_t(reinterpret_cast<uintptr_t>(relay)) - int64_t(target + 5);
        if (distance > INT32_MAX || distance < INT32_MIN) return false;
        uint8_t bytes[8];
        std::memcpy(bytes, code, 8);
        const int32_t rel = int32_t(distance);
        bytes[0] = 0xE9;
        std::memcpy(bytes + 1, &rel, 4);
        for (size_t i = 5; i < steal; ++i) bytes[i] = 0x90;
        FlushInstructionCache(GetCurrentProcess(), slot, 64);
        DWORD old = 0;
        if (!VirtualProtect(code, 8, PAGE_EXECUTE_READWRITE, &old)) return false;
        uint64_t value;
        std::memcpy(&value, bytes, 8);
        InterlockedExchange64(reinterpret_cast<volatile LONG64*>(code), LONG64(value));
        VirtualProtect(code, 8, old, &old);
        FlushInstructionCache(GetCurrentProcess(), code, 8);
        return true;
    }
}
