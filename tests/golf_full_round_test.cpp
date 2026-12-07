#include "GolfFullRound.h"
#include <cassert>
#include <iostream>
#include <string_view>

int main() {
    using namespace golf;
    constexpr std::array<int,Round::Count> frontPar{4,5,4,3,4,3,4,5,4};
    constexpr std::array<int,Round::Count> backPar{4,4,3,5,4,5,3,4,4};
    FullRound card;
    Round player;
    assert(!card.enterNine(player,backPar,10));
    assert(card.enterNine(player,frontPar,1) && player.hole()==1);
    assert(!card.post(player));
    assert(scoreToPar(player,&card).relative==0 && scoreToPar(player).holes==0);
    Round standalone;
    assert(standalone.start(frontPar,1));
    for(int i=0;i<3;++i)assert(standalone.strike());
    assert(scoreToPar(standalone).relative==0 && scoreToPar(standalone).holes==0);
    assert(standalone.holeOut());
    assert(scoreToPar(standalone).relative==-1 && scoreToPar(standalone).holes==1);
    for(int hole=1;hole<=9;++hole){
        assert(player.hole()==hole);
        for(int stroke=0;stroke<frontPar[hole-1];++stroke)assert(player.strike());
        if(hole==2)assert(player.penalty());
        assert(player.holeOut() && card.post(player) && !card.post(player));
        if(hole<9)assert(player.next());
    }
    assert(card.atTurn() && card.strokes()==37 && card.completedPar()==36);
    auto copy=card; // equivalent to GameInstance state kept across OpenLevel
    Round back;
    assert(!copy.enterNine(back,frontPar,1));
    assert(copy.enterNine(back,backPar,10) && back.hole()==10);
    assert(copy.scores[1]==6 && copy.strokes(1,9)==37);
    assert(scoreToPar(back,&copy).relative==1 && scoreToPar(back,&copy).holes==9);
    assert(scoreToPar(back).relative==0 && scoreToPar(back).holes==0);
    for(int hole=10;hole<=18;++hole){
        assert(back.hole()==hole);
        for(int stroke=0;stroke<backPar[hole-10];++stroke)assert(back.strike());
        assert(back.holeOut() && copy.post(back));
        if(hole<18)assert(back.next());
    }
    assert(copy.complete() && copy.strokes()==73 && copy.completedPar()==72 && copy.strokes(10,18)==36);
    assert(!copy.enterNine(back,backPar,10) && !copy.enterNine(back,frontPar,1));
    assert(card.posted==9 && card.strokes()==37);
    copy={}; // confirmed replay when the new front map opens
    assert(copy.enterNine(player,frontPar,1) && copy.strokes()==0);

    // Recovery within a nine can rehydrate the published holes in a fresh pawn.
    assert(player.strike() && player.holeOut() && copy.post(player));
    Round reload;
    assert(copy.enterNine(reload,frontPar,1) && reload.hole()==2 && reload.scores[0]==1);
    auto changedPar=frontPar;
    changedPar[0]=5;
    assert(!copy.enterNine(reload,changedPar,1));
    assert(copy.posted==1 && copy.pars[0]==4);
    // Pebble’s turn and replay use separate maps, even if the Augusta back map flag is set.
    assert(std::string_view(fullRoundDestination(true,false,false))=="/Game/Maps/PebbleBeachBackNine");
    assert(std::string_view(fullRoundDestination(true,false,true))=="/Game/Maps/PebbleBeachBackNine");
    assert(std::string_view(fullRoundDestination(true,true,false))=="/Game/Maps/PebbleBeachFrontNine");
    assert(std::string_view(fullRoundDestination(false,false,false))=="/Game/Maps/AugustaBackNineSmooth");
    assert(std::string_view(fullRoundDestination(false,false,true))=="/Game/Maps/AugustaBackNine");
    assert(std::string_view(fullRoundDestination(false,true,true))=="/Game/Maps/AugustaFrontNine");
    constexpr std::array<int,Round::Count> pebbleFront{4,5,4,4,3,5,3,4,4};
    constexpr std::array<int,Round::Count> pebbleBack{4,4,3,4,5,4,4,3,5};
    FullRound pebble;
    assert(pebble.enterNine(player,pebbleFront,1));
    for(int hole=1;hole<=9;++hole){
        for(int s=0;s<pebbleFront[hole-1];++s)assert(player.strike());
        if(hole==7)assert(player.penalty());
        assert(player.holeOut() && pebble.post(player));
        if(hole<9)assert(player.next());
    }
    assert(pebble.atTurn() && pebble.enterNine(back,pebbleBack,10));
    assert(back.hole()==10 && pebble.scores[6]==4 && scoreToPar(back,&pebble).relative==1);
    for(int hole=10;hole<=18;++hole){
        for(int s=0;s<pebbleBack[hole-10]-(hole==12);++s)assert(back.strike());
        assert(back.holeOut() && pebble.post(back));
        if(hole<18)assert(back.next());
    }
    assert(pebble.complete() && pebble.completedPar()==72 && scoreToPar(back,&pebble).relative==0);
    std::cout<<"Augusta and Pebble full-round scoring, map handoff, penalty retention and replay passed\n";
}
