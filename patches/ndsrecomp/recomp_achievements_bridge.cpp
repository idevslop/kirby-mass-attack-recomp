// Recomp Achievements bridge for the Kirby Mass Attack ndsrecomp runner.
//
// RecompLauncher starts the game with RL_SESSION set and sends the hosted
// achievement list over the local channel. The SDK reads NDS memory through
// the runner's bus. Outside RecompLauncher every call is a no-op.

#include "recomp_achievements_bridge.h"

#include <cstdint>
#include <cstring>

#include "rl_achievements.h"
#include "state.h"

namespace {

bool g_initialized = false;

// rcheevos' Nintendo DS map exposes main RAM at 0x0000000..0x03FFFFF and
// Data TCM at 0x1000000..0x1003FFF. Translate those pseudo-addresses back to
// the runner's real bus addresses.
uint32_t read_nds_memory(
    uint32_t address, uint8_t* buffer, uint32_t length, void* userdata
) {
    (void)userdata;
    if (buffer == nullptr || length == 0) return 0;

    if (address < 0x0400000u) {
        for (uint32_t i = 0; i < length; ++i)
            buffer[i] = bus_debug_read8(9, 0x02000000u + address + i);
        return length;
    }

    if (address >= 0x1000000u && address < 0x1004000u) {
        uint32_t offset = address - 0x1000000u;
        if (offset >= g_cp15.dtcm_size) return 0;
        if (offset + length > g_cp15.dtcm_size)
            length = g_cp15.dtcm_size - offset;
        for (uint32_t i = 0; i < length; ++i)
            buffer[i] = bus_debug_read8(9, g_cp15.dtcm_base + offset + i);
        return length;
    }

    return 0;
}

}  // namespace

extern "C" void kma_achievements_frame(void) {
    if (!g_initialized) {
        rl_ach_set_info("kirby-mass-attack-recomp", "0.2.0");
        rl_ach_init("nds", read_nds_memory, nullptr);
        g_initialized = true;
        // The runner loads the cartridge save before the frontend starts.
        rl_ach_save_loaded();
    }
    rl_ach_frame();
}

extern "C" void kma_achievements_save_loaded(void) {
    if (g_initialized) rl_ach_save_loaded();
}
