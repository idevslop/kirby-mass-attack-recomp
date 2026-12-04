#include "kma/layout.hpp"

#include <algorithm>
#include <cstdio>

namespace kma {
namespace {

std::string overlay_name(std::uint32_t id) {
    char buffer[32];
    std::snprintf(buffer, sizeof(buffer), "overlay_%02u", id);
    return buffer;
}

void find_overlaps(LoadPlan& plan) {
    for (std::size_t first = 0; first < plan.placements.size(); ++first) {
        const Placement& a = plan.placements[first];
        for (std::size_t second = first + 1; second < plan.placements.size(); ++second) {
            const Placement& b = plan.placements[second];
            const std::uint32_t start = std::max(a.base, b.base);
            const std::uint64_t a_end = static_cast<std::uint64_t>(a.base) + a.size;
            const std::uint64_t b_end = static_cast<std::uint64_t>(b.base) + b.size;
            const std::uint64_t end = std::min(a_end, b_end);
            if (end > start) {
                const bool overlay_pair =
                    a.name.rfind("overlay_", 0) == 0 && b.name.rfind("overlay_", 0) == 0;
                plan.overlaps.push_back(Overlap{
                    a.name,
                    b.name,
                    start,
                    static_cast<std::uint32_t>(end - start),
                    overlay_pair});
            }
        }
    }
}

}  // namespace

LoadPlan plan_layout(const Rom& rom, bool include_overlays) {
    const RomHeader& header = rom.header();
    LoadPlan plan;

    plan.placements.push_back(Placement{
        "arm9", header.arm9_ram, header.arm9_size, header.arm9_entry});
    plan.placements.push_back(Placement{
        "arm7", header.arm7_ram, header.arm7_size, header.arm7_entry});

    if (include_overlays) {
        for (const OverlayInfo& overlay : rom.overlays()) {
            plan.placements.push_back(Placement{
                overlay_name(overlay.id),
                overlay.ram_address,
                overlay.ram_size + overlay.bss_size,
                0});
        }
    }

    if (!plan.placements.empty()) {
        plan.lowest = plan.placements.front().base;
        std::uint64_t highest =
            static_cast<std::uint64_t>(plan.placements.front().base) +
            plan.placements.front().size;
        for (const Placement& placement : plan.placements) {
            plan.lowest = std::min(plan.lowest, placement.base);
            highest = std::max(
                highest,
                static_cast<std::uint64_t>(placement.base) + placement.size);
        }
        plan.highest = static_cast<std::uint32_t>(highest);
    }

    find_overlaps(plan);
    return plan;
}

}  // namespace kma
