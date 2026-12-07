#include "GolfConditions.h"
#include <cassert>
#include <iostream>
using namespace golf;
int main(){
    const Launch neutral{120,16,4200,3,180};
    const auto tee=applyLie(neutral,Surface::Tee);
    const auto fairway=applyLie(neutral,Surface::Fairway);
    const auto sand=applyLie(neutral,Surface::Bunker);
    const auto deep=applyLie(neutral,Surface::Woodland);
    assert(tee.mph==neutral.mph&&fairway.rpm==neutral.rpm);
    assert(sand.mph<deep.mph&&sand.elevation>tee.elevation&&sand.rpm<tee.rpm);
    assert(sand.axisDeg==tee.axisDeg&&sand.yawDeg==tee.yawDeg);
    const auto fromTee=relativeToAim({3,0,0},0), across=relativeToAim({3,0,0},90);
    assert(fromTee.forward==3&&fromTee.right==0);
    assert(std::abs(across.forward)<1e-12&&std::abs(across.right+3)<1e-12);
    const auto grade=gradePercent(unit({-.025,.015,1.}),0);
    assert(std::abs(grade.forward-2.5)<1e-12&&std::abs(grade.right+1.5)<1e-12);
    assert(gradePercent({1,0,0},0).forward==0);
    Air vacuum;vacuum.density=0;vacuum.spinDecay=0;
    Ball b=launch({0,0,1},{100,30,0,0,0});
    Vec v=b.vel;
    for(int i=0;i<240;++i)flight(b,vacuum);
    assert(norm(b.pos-(Vec{0,0,1}+v+Vec{0,0,-G/2}))<1e-9);
    assert(norm(b.vel-(v+Vec{0,0,-G}))<1e-9);
    Air air;
    auto left=launch({0,0,0},{120,17,6500,-15,0});
    auto right=launch({0,0,0},{120,17,6500,15,0});
    assert(acceleration(right.vel,right.spin,air).y>0);
    for(int i=0;i<480;++i){flight(left,air);flight(right,air);}
    assert(right.pos.y>0 && left.pos.y<0);
    assert(std::abs(right.pos.y+left.pos.y)<1e-9);
    assert(norm(right.spin)<6500*2*Pi/60);
    auto tail=launch({},{120,17,0,0,0}),head=tail;
    Air a=air;a.wind={10,0,0};Air h=air;h.wind={-10,0,0};
    for(int i=0;i<240;++i){flight(tail,a);flight(head,h);}
    assert(tail.pos.x>head.pos.x);
    Ball impactBall{{},{15,0,-8},{0,-100,0},Phase::Flight};
    auto rough=impactBall, fair=impactBall;
    impact(rough,{0,0,1},Surface::Rough);impact(fair,{0,0,1},Surface::Fairway);
    assert(fair.vel.z>rough.vel.z && rough.vel.z>0);
    auto bouncing=[](Surface surface,double into,double across=0.,double spin=0.){
        Ball shot{{},{across,0,-into},{0,-spin,0},Phase::Flight};
        impact(shot,{0,0,1},surface);
        return shot;
    };
    const double pathHop=bouncing(Surface::Path,12.,10.).vel.z;
    const double fairHop=bouncing(Surface::Fairway,12.,10.).vel.z;
    const double greenHop=bouncing(Surface::Green,12.,10.).vel.z;
    const double roughHop=bouncing(Surface::Rough,12.,10.).vel.z;
    const double sandHop=bouncing(Surface::Bunker,12.,10.).vel.z;
    assert(pathHop>fairHop && fairHop>greenHop && greenHop>roughHop && roughHop>sandHop);
    const auto skip=bouncing(Surface::Path,2.,20.);
    assert(skip.vel.x>18. && skip.phase==Phase::Flight);
    // A tiny hop settles instead of re-triggering contact.
    const auto tiny=bouncing(Surface::Green,.30,1.);
    assert(tiny.phase==Phase::Roll && std::abs(tiny.vel.z)<1e-12);
    const auto checked=bouncing(Surface::Green,13.,7.,410.);
    const auto release=bouncing(Surface::Green,13.,7.);
    assert(checked.vel.x+1.0<release.vel.x);
    assert(bouncing(Surface::Green,20.).vel.z/20.
        <bouncing(Surface::Green,5.).vel.z/5.);
    const auto energy=[](const Ball& state){
        return .5*dot(state.vel,state.vel)+.2*Radius*Radius*dot(state.spin,state.spin);
    };
    for(auto surface:{Surface::Path,Surface::Fairway,Surface::Green,Surface::Rough,Surface::Bunker})
        for(double into:{.3,4.,14.,28.})
            for(double across:{0.,3.,20.})
                for(double spin:{-800.,0.,800.}){
                    const Ball before{{},{across,0,-into},{0,-spin,0},Phase::Flight};
                    const auto after=bouncing(surface,into,across,spin);
                    assert(energy(after)<=energy(before)+1e-9);
                }
    const Vec bank=unit({-.31,0,1});
    Ball slopeBounce{{},{0,0,-11.},{},Phase::Flight};
    impact(slopeBounce,bank,Surface::Path);
    assert(dot(slopeBounce.vel,bank)>0. && slopeBounce.vel.x<0.);
    Ball green{{},{3,0,0},{},Phase::Roll};auto bunker=green;
    for(int i=0;i<240;++i){if(green.phase==Phase::Roll)roll(green,{0,0,1},Surface::Green);if(bunker.phase==Phase::Roll)roll(bunker,{0,0,1},Surface::Bunker);}
    assert(green.pos.x>bunker.pos.x && bunker.phase==Phase::Rest);
    Ball slope{{},{},{},Phase::Roll};roll(slope,unit({.2,0,1}),Surface::Green);
    assert(slope.vel.x>0);
    impact(fair,{0,0,1},Surface::Water);assert(fair.phase==Phase::Water && norm(fair.vel)==0);
    // Full flat course trajectory: credible order of magnitude, not calibration.
    auto shot=launch({0,0,Radius},{120,17,6500,0,0});double carry=0;
    for(int i=0;i<240*20;++i){
        if(shot.phase==Phase::Flight){flight(shot,air);if(shot.pos.z<=Radius){if(carry==0)carry=shot.pos.x;shot.pos.z=Radius;impact(shot,{0,0,1},Surface::Fairway);}}
        else if(shot.phase==Phase::Roll)roll(shot,{0,0,1},Surface::Fairway);
        else break;
    }
    assert(carry>90 && carry<220 && shot.phase==Phase::Rest);
    assert(shot.pos.x>=carry && shot.pos.x-carry<30);
    std::cout<<"7 iron carry "<<carry<<" m, total "<<shot.pos.x<<" m\n";
    std::cout<<"Golf physics tests passed\n";
}
