#pragma once

#include <cstdint>

namespace GolfTreeDensity
{
// Generated instances can be ordered by location. Mix indices rather than
// chopping off the end of the list, which could clear an entire stand.
constexpr bool Keep(std::uint32_t Index)
{
    std::uint32_t Key = Index + 0x9e3779b9u;
    Key = (Key ^ (Key >> 16)) * 0x7feb352du;
    Key = (Key ^ (Key >> 15)) * 0x846ca68bu;
    return ((Key ^ (Key >> 16)) % 100u) < 60u;
}
}
