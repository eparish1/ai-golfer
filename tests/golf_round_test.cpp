#include "GolfPhysics.h"
#include "GolfRound.h"
#include <cassert>
#include <iostream>
using namespace golf;

int main(){
    constexpr std::array<int,Round::Count> pars{4,4,3,5,4,5,3,4,4};
    Round round;
    assert(!round.start({4,4,3,5,4,5,3,4,6}));
    assert(round.start(pars)&&round.totalPar()==36&&round.hole()==10);
    assert(!round.next()&&!round.holeOut()&&!round.penalty());
    // Simulate a nine-hole loop: one approach, one actually holed putt,
    // and one stroke-and-distance replay halfway through.
    for(int hole=10;hole<=18;++hole){
        assert(round.hole()==hole&&round.strokes==0&&round.phase==RoundPhase::Playing);
        assert(round.strike());
        if(hole==14){
            Ball hazard{};
            impact(hazard,{0,0,1},Surface::Water);
            assert(hazard.phase==Phase::Water&&round.penalty()&&round.penalties==1);
            assert(round.strike());
        }
        assert(round.strike());
        Ball b=putt({0,0,Radius},1.10,0,{0,0,1});
        const Vec cup{1.0,0,0};
        bool captured=false;
        for(int j=0;j<480&&b.phase==Phase::Roll;++j){
            const Vec prev=b.pos;
            const double speed=norm(b.vel);
            roll(b,{0,0,1},Surface::Green);
            if(capturesCup(prev,b.pos,cup,speed)){captured=true;break;}
        }
        assert(captured&&round.holeOut());
        assert(!round.strike()&&!round.penalty()&&!round.holeOut());
        assert(round.scores[hole-10]==(hole==14?4:2));
        if(hole<18){assert(round.phase==RoundPhase::Holed&&round.next());}
    }
    assert(round.phase==RoundPhase::Finished&&!round.next());
    assert(round.total()==20&&round.completedPar()==36);
    const Vec pin{};
    assert(capturesCup({-.06,0,Radius},{.06,0,Radius},pin,.9));  // swept crossing
    assert(!capturesCup({-.06,.08,Radius},{.06,.08,Radius},pin,.9)); // misses edge
    assert(!capturesCup({-.06,0,Radius},{.06,0,Radius},pin,3.)); // too fast
    assert(!capturesCup({-.06,0,1},{.06,0,1},pin,.9)); // flying above
    assert(!capturesCup({-.3,0,Radius},{-.2,0,Radius},pin,.9)); // not reached
    const auto sloped=unit({.13,.06,1});
    const Ball onSlope=putt({0,0,Radius},1.,30,sloped);
    assert(std::abs(dot(onSlope.vel,sloped))<1.e-12);
    assert(round.start(pars)&&round.hole()==10&&round.total()==0);
    assert(round.start(pars,1) && round.hole()==1);
    assert(!round.selectHole(10));
    for(int hole=1;hole<=9;++hole){
        assert(round.hole()==hole&&round.strike()&&round.holeOut());
        if(hole<9)assert(round.next());
    }
    assert(round.phase==RoundPhase::Finished && !round.next() && round.total()==9);
    assert(round.start(round.pars,1) && round.pars==pars);
    std::cout<<"Nine-hole progression, scoring, hazard penalty, and cup capture passed\n";
}
