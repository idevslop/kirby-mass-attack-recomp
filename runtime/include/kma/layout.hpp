#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "kma/rom.hpp"

namespace kma {

struct Placement {
    std::string name;
    std::uint32_t base = 0;
    std::uint32_t size = 0;
    std::uint32_t entry = 0;
};

struct Overlap {
    std::string first;
    std::string second;
    std::uint32_t base = 0;
    std::uint32_t size = 0;
    bool expected = false;
};

struct LoadPlan {
    std::vector<Placement> placements;
    std::vector<Overlap> overlaps;
    std::uint32_t lowest = 0;
    std::uint32_t highest = 0;
};

// Builds the static load map for the two main CPUs and every overlay.
// Overlay overlaps are expected: overlays share RAM banks and are loaded
// one at a time. The caller decides whether they matter.
[[nodiscard]] LoadPlan plan_layout(const Rom& rom, bool include_overlays = true);

}  // namespace kma
