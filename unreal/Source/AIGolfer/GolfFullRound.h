#pragma once
#include "GolfRound.h"

namespace golf {
// A session's scorecard is independent of the currently loaded landscape.
struct FullRound {
    static constexpr int Count=18;
    static constexpr int Turn=9;
    std::array<int,Count> pars{},scores{};
    int posted=0;

    bool enterNine(Round& round,const std::array<int,Round::Count>& setup,int first) {
        if(first!=1 && first!=10)return false;
        const int last=first+int(Round::Count)-1;
        const int next=posted+1;
        if(next<first || next>last)return false;
        for(std::size_t j=0;j<setup.size();++j){
            const int h=first-1+int(j);
            if(setup[j]<3 || setup[j]>5 || (pars[h] && pars[h]!=setup[j]))return false;
        }
        if(!round.start(setup,first) || !round.selectHole(next))return false;
        for(std::size_t j=0;j<setup.size();++j){
            const int h=first-1+int(j);
            pars[h]=setup[j];
            round.scores[j]=scores[h];
        }
        return true;
    }
    bool post(const Round& round) {
        if(round.phase==RoundPhase::Playing || round.index>=Round::Count || posted>=Count ||
           round.hole()!=posted+1 || round.strokes<=0 || round.strokes>10000 ||
           !pars[posted] || round.pars[round.index]!=pars[posted] ||
           round.strokes!=round.scores[round.index])return false;
        scores[posted++]=round.strokes;
        return true;
    }
    bool atTurn() const {return posted==Turn;}
    bool complete() const {return posted==Count;}
    int strokes(int first=1,int last=18) const {
        int n=0;
        for(int h=first;h<=last;++h)n+=scores[h-1];
        return n;
    }
    int completedPar(int first=1,int last=18) const {
        int n=0;
        for(int h=first;h<=last;++h)if(scores[h-1])n+=pars[h-1];
        return n;
    }
};
}
