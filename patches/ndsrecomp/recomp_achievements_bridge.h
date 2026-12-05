#pragma once

#ifdef __cplusplus
extern "C" {
#endif

// Called once per emulated frame from the frontend. Initializes the
// Recomp Achievements channel lazily and is a no-op outside RecompLauncher.
void kma_achievements_frame(void);

// Inform the achievement runtime that the cartridge save was loaded.
void kma_achievements_save_loaded(void);

#ifdef __cplusplus
}
#endif
