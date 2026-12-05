// Run from repository root: c++ -std=c++17 unreal/Tests/GolfSwingTest.cpp -o /tmp/golf-swing-test && /tmp/golf-swing-test
#include "../Source/AIGolfer/GolfSwing.h"
#include <cassert>
int main(){
    using namespace golf;
    constexpr double Back=1.4;
    const double Turn=SwingLimit*Back, Impact=Turn+SwingLimit*SnapSeconds;
    const auto near=[](double a,double b){return std::abs(a-b)<1e-10;};
    assert(near(swingCursor(0.,Back),0.));
    assert(near(swingCursor(Back,Back),1.));
    assert(near(swingCursor(Turn,Back),SwingLimit));
    assert(swingCursor(Turn-.01,Back)<SwingLimit);
    assert(swingCursor(Turn+.01,Back)<SwingLimit);
    assert(near(swingCursor(Impact,Back),0.));
    assert(near(snapError(swingCursor(Impact,Back)),0.));
    assert(snapError(swingCursor(Impact-.05,Back))<0.);
    assert(snapError(swingCursor(Impact+.05,Back))>0.);
    assert(near(swingCursor(swingEnd(Back),Back),-FollowLimit));
    assert(near(snapError(swingCursor(swingEnd(Back),Back)),1.));
    assert(near(swingCursor(swingEnd(Back)+1.,Back),-FollowLimit));
    // Release/power selection does not reset the gauge or interrupt its path.
    constexpr double PuttBack=2.88;
    const double PuttImpact=SwingLimit*(PuttBack+SnapSeconds);
    assert(near(swingCursor(PuttImpact,PuttBack),0.));
    assert(strikeYaw(-1.,false)==-8. && strikeYaw(1.,true)==3.);
    assert(strikeAxis(-1.)==-18. && strikeAxis(1.)==18.);
    assert(strikeEfficiency(0.,true)==1. && strikeEfficiency(0.,false)==1.);
    assert(strikeEfficiency(1.,true)>strikeEfficiency(1.,false));
    assert(strikeEfficiency(-.5,false)==strikeEfficiency(.5,false));
}
