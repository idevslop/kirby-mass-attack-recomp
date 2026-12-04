#include "check.hpp"
#include "fixture.hpp"
#include "kma/layout.hpp"
#include "kma/rom.hpp"

void run_layout_tests() {
    const kma::test::TempRom fixture = kma::test::make_test_rom();
    const kma::Rom rom = kma::Rom::load(fixture.path);

    const kma::LoadPlan plan = kma::plan_layout(rom);
    CHECK_EQ(plan.placements.size(), std::size_t(3));
    CHECK_EQ(plan.overlaps.size(), std::size_t(0));
    CHECK_EQ(plan.placements[0].name, std::string("arm9"));
    CHECK_EQ(plan.placements[0].base, 0x02000000U);
    CHECK_EQ(plan.placements[1].name, std::string("arm7"));
    CHECK_EQ(plan.placements[2].name, std::string("overlay_00"));
    CHECK_EQ(plan.placements[2].size, 0x120U);
    CHECK_EQ(plan.lowest, 0x02000000U);

    const kma::LoadPlan without_overlays = kma::plan_layout(rom, false);
    CHECK_EQ(without_overlays.placements.size(), std::size_t(2));
}
