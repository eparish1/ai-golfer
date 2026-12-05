#include "GolfPutting.h"
#include <cassert>
#include <iostream>
#include <limits>

using namespace golf;
static double rollDistance(double speed, Vec n, double heading=0) {
    Ball b=putt({},speed,heading,n);
    for(int i=0;i<240*60 && b.phase==Phase::Roll;++i)roll(b,n,Surface::Green);
    assert(b.phase==Phase::Rest);
    return norm(b.pos)/MetresPerFoot;
}
int main(){
    const auto touch=PuttRange::Touch,lag=PuttRange::Lag;
    assert(defaultPuttRange(8.)==touch);
    assert(defaultPuttRange(16.)==lag);
    assert(puttChargeSeconds(touch)>puttChargeSeconds(lag));
    assert(flatPuttFeet(-1.,touch)==flatPuttFeet(std::numeric_limits<double>::quiet_NaN(),touch));
    assert(flatPuttFeet(2.,touch)==maxFlatPuttFeet(touch));
    assert(flatPuttFeet(1.,lag)==maxFlatPuttFeet(lag));
    assert(flatPuttFeet(.18,touch)<1. && flatPuttFeet(.5,touch)>3. && flatPuttFeet(.5,touch)<4.3);
    for(auto mode:{touch,lag}){
        double previous=0.;
        for(int i=0;i<=40;++i){
            double t=i/40.;
            double speed=puttSpeed(t,mode);
            assert(speed>previous && std::isfinite(speed));
            previous=speed;
            assert(std::abs(rollDistance(speed,{0,0,1})-flatPuttFeet(t,mode))<.01);
        }
    }
    const double speed=puttSpeed(.55,touch);
    assert(rollDistance(speed,unit({.025,0,1}))>rollDistance(speed,{0,0,1}));
    assert(rollDistance(speed,unit({-.025,0,1}))<rollDistance(speed,{0,0,1}));
    // The USGA-style flat roll in the existing physics remains 11.35 ft.
    assert(std::abs(rollDistance(6.4*MetresPerFoot,{0,0,1})-11.35)<.01);
    std::cout<<"Putting pace calibration, both ranges and unchanged green speed passed\n";
}
