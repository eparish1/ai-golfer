#include "GolfShortGame.h"
#include <cassert>
#include <iostream>

using namespace golf;

struct Outcome { double carry=0., total=0., apex=0.; };
Outcome greenShot(Launch shot) {
    Ball b=launch({},shot);
    Outcome out;
    for(int i=0;i<4800 && b.phase!=Phase::Rest;++i) {
        if(b.phase==Phase::Flight) {
            const auto pre=b.pos;
            flight(b,{},Dt);
            out.apex=std::max(out.apex,b.pos.z);
            if(b.pos.z<=0.){
                const double t=pre.z/(pre.z-b.pos.z);
                b.pos=pre+(b.pos-pre)*t;
                if(out.carry==0.)out.carry=b.pos.x/Yard;
                impact(b,{0,0,1},Surface::Green);
            }
        }else roll(b,{0,0,1},Surface::Green);
    }
    assert(b.phase==Phase::Rest);
    out.total=b.pos.x/Yard;
    return out;
}

int main(){
    using C=ShortChoice; using S=ShortStyle;
    assert(shortStyle(C::Auto,Surface::Tee,16.,false,false)==S::Full);
    assert(shortStyle(C::Auto,Surface::Fairway,10.,false,true)==S::Chip);
    assert(shortStyle(C::Auto,Surface::Fairway,25.,false,true)==S::Pitch);
    assert(shortStyle(C::Auto,Surface::Rough,10.,false,true)==S::Pitch);
    assert(shortStyle(C::Auto,Surface::Bunker,43.,false,true)==S::Splash);
    assert(shortStyle(C::Auto,Surface::Bunker,51.,false,true)==S::Full);
    assert(shortStyle(C::Pitch,Surface::Bunker,51.,false,true)==S::Splash);
    assert(shortStyle(C::Full,Surface::Bunker,10.,false,true)==S::Full);
    assert(shortStyle(C::Chip,Surface::Green,3.,false,true)==S::Full);
    assert(shortStyle(C::Auto,Surface::Fairway,4.,true,true)==S::Full);
    for(auto style:{S::Chip,S::Pitch,S::Splash}){
        for(auto lie:{Surface::Fairway,Surface::Rough,Surface::Bunker}){
            const auto p=shortProfile(style,lie);
            const auto light=shortLaunch(p,0.,0.);
            auto previous=0.;
            for(int i=0;i<=20;++i){
                const double power=i*.05;
                const double carry=shortCarry(p,power);
                const auto shot=shortLaunch(p,power,0.);
                assert(std::abs(shortCharge(p,carry)-power)<1e-10);
                assert(std::abs(levelCarry(shot)/Yard-carry)<.04);
                assert(carry>previous);
                assert(shot.mph>=light.mph);
                previous=carry;
            }
            assert(light.mph>0.);
            assert(shortCarry(p,-1.)==p.minYards && shortCarry(p,2.)==p.maxYards);
        }
    }
    const auto pChip=shortProfile(S::Chip,Surface::Fairway);
    const auto pPitch=shortProfile(S::Pitch,Surface::Fairway);
    const auto pSplash=shortProfile(S::Splash,Surface::Bunker);
    const auto chip=greenShot(shortLaunch(pChip,shortCharge(pChip,8.),0.));
    const auto pitch=greenShot(shortLaunch(pPitch,shortCharge(pPitch,8.),0.));
    const auto splash=greenShot(shortLaunch(pSplash,shortCharge(pSplash,8.),0.));
    assert(std::abs(chip.carry-8.)<.05 && std::abs(pitch.carry-8.)<.05 && std::abs(splash.carry-8.)<.05);
    assert(chip.apex<pitch.apex && pitch.apex<splash.apex);
    assert(chip.total>pitch.total+3. && pitch.total>splash.total+.3);
    const auto touch=greenShot(shortLaunch(pChip,0.,0.));
    assert(touch.total<3. && touch.total>.5);
    std::cout<<"Matched 8-yard carry, projected flat-green rollouts (yd): chip "
             <<chip.total-chip.carry<<", pitch "<<pitch.total-pitch.carry<<", splash "
             <<splash.total-splash.carry<<'\n';
}
