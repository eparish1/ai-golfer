#pragma once
// Offline season and simulated field. No network or Unreal dependency.
#include "GolfRound.h"
#include <algorithm>
#include <array>
#include <cstdint>
#include <sstream>
#include <string>

namespace golf {
struct SeasonEvent {
    const char* name;
    const char* conditions;
    double windX, windY; // m/s in course coordinates
    double shear;
};
inline constexpr std::array<SeasonEvent,3> SeasonEvents{{
    {"Camellia Open","Light breeze",1.3,-0.9,.25},
    {"Amen Corner Invitational","Strong wind, faster aloft",-2.0,4.7,.45},
    {"Sunday Finale","Steady west wind",4.0,0.8,.35},
}};
inline constexpr std::array<const char*,6> SeasonField{{
    "You","Mara Ellis","Nico Vale","June Adler","Theo Mercer","Avery Sato",
}};

struct Season {
    static constexpr std::size_t Holes=SeasonEvents.size()*Round::Count;
    static constexpr int MaxHoleScore=10000;
    std::array<int,Holes> scores{};
    int bestSeason=0;

    std::size_t played() const {
        return std::size_t(std::find(scores.begin(),scores.end(),0)-scores.begin());
    }
    bool complete() const { return played()==Holes; }
    int total() const {
        int sum=0;
        for(int score:scores)sum+=score;
        return sum;
    }
    std::size_t resumeEvent() const {
        return std::min(played()/Round::Count,SeasonEvents.size()-1);
    }
    bool restoreRound(Round& round,const std::array<int,Round::Count>& pars,std::size_t event) const {
        if(event>=SeasonEvents.size() || event>resumeEvent())return false;
        const auto setup=pars; // pars may alias the round being replaced
        if(!round.start(setup))return false;
        const auto first=scores.begin()+event*Round::Count;
        std::copy_n(first,Round::Count,round.scores.begin());
        const auto next=std::find(round.scores.begin(),round.scores.end(),0);
        if(next==round.scores.end()){
            round.index=Round::Count-1;
            round.strokes=round.scores.back();
            round.phase=RoundPhase::Finished;
        }else round.index=std::size_t(next-round.scores.begin());
        return true;
    }
    bool recordHole(std::size_t event,const Round& round) {
        if(event>=SeasonEvents.size() || round.phase==RoundPhase::Playing ||
           round.index>=Round::Count || round.strokes<1 || round.strokes>MaxHoleScore ||
           round.scores[round.index]!=round.strokes)return false;
        const std::size_t slot=event*Round::Count+round.index;
        if(slot!=played() || slot>=Holes)return false;
        // Require the event card to match the already posted holes exactly.
        for(std::size_t i=0;i<round.index;++i)
            if(round.scores[i]!=scores[event*Round::Count+i])return false;
        scores[slot]=round.strokes;
        if(complete() && (!bestSeason || total()<bestSeason))bestSeason=total();
        return true;
    }
    bool newSeason() {
        if(!complete())return false;
        scores.fill(0);
        return true;
    }
    static int opponentStrokes(std::size_t entrant,std::size_t slot,int par) {
        // Stable fictional cards. Opponents never see the player's score.
        std::uint32_t seed=std::uint32_t(entrant)*195341u+std::uint32_t(slot)*169087u+7843u;
        seed^=seed>>16; seed*=0x7feb352du; seed^=seed>>15; seed*=0x846ca68bu; seed^=seed>>16;
        const unsigned roll=seed%100u;
        const unsigned birdie=25u-unsigned(entrant)*3u;
        const unsigned bogey=13u+unsigned(entrant)*4u+unsigned(slot/Round::Count)*3u;
        return std::max(1,par+(roll<3u?-2:roll<birdie?-1:roll>=97u?2:roll>=100u-bogey?1:0));
    }
    struct Standing { std::size_t entrant; int toPar; };
    using Board=std::array<Standing,SeasonField.size()>;
    Board standings(const std::array<int,Round::Count>& pars,
                    std::size_t event=SeasonEvents.size()) const {
        Board board{};
        const bool specific=event<SeasonEvents.size();
        const std::size_t first=specific?event*Round::Count:0;
        const std::size_t through=specific?std::min(played(),first+Round::Count):played();
        for(std::size_t i=0;i<board.size();++i){
            int delta=0;
            for(std::size_t slot=first;slot<through;++slot){
                const int par=pars[slot%Round::Count];
                delta+=(i?opponentStrokes(i,slot,par):scores[slot])-par;
            }
            board[i]={i,delta};
        }
        std::stable_sort(board.begin(),board.end(),[](const Standing& a,const Standing& b){return a.toPar<b.toPar;});
        return board;
    }
    std::string encode() const {
        std::ostringstream out;
        out<<"AIGOLF-SEASON-1 "<<bestSeason;
        for(int score:scores)out<<' '<<score;
        out<<'\n';
        return out.str();
    }
    static bool decode(const std::string& data,Season& output) {
        if(data.size()>1024)return false;
        std::istringstream in(data);
        std::string version,extra;
        Season parsed;
        if(!(in>>version>>parsed.bestSeason)||version!="AIGOLF-SEASON-1"||
           (parsed.bestSeason!=0 && (parsed.bestSeason<int(Holes)||parsed.bestSeason>int(Holes)*MaxHoleScore)))return false;
        bool gap=false;
        for(int& score:parsed.scores){
            if(!(in>>score)||score<0||score>MaxHoleScore||(gap&&score))return false;
            if(!score)gap=true;
        }
        if((parsed.complete()&&(!parsed.bestSeason||parsed.bestSeason>parsed.total()))||(in>>extra))return false;
        output=parsed;
        return true;
    }
};
}
