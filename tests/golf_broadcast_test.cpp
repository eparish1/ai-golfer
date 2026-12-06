#include "GolfBroadcast.h"
#include <cassert>
#include <iostream>

int main(){
    using namespace golf;
    using B=BroadcastBeat;
    static_assert(recordingKey("hello")==0x4f9f2cabu);
    BroadcastShot s;
    assert(classifyBeat(s)==B::Quiet);
    s.sand=true;
    assert(classifyBeat(s)==B::Sand && !isAICandidate(B::Sand));
    s.water=true;
    assert(classifyBeat(s)==B::Water && isAICandidate(B::Water));
    s={};
    s.green=true; s.leftFeet=4.; s.carryYards=45.;
    assert(classifyBeat(s)==B::Tight);
    s.carryYards=2.;
    assert(classifyBeat(s)==B::Green && !isAICandidate(B::Green));
    s.putt=true;
    assert(classifyBeat(s)==B::Quiet);
    s={};
    s.fairway=true; s.carryYards=150.; s.strokes=1;
    assert(classifyBeat(s)==B::Fairway && !isAICandidate(B::Fairway));
    s.strokes=2;
    assert(classifyBeat(s)==B::Quiet);
    s={};
    s.holed=true; s.putt=true; s.startFeet=18.; s.par=4; s.strokes=4;
    assert(classifyBeat(s)==B::LongPutt);
    s.startFeet=3.;
    assert(classifyBeat(s)==B::Par && !isAICandidate(B::Par));
    s.strokes=3; assert(classifyBeat(s)==B::Birdie);
    s.strokes=2; assert(classifyBeat(s)==B::Eagle);
    s.strokes=1; assert(classifyBeat(s)==B::Ace);
    s.strokes=6; assert(classifyBeat(s)==B::Double);
    std::cout<<"Shot telemetry, quiet gating and API highlight selection passed\n";
}
