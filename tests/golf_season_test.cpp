#include "GolfSeason.h"
#include "GolfPhysics.h"
#include <cassert>
#include <iostream>

int main(){
    using namespace golf;
    constexpr std::array<int,Round::Count> pars{4,4,3,5,4,5,3,4,4};
    Season season, resumed;
    Round round;
    assert(!season.newSeason() && season.played()==0);
    assert(!season.restoreRound(round,pars,3));
    assert(!season.restoreRound(round,pars,1));
    assert(season.restoreRound(round,pars,0));
    assert(round.selectHole(12)&&round.strike()&&round.holeOut());
    assert(!season.recordHole(0,round)); // no jumping ahead
    for(std::size_t i=0;i<Season::Holes;++i){
        const auto event=i/Round::Count, hole=i%Round::Count;
        assert(season.resumeEvent()==event && season.played()==i);
        assert(season.restoreRound(round,pars,event));
        assert(round.index==hole && round.phase==RoundPhase::Playing);
        assert(season.restoreRound(round,round.pars,event)); // aliases receiver
        const int score=pars[hole]+(i==0?1:0);
        for(int shot=0;shot<score;++shot)assert(round.strike());
        assert(round.holeOut());
        assert(season.recordHole(event,round));
        assert(!season.recordHole(event,round)); // duplicate callback
        assert(Season::decode(season.encode(),resumed));
        assert(resumed.scores==season.scores && resumed.bestSeason==season.bestSeason);
        const auto board=season.standings(pars);
        for(std::size_t j=1;j<board.size();++j)assert(board[j-1].toPar<=board[j].toPar);
        for(const auto& row:board){
            if(row.entrant==0)assert(row.toPar==1);
            else{
                int sum=0;
                for(std::size_t slot=0;slot<=i;++slot)
                    sum+=Season::opponentStrokes(row.entrant,slot,pars[slot%pars.size()])-pars[slot%pars.size()];
                assert(row.toPar==sum); // posted holes only
            }
        }
    }
    for(std::size_t event=0;event<SeasonEvents.size();++event){
        const auto card=season.standings(pars,event);
        for(const auto& row:card)if(row.entrant==0)assert(row.toPar==(event==0?1:0));
    }
    assert(season.complete() && season.bestSeason==109);
    assert(resumed.restoreRound(round,pars,2)&&round.phase==RoundPhase::Finished&&round.total()==36);
    assert(season.newSeason() && season.bestSeason==109 && season.played()==0);
    assert(Season::decode(season.encode(),resumed)&&resumed.bestSeason==109 && resumed.resumeEvent()==0);
    const auto saved=resumed.encode();
    assert(!Season::decode("unknown "+saved,resumed));
    assert(!Season::decode(saved+"stray",resumed));
    assert(!Season::decode(saved.substr(0,saved.size()/2),resumed));
    auto broken=saved;
    *std::find_if(broken.rbegin(),broken.rend(),[](char c){return c=='0';})='4';
    assert(!Season::decode(broken,resumed)); // nonzero score after a gap
    assert(resumed.encode()==saved); // bad inputs leave last valid state alone
    // Lie-height wind agrees with the HUD; drift increases up in the wind.
    Air steady{1.225,{0,4,0},.08};
    Air shear=steady;
    shear.windShear=.45;
    shear.windReferenceZ=32.;
    assert(windAtHeight(shear,32.).y==4. && windAtHeight(shear,0.).y==4.);
    assert(windAtHeight(shear,44.).y>4. && windAtHeight(shear,132.).y<5.8);
    auto a=launch({0,0,32.},{120,17,6000,0,0}), b=a;
    for(int i=0;i<480;++i){flight(a,steady);flight(b,shear);}
    assert(b.pos.y>a.pos.y+.1);
    std::cout<<"27 holes, standings, event progression, restart, replay and bad saves passed\n";
}
