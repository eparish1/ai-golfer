#pragma once
#include <algorithm>
#include <cmath>

namespace golf {

// A two-foot lattice, sampled twice per interval to follow surface curvature.
// The origin is the lie; +forward always points toward the cup, not the camera.
struct GreenGrid {
    static constexpr double SpacingCm=60.96;
    static constexpr double SampleCm=SpacingCm*.5;
    static constexpr int Left=-8, Right=8, Back=-2, MaxFront=34;
    static constexpr int Width=Right-Left+1;
    int front=0;
    static GreenGrid forPutt(double distanceCm) {
        return {int(std::ceil(std::clamp(distanceCm+SpacingCm,4.*SpacingCm,
                                        MaxFront*SampleCm)/SampleCm))};
    }
    int index(int forward,int across) const { return (forward-Back)*Width+across-Left; }
    int size() const { return (front-Back+1)*Width; }
    static bool drawsAcross(int forward) { return forward%2==0; }
    static bool drawsForward(int across) { return across%2==0; }
};

// One complete trip between flashes; points farther apart for steeper breaks.
inline double greenBeadOffset(double time,double grade){
    const double rate=std::clamp(5.*grade,.13,.62);
    const double phase=time*rate-std::floor(time*rate);
    return (phase-.5)*GreenGrid::SpacingCm*.8;
}

} // namespace golf
