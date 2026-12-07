#pragma once
// Highlight selection does not depend on Unreal or a service response.
#include <cmath>
#include <cstdint>
#include <deque>
#include <string_view>

namespace golf {
constexpr std::uint32_t recordingKey(std::string_view line) {
    std::uint32_t h=2166136261u;
    for(unsigned char c:line)h=(h^c)*16777619u;
    return h;
}
// A recording may only accompany its own local line. Once we show a
// generated line, a missing matching voice means captions only.
enum class BroadcastVoiceRoute { Silent, System, LocalRecording, GeneratedVoice };
constexpr BroadcastVoiceRoute broadcastVoiceRoute(bool spoken,bool generated,bool liveStarted) {
    if(!spoken)return BroadcastVoiceRoute::Silent;
    if(liveStarted)return BroadcastVoiceRoute::System;
    return generated?BroadcastVoiceRoute::GeneratedVoice:BroadcastVoiceRoute::LocalRecording;
}
enum class BroadcastBeat { Quiet, Fairway, Green, Water, Out, Sand, Tight, LongPutt, Ace, Eagle, Birdie, Par, Bogey, Double, PuttClose, PuttLeft, PuttOffGreen, Rough, Woodland, Path, Settled };
struct BroadcastShot {
    bool holed=false, putt=false, water=false, out=false, sand=false, green=false;
    double startFeet=0., leftFeet=0., carryYards=0.;
    int strokes=0, par=0;
    bool fairway=false,rough=false,woodland=false,path=false;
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
    if(s.strokes<=0)return BroadcastBeat::Quiet;
    if(s.putt && !s.green)return BroadcastBeat::PuttOffGreen;
    if(s.putt)return s.leftFeet<=4. ? BroadcastBeat::PuttClose : BroadcastBeat::PuttLeft;
    if(s.green && s.carryYards>=15. && s.leftFeet<=5.)return BroadcastBeat::Tight;
    if(s.green)return BroadcastBeat::Green;
    if(s.fairway)return BroadcastBeat::Fairway;
    if(s.rough)return BroadcastBeat::Rough;
    if(s.woodland)return BroadcastBeat::Woodland;
    if(s.path)return BroadcastBeat::Path;
    return BroadcastBeat::Settled;
}
inline const char* beatKey(BroadcastBeat b) {
    switch(b){
    case BroadcastBeat::Fairway:return "fairway";
    case BroadcastBeat::Green:return "green";
    case BroadcastBeat::PuttClose:return "putt_close";
    case BroadcastBeat::PuttLeft:return "putt_left";
    case BroadcastBeat::PuttOffGreen:return "putt_off_green";
    case BroadcastBeat::Rough:return "rough";
    case BroadcastBeat::Woodland:return "woodland";
    case BroadcastBeat::Path:return "path";
    case BroadcastBeat::Settled:return "settled";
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
    switch (b) {
        case BroadcastBeat::Water: case BroadcastBeat::Out: case BroadcastBeat::Tight:
        case BroadcastBeat::LongPutt: case BroadcastBeat::Ace: case BroadcastBeat::Eagle:
        case BroadcastBeat::Birdie: case BroadcastBeat::Double: return true;
        default: return false;
    }
}

enum class BroadcastRead {
    None, TeeLong, TeeParThree, FairwayApproach, FarFairway, Sand, Recovery,
    Chip, Pitch, PuttTap, PuttLag, PuttUphill, PuttDownhill, PuttMiddle
};
inline const char* readKey(BroadcastRead context) {
    switch(context) {
        case BroadcastRead::TeeLong:return "read_tee";
        case BroadcastRead::TeeParThree:return "read_par_three";
        case BroadcastRead::FairwayApproach:return "read_approach";
        case BroadcastRead::FarFairway:return "read_far_fairway";
        case BroadcastRead::Sand:return "read_sand";
        case BroadcastRead::Recovery:return "read_recovery";
        case BroadcastRead::Chip:return "read_chip";
        case BroadcastRead::Pitch:return "read_pitch";
        case BroadcastRead::PuttTap:return "read_tap";
        case BroadcastRead::PuttLag:return "read_lag";
        case BroadcastRead::PuttUphill:return "read_uphill";
        case BroadcastRead::PuttDownhill:return "read_downhill";
        case BroadcastRead::PuttMiddle:return "read_putt";
        default:return "";
    }
}
struct BroadcastAddress {
    bool tee=false,putt=false,sand=false,fairway=false,chip=false,pitch=false;
    double feet=0., riseInches=0.;
    int par=0;
};
inline BroadcastRead classifyRead(const BroadcastAddress& a) {
    if(a.putt) {
        if(a.feet<=4.)return BroadcastRead::PuttTap;
        if(a.feet>=23.)return BroadcastRead::PuttLag;
        if(a.riseInches>=2.5)return BroadcastRead::PuttUphill;
        if(a.riseInches<=-2.5)return BroadcastRead::PuttDownhill;
        return BroadcastRead::PuttMiddle;
    }
    if(a.sand)return BroadcastRead::Sand;
    if(a.chip)return BroadcastRead::Chip;
    if(a.pitch)return BroadcastRead::Pitch;
    if(a.tee)return a.par==3?BroadcastRead::TeeParThree:BroadcastRead::TeeLong;
    if(a.fairway)return a.feet>720.?BroadcastRead::FarFairway:BroadcastRead::FairwayApproach;
    return BroadcastRead::Recovery;
}
struct BroadcastResult {
    BroadcastBeat beat;
    int hole,stroke;
    int feetToCup=-1;
};
struct BroadcastFlow {
    bool flying=false,read=false,colorPlayed=false;
    double readAt=0.;
    BroadcastRead candidate=BroadcastRead::None, readContext=BroadcastRead::None;
    double candidateAt=0.;
    std::deque<BroadcastResult> results;

    void strike() {
        flying=true;
        read=false;
        candidate=BroadcastRead::None;
    }
    void settle(BroadcastResult result) {
        if(!flying)return;
        flying=false;
        candidate=BroadcastRead::None;
        if(result.beat!=BroadcastBeat::Quiet)results.push_back(result);
    }
    bool popResult(bool channelReady, BroadcastResult& out) {
        if(!channelReady || results.empty())return false;
        out=results.front();
        results.pop_front();
        return true;
    }
    bool mayRead(BroadcastRead context, double now, bool channelReady) {
        if(flying || read || context==BroadcastRead::None) {
            candidate=BroadcastRead::None;
            return false;
        }
        if(candidate!=context) {
            candidate=context;
            candidateAt=now;
            return false;
        }
        if(!channelReady || !results.empty() || now-candidateAt<.8)return false;
        read=true;
        readAt=now;
        readContext=context;
        return true;
    }
    bool mayColor(BroadcastRead context,double now,bool channelReady) {
        // Once per hole, and only if the player lingers over an approach.
        // Routine putting and tee shots don't need a second voice beat.
        if(flying || !read || colorPlayed || !channelReady || !results.empty()
            || now-readAt<3.5 || context!=readContext)return false;
        switch(context){
        case BroadcastRead::FairwayApproach: case BroadcastRead::FarFairway:
        case BroadcastRead::Sand: case BroadcastRead::Recovery:
        case BroadcastRead::Pitch: case BroadcastRead::Chip:
            colorPlayed=true;
            return true;
        default:return false;
        }
    }
};
}
