#pragma once

#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <string>
#include <utility>
#include <vector>

namespace kma::test {

inline void put_u32(std::vector<std::uint8_t>& data, std::size_t offset,
                    std::uint32_t value) {
    data[offset + 0] = static_cast<std::uint8_t>(value & 0xFFU);
    data[offset + 1] = static_cast<std::uint8_t>((value >> 8U) & 0xFFU);
    data[offset + 2] = static_cast<std::uint8_t>((value >> 16U) & 0xFFU);
    data[offset + 3] = static_cast<std::uint8_t>((value >> 24U) & 0xFFU);
}

inline std::filesystem::path temporary_path() {
    static int counter = 0;
    const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
    return std::filesystem::temp_directory_path() /
           ("kma-test-" + std::to_string(stamp) + "-" +
            std::to_string(++counter) + ".nds");
}

struct TempRom {
    std::filesystem::path path;

    TempRom() : path(temporary_path()) {}
    ~TempRom() {
        if (path.empty()) {
            return;
        }
        std::error_code error;
        std::filesystem::remove(path, error);
    }

    TempRom(const TempRom&) = delete;
    TempRom& operator=(const TempRom&) = delete;
    TempRom(TempRom&& other) noexcept : path(std::move(other.path)) {
        other.path.clear();
    }
    TempRom& operator=(TempRom&&) = delete;
};

// A small but complete NDS image: header, ARM9, ARM7, one FAT file, a
// root-only FNT, and one overlay whose file id is 0.
inline TempRom make_test_rom() {
    constexpr std::uint32_t arm9_offset = 0x200;
    constexpr std::uint32_t arm9_size = 0x40;
    constexpr std::uint32_t arm7_offset = 0x240;
    constexpr std::uint32_t arm7_size = 0x20;
    constexpr std::uint32_t file_offset = 0x300;
    constexpr std::uint32_t file_end = 0x310;
    constexpr std::uint32_t fnt_offset = 0x400;
    constexpr std::uint32_t fnt_size = 0x20;
    constexpr std::uint32_t fat_offset = 0x500;
    constexpr std::uint32_t fat_size = 8;
    constexpr std::uint32_t overlay_offset = 0x600;
    constexpr std::uint32_t overlay_size = 32;

    std::vector<std::uint8_t> rom(0x1000, 0);

    const std::string title = "TESTGAME";
    for (std::size_t index = 0; index < title.size(); ++index) {
        rom[0x00 + index] = static_cast<std::uint8_t>(title[index]);
    }
    rom[0x0C] = 'T';
    rom[0x0D] = 'S';
    rom[0x0E] = 'T';
    rom[0x0F] = 'E';
    rom[0x10] = '0';
    rom[0x11] = '1';

    put_u32(rom, 0x20, arm9_offset);
    put_u32(rom, 0x24, 0x02000000);
    put_u32(rom, 0x28, 0x02000000);
    put_u32(rom, 0x2C, arm9_size);
    put_u32(rom, 0x30, arm7_offset);
    put_u32(rom, 0x34, 0x02380000);
    put_u32(rom, 0x38, 0x02380000);
    put_u32(rom, 0x3C, arm7_size);
    put_u32(rom, 0x40, fnt_offset);
    put_u32(rom, 0x44, fnt_size);
    put_u32(rom, 0x48, fat_offset);
    put_u32(rom, 0x4C, fat_size);
    put_u32(rom, 0x50, overlay_offset);
    put_u32(rom, 0x54, overlay_size);
    put_u32(rom, 0x80, static_cast<std::uint32_t>(rom.size()));
    put_u32(rom, 0x84, 0x200);

    for (std::uint32_t address = file_offset; address < file_end; ++address) {
        rom[address] = 0xAA;
    }

    // FNT: root folder header, then one file entry.
    put_u32(rom, fnt_offset + 0, 8);
    rom[fnt_offset + 4] = 0;
    rom[fnt_offset + 5] = 0;
    rom[fnt_offset + 6] = 0;
    rom[fnt_offset + 7] = 0;
    const std::string name = "data.bin";
    rom[fnt_offset + 8] = static_cast<std::uint8_t>(name.size());
    for (std::size_t index = 0; index < name.size(); ++index) {
        rom[fnt_offset + 9 + index] = static_cast<std::uint8_t>(name[index]);
    }

    put_u32(rom, fat_offset + 0, file_offset);
    put_u32(rom, fat_offset + 4, file_end);

    put_u32(rom, overlay_offset + 0, 0);           // overlay id
    put_u32(rom, overlay_offset + 4, 0x02100000);  // RAM address
    put_u32(rom, overlay_offset + 8, 0x100);       // RAM size
    put_u32(rom, overlay_offset + 12, 0x20);       // BSS size
    put_u32(rom, overlay_offset + 16, 0x02100000); // init start
    put_u32(rom, overlay_offset + 20, 0x02100008); // init end
    put_u32(rom, overlay_offset + 24, 0);          // file id
    put_u32(rom, overlay_offset + 28, 0);          // flags

    TempRom fixture;
    std::ofstream output(fixture.path, std::ios::binary);
    output.write(reinterpret_cast<const char*>(rom.data()),
                 static_cast<std::streamsize>(rom.size()));
    return fixture;
}

}  // namespace kma::test
