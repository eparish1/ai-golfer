#pragma once
#include "GolfPhysics.h"

namespace golf {
struct LieEffect { double speed, loftDegrees, spin; };
constexpr LieEffect effect(Surface lie) {
    switch (lie) {
    case Surface::Rough: return {.87, 2., .70};
    case Surface::Woodland: return {.79, 3., .58};
    case Surface::Bunker: return {.64, 5., .78};
    default: return {1., 0., 1.};
    }
}
inline Launch applyLie(Launch shot, Surface lie) {
    const auto e=effect(lie);
    shot.mph*=e.speed;
    shot.elevation+=e.loftDegrees;
    shot.rpm*=e.spin;
    return shot;
}
struct Directional { double forward, right; };
inline Directional relativeToAim(Vec world, double yawDegrees) {
    const double angle=yawDegrees*Pi/180.;
    const double c=std::cos(angle),s=std::sin(angle);
    return {world.x*c+world.y*s,-world.x*s+world.y*c};
}
// Express the rise of the tangent plane per 100 units of horizontal travel.
inline Directional gradePercent(Vec normal, double yawDegrees) {
    if(normal.z<=.5)return {0.,0.};
    return relativeToAim(normal*(-100./normal.z),yawDegrees);
}
}
