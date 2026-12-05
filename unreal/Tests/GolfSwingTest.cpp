// Run from repository root: c++ -std=c++17 unreal/Tests/GolfSwingTest.cpp -o /tmp/golf-swing-test && /tmp/golf-swing-test
#include "../Source/AIGolfer/GolfSwing.h"
#include <cassert>
int main(){
    using namespace golf;
    assert(snapCursor(0.)==1.);
    assert(snapCursor(SnapSeconds)==.5);
    assert(snapCursor(2.*SnapSeconds)==0.);
    assert(snapError(SnapSeconds)==0.);
    assert(snapError(0.)==-1. && snapError(2.*SnapSeconds)==1.);
    assert(snapError(SnapSeconds-.1)<0. && snapError(SnapSeconds+.1)>0.);
    assert(strikeYaw(-1.,false)==-8. && strikeYaw(1.,true)==3.);
    assert(strikeAxis(-1.)==-18. && strikeAxis(1.)==18.);
    assert(strikeEfficiency(0.,true)==1. && strikeEfficiency(0.,false)==1.);
    assert(strikeEfficiency(1.,true)>strikeEfficiency(1.,false));
    assert(strikeEfficiency(-.5,false)==strikeEfficiency(.5,false));
}
