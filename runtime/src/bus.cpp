#include "kma/bus.hpp"

#include <algorithm>
#include <utility>

namespace kma {

bool Bus::map_region(std::uint32_t base, std::uint32_t size, std::string name) {
    if (size == 0) {
        return false;
    }
    const auto end = static_cast<std::uint64_t>(base) + size;
    if (end > 0x1'0000'0000ULL) {
        return false;
    }
    for (const MemoryRegion& region : regions_) {
        const auto region_end = static_cast<std::uint64_t>(region.base) + region.size();
        if (base < region_end && region.base < end) {
            return false;
        }
    }

    MemoryRegion region;
    region.name = std::move(name);
    region.base = base;
    region.data.assign(size, 0);
    regions_.push_back(std::move(region));
    return true;
}

void Bus::map_default_regions() {
    map_region(0x00000000U, 0x00008000U, "itcm");
    map_region(0x00800000U, 0x00004000U, "dtcm");
    map_region(0x02000000U, 0x00400000U, "main-ram");
    map_region(0x03000000U, 0x00008000U, "shared-wram");
    map_region(0x03800000U, 0x00010000U, "arm7-wram");
    map_region(0x05000000U, 0x00000800U, "palette");
    map_region(0x06000000U, 0x000A4000U, "vram");
    map_region(0x07000000U, 0x00000800U, "oam");
}

bool Bus::load(std::uint32_t address, std::span<const std::uint8_t> bytes) {
    for (std::size_t index = 0; index < bytes.size(); ++index) {
        const auto target = static_cast<std::uint64_t>(address) + index;
        if (target > 0xFFFF'FFFFULL) {
            return false;
        }
    }
    for (std::size_t index = 0; index < bytes.size(); ++index) {
        if (!write8(address + static_cast<std::uint32_t>(index), bytes[index])) {
            return false;
        }
    }
    return true;
}

const MemoryRegion* Bus::region_at(std::uint32_t address) const {
    for (const MemoryRegion& region : regions_) {
        if (region.contains(address)) {
            return &region;
        }
    }
    return nullptr;
}

bool Bus::read8(std::uint32_t address, std::uint8_t& out) const {
    const MemoryRegion* region = region_at(address);
    if (region == nullptr) {
        return false;
    }
    out = region->data[address - region->base];
    return true;
}

bool Bus::write8(std::uint32_t address, std::uint8_t value) {
    for (MemoryRegion& region : regions_) {
        if (region.contains(address)) {
            region.data[address - region.base] = value;
            return true;
        }
    }
    return false;
}

bool Bus::read16(std::uint32_t address, std::uint16_t& out) const {
    std::uint8_t low = 0;
    std::uint8_t high = 0;
    if (!read8(address, low) || !read8(address + 1, high)) {
        return false;
    }
    out = static_cast<std::uint16_t>(low | (static_cast<std::uint16_t>(high) << 8U));
    return true;
}

bool Bus::write16(std::uint32_t address, std::uint16_t value) {
    return write8(address, static_cast<std::uint8_t>(value & 0xFFU)) &&
           write8(address + 1, static_cast<std::uint8_t>((value >> 8U) & 0xFFU));
}

bool Bus::read32(std::uint32_t address, std::uint32_t& out) const {
    std::uint32_t value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        std::uint8_t byte = 0;
        if (!read8(address + shift / 8, byte)) {
            return false;
        }
        value |= static_cast<std::uint32_t>(byte) << shift;
    }
    out = value;
    return true;
}

bool Bus::write32(std::uint32_t address, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        if (!write8(address + shift / 8,
                    static_cast<std::uint8_t>((value >> shift) & 0xFFU))) {
            return false;
        }
    }
    return true;
}

bool Bus::read(std::uint32_t address, std::span<std::uint8_t> out) const {
    for (std::size_t index = 0; index < out.size(); ++index) {
        if (!read8(address + static_cast<std::uint32_t>(index), out[index])) {
            return false;
        }
    }
    return true;
}

bool Bus::write(std::uint32_t address, std::span<const std::uint8_t> in) {
    for (std::size_t index = 0; index < in.size(); ++index) {
        if (!write8(address + static_cast<std::uint32_t>(index), in[index])) {
            return false;
        }
    }
    return true;
}

std::size_t Bus::mapped_bytes() const noexcept {
    std::size_t total = 0;
    for (const MemoryRegion& region : regions_) {
        total += region.data.size();
    }
    return total;
}

}  // namespace kma
