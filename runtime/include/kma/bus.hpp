#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace kma {

struct MemoryRegion {
    std::string name;
    std::uint32_t base = 0;
    std::vector<std::uint8_t> data;

    [[nodiscard]] std::uint32_t size() const noexcept {
        return static_cast<std::uint32_t>(data.size());
    }
    [[nodiscard]] std::uint32_t end() const noexcept { return base + size(); }
    [[nodiscard]] bool contains(std::uint32_t address) const noexcept {
        return address >= base && address < end();
    }
};

class Bus {
public:
    // Adds a RAM-backed region. Overlaps are rejected.
    bool map_region(std::uint32_t base, std::uint32_t size, std::string name);

    // Maps the fixed DS RAM/VRAM/PAL/OAM windows used by the native runtime.
    void map_default_regions();

    // Copies an image into mapped memory. Returns false if any byte is unmapped.
    bool load(std::uint32_t address, std::span<const std::uint8_t> bytes);

    [[nodiscard]] bool read8(std::uint32_t address, std::uint8_t& out) const;
    [[nodiscard]] bool write8(std::uint32_t address, std::uint8_t value);
    [[nodiscard]] bool read16(std::uint32_t address, std::uint16_t& out) const;
    [[nodiscard]] bool write16(std::uint32_t address, std::uint16_t value);
    [[nodiscard]] bool read32(std::uint32_t address, std::uint32_t& out) const;
    [[nodiscard]] bool write32(std::uint32_t address, std::uint32_t value);

    [[nodiscard]] bool read(std::uint32_t address, std::span<std::uint8_t> out) const;
    [[nodiscard]] bool write(std::uint32_t address, std::span<const std::uint8_t> in);

    [[nodiscard]] const MemoryRegion* region_at(std::uint32_t address) const;
    [[nodiscard]] const std::vector<MemoryRegion>& regions() const noexcept {
        return regions_;
    }
    [[nodiscard]] std::size_t mapped_bytes() const noexcept;

private:
    std::vector<MemoryRegion> regions_;
};

[[nodiscard]] inline bool is_io(std::uint32_t address) noexcept {
    return address >= 0x04000000U && address < 0x05000000U;
}

}  // namespace kma
