#pragma once
#include "GolfPhysics.h"

// Input calibration only. No changes to turf resistance or cup capture.
namespace golf {
enum class PuttRange { Touch, Lag };
constexpr double MetresPerFoot = .3048;

constexpr double maxFlatPuttFeet(PuttRange range) {
    return range==PuttRange::Touch ? 12. : 63.;
}
constexpr double puttChargeSeconds(PuttRange range) {
    return range==PuttRange::Touch ? 1.8 : 1.65;
}
constexpr PuttRange defaultPuttRange(double feetToCup) {
    return feetToCup<=10. ? PuttRange::Touch : PuttRange::Lag;
}
inline double flatPuttFeet(double charge, PuttRange range) {
    // The short range gives a soft first half of the meter. A brief tap
    // still moves the ball, while holding past the end never overshoots.
    const double t=std::isfinite(charge) ? std::clamp(charge,0.,1.) : 0.;
    const double cap=maxFlatPuttFeet(range);
    constexpr double tap=.025;
    return tap+(cap-tap)*std::pow(t,1.6);
}
// Constant-grade energy estimate, not a read of the full breaking path.
inline double targetFlatFeet(double distanceFeet,double riseFeet) {
    const double slopeFactor=(5./7.)*G/properties(Surface::Green).rollDecel;
    return std::max(0.,distanceFeet+slopeFactor*riseFeet+1.);
}
inline double chargeForFlatFeet(double feet,PuttRange range) {
    constexpr double tap=.025;
    return std::pow(std::clamp((feet-tap)/(maxFlatPuttFeet(range)-tap),0.,1.),1./1.6);
}
inline double puttSpeed(double charge, PuttRange range) {
    // v^2 = 2 a d for the game's level-green rolling model.
    return std::sqrt(2.*properties(Surface::Green).rollDecel*flatPuttFeet(charge,range)*MetresPerFoot);
}
}
