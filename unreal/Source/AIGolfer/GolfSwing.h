#pragma once
#include <algorithm>
#include <cmath>

// Normalized, deterministic three-click swing calibration, independent of Unreal.
namespace golf {
constexpr double SnapSeconds=0.8;
constexpr double SnapWindow=0.20;
inline double snapError(double elapsed) {
    return std::clamp((elapsed-SnapSeconds)/SnapWindow,-1.,1.);
}
inline double snapCursor(double elapsed) {
    return std::clamp(1.-elapsed/(2.*SnapSeconds),0.,1.);
}
inline double strikeYaw(double error,bool putt) {
    return std::clamp(error,-1.,1.)*(putt?3.:8.);
}
inline double strikeAxis(double error) {
    return std::clamp(error,-1.,1.)*18.;
}
inline double strikeEfficiency(double error,bool putt) {
    const double e=std::clamp(error,-1.,1.);
    return 1.-(putt?.06:.16)*e*e;
}
}
