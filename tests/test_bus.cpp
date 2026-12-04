#include <cstdint>
#include <span>

#include "check.hpp"
#include "kma/bus.hpp"

void run_bus_tests() {
    kma::Bus bus;
    CHECK(bus.map_region(0x02000000, 0x100, "test"));
    CHECK(!bus.map_region(0x02000080, 0x100, "overlap"));
    CHECK(!bus.map_region(0xFFFFFFF0, 0x20, "overflow"));

    std::uint8_t byte = 0;
    CHECK(bus.write8(0x02000010, 0x5A));
    CHECK(bus.read8(0x02000010, byte));
    CHECK_EQ(byte, std::uint8_t(0x5A));
    CHECK(!bus.read8(0x03000000, byte));

    CHECK(bus.write16(0x02000020, 0x1234));
    std::uint16_t half = 0;
    CHECK(bus.read16(0x02000020, half));
    CHECK_EQ(half, std::uint16_t(0x1234));

    CHECK(bus.write32(0x02000030, 0xDEADBEEF));
    std::uint32_t word = 0;
    CHECK(bus.read32(0x02000030, word));
    CHECK_EQ(word, 0xDEADBEEFU);

    // A 32-bit read that crosses the end of the region must fail.
    CHECK(!bus.read32(0x020000FE, word));

    const std::uint8_t image[] = {1, 2, 3, 4};
    CHECK(bus.load(0x02000040, std::span<const std::uint8_t>(image)));
    CHECK_EQ(bus.region_at(0x02000040)->data[0x40], std::uint8_t(1));
    CHECK(bus.region_at(0x03000000) == nullptr);

    kma::Bus defaults;
    defaults.map_default_regions();
    CHECK_EQ(defaults.regions().size(), std::size_t(8));
    CHECK_EQ(defaults.mapped_bytes(), std::size_t(0x400000 + 0x8000 + 0x4000 + 0x8000 + 0x10000 + 0x800 + 0xA4000 + 0x800));
    CHECK(defaults.load(0x02000000, std::span<const std::uint8_t>(image)));

    CHECK(kma::is_io(0x04000000));
    CHECK(!kma::is_io(0x05000000));
}
