#include "GolfBroadcast.h"
#include <cassert>
#include <iostream>

int main(){
    using namespace golf;
    using B=BroadcastBeat;
    using R=BroadcastRead;
    static_assert(recordingKey("hello")==0x4f9f2cabu);
    using Voice=BroadcastVoiceRoute;
    static_assert(broadcastVoiceRoute(false,true,false)==Voice::Silent);
    static_assert(broadcastVoiceRoute(false,false,false)==Voice::Silent);
    static_assert(broadcastVoiceRoute(true,true,true)==Voice::System);
    static_assert(broadcastVoiceRoute(true,false,true)==Voice::System);
    // A generated caption can fetch only audio for its own line, or stay
    // silent. Only a local caption can route to a prerecorded call.
    static_assert(broadcastVoiceRoute(true,true,false)==Voice::GeneratedVoice);
    static_assert(broadcastVoiceRoute(true,false,false)==Voice::LocalRecording);
    assert(std::string_view(readKey(BroadcastRead::Chip))=="read_chip");
    assert(std::string_view(beatKey(BroadcastBeat::PuttLeft))=="putt_left");
    assert(std::string_view(beatKey(BroadcastBeat::Fairway))=="fairway");
    assert(!isAICandidate(BroadcastBeat::Fairway));  // still local in Highlights

    BroadcastShot s;
    assert(classifyBeat(s)==B::Quiet);
    s.sand=true; s.strokes=2; s.par=4;
    assert(classifyBeat(s)==B::Sand && !isAICandidate(B::Sand));
    s.water=true;
    assert(classifyBeat(s)==B::Water && isAICandidate(B::Water));
    s={};
    s.green=true; s.leftFeet=4.; s.carryYards=45.; s.strokes=2;
    assert(classifyBeat(s)==B::Tight);
    s.carryYards=2.;
    assert(classifyBeat(s)==B::Green && !isAICandidate(B::Green));
    s.putt=true;
    assert(classifyBeat(s)==B::PuttClose);
    s.leftFeet=16.;
    assert(classifyBeat(s)==B::PuttLeft && !isAICandidate(B::PuttLeft));
    s.green=false;
    assert(classifyBeat(s)==B::PuttOffGreen);
    s={};
    s.fairway=true; s.carryYards=150.; s.strokes=1;
    assert(classifyBeat(s)==B::Fairway && !isAICandidate(B::Fairway));
    s.strokes=2;
    assert(classifyBeat(s)==B::Fairway);
    s.fairway=false; s.rough=true;
    assert(classifyBeat(s)==B::Rough && !isAICandidate(B::Rough));
    s.rough=false; s.woodland=true;
    assert(classifyBeat(s)==B::Woodland);
    s.woodland=false; s.path=true;
    assert(classifyBeat(s)==B::Path);
    s.path=false;
    assert(classifyBeat(s)==B::Settled);
    s={};
    s.holed=true; s.putt=true; s.startFeet=18.; s.par=4; s.strokes=4;
    assert(classifyBeat(s)==B::LongPutt);
    s.startFeet=3.;
    assert(classifyBeat(s)==B::Par && !isAICandidate(B::Par));
    s.strokes=3; assert(classifyBeat(s)==B::Birdie);
    s.strokes=2; assert(classifyBeat(s)==B::Eagle);
    s.strokes=1; assert(classifyBeat(s)==B::Ace);
    s.strokes=6; assert(classifyBeat(s)==B::Double);

    BroadcastAddress address;
    address.tee=true; address.par=3;
    assert(classifyRead(address)==R::TeeParThree);
    address.par=4;
    assert(classifyRead(address)==R::TeeLong);
    address.tee=false; address.fairway=true; address.feet=219.;
    assert(classifyRead(address)==R::FairwayApproach);
    address.feet=780.;
    assert(classifyRead(address)==R::FarFairway);
    address.sand=true;
    assert(classifyRead(address)==R::Sand);
    address.putt=true; address.feet=12.; address.riseInches=-2.7;
    assert(classifyRead(address)==R::PuttDownhill);
    address.riseInches=2.6;
    assert(classifyRead(address)==R::PuttUphill);
    address.feet=31.;
    assert(classifyRead(address)==R::PuttLag);
    address.feet=3.;
    assert(classifyRead(address)==R::PuttTap);

    BroadcastFlow flow;
    BroadcastResult result{};
    assert(!flow.mayRead(R::TeeLong,4.,true));
    assert(!flow.mayRead(R::TeeLong,4.5,true));
    assert(!flow.mayRead(R::TeeLong,5.,false)); // announcer already speaking
    assert(flow.mayRead(R::TeeLong,5.1,true));
    assert(!flow.mayRead(R::TeeLong,6.,true));
    assert(!flow.mayRead(R::None,6.1,true)); // cancel swing or leave the ball
    assert(!flow.mayRead(R::TeeParThree,9.,true)); // still one read for this shot
    flow.strike();
    assert(!flow.mayRead(R::TeeLong,12.,true)); // ball moving
    flow.settle({B::Fairway,1,1});
    flow.settle({B::Fairway,1,1}); // ignore repeated rest callback
    assert(!flow.popResult(false,result));
    assert(!flow.mayRead(R::FarFairway,13.,true));
    assert(!flow.mayRead(R::FarFairway,14.,true)); // result has priority
    assert(flow.popResult(true,result) && result.stroke==1 && result.beat==B::Fairway);
    assert(!flow.popResult(true,result));
    assert(!flow.mayRead(R::FairwayApproach,14.1,true)); // club/context changed
    assert(!flow.mayRead(R::FairwayApproach,14.4,true));
    assert(flow.mayRead(R::FairwayApproach,15.,true));

    assert(!flow.mayColor(R::FairwayApproach,16.0,true));
    assert(!flow.mayColor(R::PuttMiddle,20.,true));
    assert(!flow.mayColor(R::FairwayApproach,20.,false));
    assert(flow.mayColor(R::FairwayApproach,20.,true));
    assert(!flow.mayColor(R::FairwayApproach,25.,true));
    flow.strike(); flow.settle({B::PuttLeft,1,2});
    flow.strike(); flow.settle({B::PuttClose,1,3});
    flow.strike(); flow.settle({B::Bogey,1,4});
    assert(!flow.popResult(false,result));
    assert(flow.popResult(true,result) && result.beat==B::PuttLeft);
    assert(flow.popResult(true,result) && result.beat==B::PuttClose);
    assert(flow.popResult(true,result) && result.beat==B::Bogey);
    assert(!flow.popResult(true,result));
    flow={};
    assert(!flow.mayRead(R::TeeLong,16.,true));
    assert(flow.mayRead(R::TeeLong,17.,true));
    std::cout<<"Shot and address telemetry, one read and result per shot, queue timing and highlights passed\n";
}
