#include "kma/rom.hpp"

#include <cstring>
#include <fstream>
#include <stdexcept>

namespace kma {
namespace {

std::uint32_t read_u32(const std::vector<std::uint8_t>& data, std::size_t offset) {
    if (offset + 4 > data.size()) {
        throw std::runtime_error("ROM is truncated while reading a 32-bit field");
    }
    return static_cast<std::uint32_t>(data[offset]) |
           (static_cast<std::uint32_t>(data[offset + 1]) << 8U) |
           (static_cast<std::uint32_t>(data[offset + 2]) << 16U) |
           (static_cast<std::uint32_t>(data[offset + 3]) << 24U);
}

std::string read_text(
    const std::vector<std::uint8_t>& data, std::size_t offset, std::size_t length) {
    if (offset + length > data.size()) {
        throw std::runtime_error("ROM is truncated while reading a text field");
    }
    std::string value(reinterpret_cast<const char*>(data.data() + offset), length);
    const auto terminator = value.find('\0');
    if (terminator != std::string::npos) {
        value.resize(terminator);
    }
    while (!value.empty() && (value.back() == ' ' || value.back() == '\t')) {
        value.pop_back();
    }
    return value;
}

std::span<const std::uint8_t> slice(
    const std::vector<std::uint8_t>& data, std::uint32_t offset, std::uint32_t length) {
    const auto end = static_cast<std::uint64_t>(offset) + length;
    if (offset > data.size() || end > data.size()) {
        return {};
    }
    return {data.data() + offset, length};
}

}  // namespace

Rom Rom::load(const std::filesystem::path& path) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    if (!input) {
        throw std::runtime_error("cannot open ROM: " + path.string());
    }

    const auto end = input.tellg();
    if (end < 0) {
        throw std::runtime_error("cannot determine ROM size: " + path.string());
    }
    const auto file_size = static_cast<std::size_t>(end);
    if (file_size < 0x200) {
        throw std::runtime_error("file is smaller than an NDS header");
    }

    Rom rom;
    rom.raw_.resize(file_size);
    input.seekg(0, std::ios::beg);
    input.read(reinterpret_cast<char*>(rom.raw_.data()),
               static_cast<std::streamsize>(file_size));
    if (!input) {
        throw std::runtime_error("failed to read ROM: " + path.string());
    }

    RomHeader& header = rom.header_;
    header.title = read_text(rom.raw_, 0x00, 0x0C);
    header.game_code = read_text(rom.raw_, 0x0C, 0x04);
    header.maker_code = read_text(rom.raw_, 0x10, 0x02);
    header.rom_size = read_u32(rom.raw_, 0x80);
    header.header_size = read_u32(rom.raw_, 0x84);

    header.arm9_offset = read_u32(rom.raw_, 0x20);
    header.arm9_entry = read_u32(rom.raw_, 0x24);
    header.arm9_ram = read_u32(rom.raw_, 0x28);
    header.arm9_size = read_u32(rom.raw_, 0x2C);

    header.arm7_offset = read_u32(rom.raw_, 0x30);
    header.arm7_entry = read_u32(rom.raw_, 0x34);
    header.arm7_ram = read_u32(rom.raw_, 0x38);
    header.arm7_size = read_u32(rom.raw_, 0x3C);

    header.fnt_offset = read_u32(rom.raw_, 0x40);
    header.fnt_size = read_u32(rom.raw_, 0x44);
    header.fat_offset = read_u32(rom.raw_, 0x48);
    header.fat_size = read_u32(rom.raw_, 0x4C);

    header.overlay_offset = read_u32(rom.raw_, 0x50);
    header.overlay_size = read_u32(rom.raw_, 0x54);

    if (static_cast<std::uint64_t>(header.arm9_offset) + header.arm9_size > rom.raw_.size() ||
        static_cast<std::uint64_t>(header.arm7_offset) + header.arm7_size > rom.raw_.size()) {
        throw std::runtime_error("ARM9 or ARM7 image is outside the ROM");
    }

    const auto fat_end =
        static_cast<std::uint64_t>(header.fat_offset) + header.fat_size;
    if (header.fat_offset > rom.raw_.size() || fat_end > rom.raw_.size()) {
        throw std::runtime_error("FAT is outside the ROM");
    }
    for (std::uint32_t offset = 0; offset + 8 <= header.fat_size; offset += 8) {
        FatEntry entry;
        entry.start = read_u32(rom.raw_, header.fat_offset + offset);
        entry.end = read_u32(rom.raw_, header.fat_offset + offset + 4);
        if (entry.start > rom.raw_.size() || entry.end > rom.raw_.size() ||
            entry.end < entry.start) {
            entry.start = 0;
            entry.end = 0;
        }
        rom.fat_.push_back(entry);
    }

    const auto overlay_end =
        static_cast<std::uint64_t>(header.overlay_offset) + header.overlay_size;
    if (header.overlay_offset > rom.raw_.size() || overlay_end > rom.raw_.size()) {
        throw std::runtime_error("overlay table is outside the ROM");
    }
    for (std::uint32_t offset = 0; offset + 32 <= header.overlay_size; offset += 32) {
        const auto base = header.overlay_offset + offset;
        OverlayInfo overlay;
        overlay.id = read_u32(rom.raw_, base + 0);
        overlay.ram_address = read_u32(rom.raw_, base + 4);
        overlay.ram_size = read_u32(rom.raw_, base + 8);
        overlay.bss_size = read_u32(rom.raw_, base + 12);
        overlay.init_start = read_u32(rom.raw_, base + 16);
        overlay.init_end = read_u32(rom.raw_, base + 20);
        overlay.file_id = read_u32(rom.raw_, base + 24);
        overlay.flags = read_u32(rom.raw_, base + 28);
        if (overlay.file_id < rom.fat_.size()) {
            overlay.file_size = rom.fat_[overlay.file_id].size();
        }
        rom.overlays_.push_back(overlay);
    }

    return rom;
}

std::span<const std::uint8_t> Rom::arm9() const noexcept {
    return slice(raw_, header_.arm9_offset, header_.arm9_size);
}

std::span<const std::uint8_t> Rom::arm7() const noexcept {
    return slice(raw_, header_.arm7_offset, header_.arm7_size);
}

std::span<const std::uint8_t> Rom::file(std::uint32_t file_id) const noexcept {
    if (file_id >= fat_.size()) {
        return {};
    }
    const FatEntry& entry = fat_[file_id];
    return slice(raw_, entry.start, entry.size());
}

std::uint32_t Rom::file_size(std::uint32_t file_id) const noexcept {
    if (file_id >= fat_.size()) {
        return 0;
    }
    return fat_[file_id].size();
}

}  // namespace kma
