#pragma once
// Highlight selection does not depend on Unreal or a service response.
#include <cmath>
#include <cstdint>
#include <string_view>

namespace golf {
constexpr std::uint32_t recordingKey(std::string_view line) {
    std::uint32_t h=2166136261u;
    for(unsigned char c:line)h=(h^c)*16777619u;
    return h;
}
enum class BroadcastBeat { Quiet, Fairway, Green, Water, Out, Sand, Tight, LongPutt, Ace, Eagle, Birdie, Par, Bogey, Double };
struct BroadcastShot {
    bool holed=false, putt=false, water=false, out=false, sand=false, green=false;
    double startFeet=0., leftFeet=0., carryYards=0.;
    int strokes=0, par=0;
    bool fairway=false;
};
inline BroadcastBeat classifyBeat(const BroadcastShot& s) {
    if(s.holed && s.strokes>0 && s.par>=3 && s.par<=5) {
        if(s.strokes==1)return BroadcastBeat::Ace;
        if(s.strokes<=s.par-2)return BroadcastBeat::Eagle;
        if(s.putt && s.startFeet>=15.)return BroadcastBeat::LongPutt;
        if(s.strokes==s.par-1)return BroadcastBeat::Birdie;
        if(s.strokes==s.par)return BroadcastBeat::Par;
        if(s.strokes==s.par+1)return BroadcastBeat::Bogey;
        return BroadcastBeat::Double;
    }
    if(s.water)return BroadcastBeat::Water;
    if(s.out)return BroadcastBeat::Out;
    if(s.sand)return BroadcastBeat::Sand;
    if(s.green && !s.putt && s.carryYards>=15. && s.leftFeet<=5.)return BroadcastBeat::Tight;
    if(s.green && !s.putt)return BroadcastBeat::Green;
    if(s.fairway && !s.putt && s.strokes==1 && s.carryYards>=75.)return BroadcastBeat::Fairway;
    return BroadcastBeat::Quiet;
}
inline const char* beatKey(BroadcastBeat b) {
    switch(b){
    case BroadcastBeat::Water:return "water";
    case BroadcastBeat::Out:return "out";
    case BroadcastBeat::Sand:return "sand";
    case BroadcastBeat::Tight:return "tight";
    case BroadcastBeat::LongPutt:return "long_putt";
    case BroadcastBeat::Ace:return "ace";
    case BroadcastBeat::Eagle:return "eagle";
    case BroadcastBeat::Birdie:return "birdie";
    case BroadcastBeat::Par:return "par";
    case BroadcastBeat::Bogey:return "bogey";
    case BroadcastBeat::Double:return "double";
    default:return "";
    }
}
inline bool isAICandidate(BroadcastBeat b) {
    return b!=BroadcastBeat::Fairway && b!=BroadcastBeat::Green && b!=BroadcastBeat::Quiet && b!=BroadcastBeat::Sand &&
           b!=BroadcastBeat::Par && b!=BroadcastBeat::Bogey;
}
}
