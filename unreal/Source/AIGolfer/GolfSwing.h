#pragma once
#include <algorithm>
#include <cmath>

// Normalized, deterministic three-click swing calibration, independent of Unreal.
namespace golf {
constexpr double SnapSeconds=.8; // time from 12 to 6 o'clock
constexpr double SwingLimit=1.12; // red overswing beyond 12
constexpr double FollowLimit=.16; // late impact past 6
constexpr double SnapTolerance=.16;
inline double swingCursor(double elapsed,double backswingSeconds) {
    const double turn=SwingLimit*backswingSeconds;
    return elapsed<=turn ? std::clamp(elapsed/backswingSeconds,0.,SwingLimit)
        : std::max(-FollowLimit,SwingLimit-(elapsed-turn)/SnapSeconds);
}
inline double swingEnd(double backswingSeconds) {
    return SwingLimit*backswingSeconds+(SwingLimit+FollowLimit)*SnapSeconds;
}
inline double snapError(double cursor) {
    return std::clamp(-cursor/SnapTolerance,-1.,1.);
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
