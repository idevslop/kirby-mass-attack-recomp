#include <string>

#include "check.hpp"
#include "fixture.hpp"
#include "kma/rom.hpp"

void run_rom_tests() {
    const kma::test::TempRom fixture = kma::test::make_test_rom();
    const kma::Rom rom = kma::Rom::load(fixture.path);

    CHECK_EQ(rom.header().title, std::string("TESTGAME"));
    CHECK_EQ(rom.header().game_code, std::string("TSTE"));
    CHECK_EQ(rom.header().arm9_entry, 0x02000000U);
    CHECK_EQ(rom.header().arm7_ram, 0x02380000U);
    CHECK_EQ(rom.header().overlay_size, 32U);
    CHECK_EQ(rom.arm9().size(), std::size_t(0x40));
    CHECK_EQ(rom.arm7().size(), std::size_t(0x20));

    CHECK_EQ(rom.fat().size(), std::size_t(1));
    CHECK_EQ(rom.file_size(0), 0x10U);
    CHECK_EQ(rom.file(0).size(), std::size_t(0x10));
    CHECK_EQ(rom.file(0)[0], 0xAA);
    CHECK_EQ(rom.file(7).size(), std::size_t(0));

    CHECK_EQ(rom.overlays().size(), std::size_t(1));
    const kma::OverlayInfo& overlay = rom.overlays()[0];
    CHECK_EQ(overlay.ram_address, 0x02100000U);
    CHECK_EQ(overlay.bss_size, 0x20U);
    CHECK_EQ(overlay.file_size, 0x10U);
    CHECK(overlay.has_init_table());
    CHECK(!overlay.compressed());
}
