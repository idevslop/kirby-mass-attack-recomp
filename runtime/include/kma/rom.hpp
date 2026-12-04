#pragma once

#include <cstdint>
#include <filesystem>
#include <span>
#include <string>
#include <vector>

namespace kma {

struct RomHeader {
    std::string title;
    std::string game_code;
    std::string maker_code;
    std::uint32_t rom_size = 0;
    std::uint32_t header_size = 0;

    std::uint32_t arm9_offset = 0;
    std::uint32_t arm9_entry = 0;
    std::uint32_t arm9_ram = 0;
    std::uint32_t arm9_size = 0;

    std::uint32_t arm7_offset = 0;
    std::uint32_t arm7_entry = 0;
    std::uint32_t arm7_ram = 0;
    std::uint32_t arm7_size = 0;

    std::uint32_t fnt_offset = 0;
    std::uint32_t fnt_size = 0;
    std::uint32_t fat_offset = 0;
    std::uint32_t fat_size = 0;

    std::uint32_t overlay_offset = 0;
    std::uint32_t overlay_size = 0;
};

struct FatEntry {
    std::uint32_t start = 0;
    std::uint32_t end = 0;

    [[nodiscard]] std::uint32_t size() const noexcept {
        return end >= start ? end - start : 0;
    }
};

struct OverlayInfo {
    std::uint32_t id = 0;
    std::uint32_t ram_address = 0;
    std::uint32_t ram_size = 0;
    std::uint32_t bss_size = 0;
    std::uint32_t init_start = 0;
    std::uint32_t init_end = 0;
    std::uint32_t file_id = 0;
    std::uint32_t flags = 0;
    std::uint32_t file_size = 0;

    [[nodiscard]] bool compressed() const noexcept { return (flags & 1U) != 0; }
    [[nodiscard]] bool has_init_table() const noexcept { return init_end > init_start; }
};

class Rom {
public:
    static Rom load(const std::filesystem::path& path);

    [[nodiscard]] const RomHeader& header() const noexcept { return header_; }
    [[nodiscard]] const std::vector<FatEntry>& fat() const noexcept { return fat_; }
    [[nodiscard]] const std::vector<OverlayInfo>& overlays() const noexcept {
        return overlays_;
    }

    [[nodiscard]] std::span<const std::uint8_t> arm9() const noexcept;
    [[nodiscard]] std::span<const std::uint8_t> arm7() const noexcept;
    [[nodiscard]] std::span<const std::uint8_t> file(std::uint32_t file_id) const noexcept;
    [[nodiscard]] std::uint32_t file_size(std::uint32_t file_id) const noexcept;
    [[nodiscard]] std::size_t size() const noexcept { return raw_.size(); }

private:
    std::vector<std::uint8_t> raw_;
    RomHeader header_;
    std::vector<FatEntry> fat_;
    std::vector<OverlayInfo> overlays_;
};

}  // namespace kma
