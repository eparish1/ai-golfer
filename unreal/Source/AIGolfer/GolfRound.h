#pragma once
// Round bookkeeping is independent of Unreal so all nine holes can be tested.
#include <array>
#include <cstddef>

namespace golf {
enum class RoundPhase { Playing, Holed, Finished };
struct Round {
    static constexpr std::size_t Count = 9;
    std::array<int, Count> pars{};
    std::array<int, Count> scores{};
    std::size_t index = 0;
    int firstHole = 10;
    int strokes = 0, penalties = 0;
    RoundPhase phase = RoundPhase::Playing;

    bool start(const std::array<int, Count>& setup,int first=10) {
        if(first!=1 && first!=10)return false;
        for (int par : setup) if (par < 3 || par > 5) return false;
        const auto chosen=setup;
        *this = Round{};
        pars = chosen;
        firstHole = first;
        return true;
    }
    int hole() const { return firstHole + static_cast<int>(index); }
    // Switching holes restarts the selected hole, preserving other completed scores.
    bool selectHole(int number) {
        if(number<firstHole || number>=firstHole+static_cast<int>(Count))return false;
        index=static_cast<std::size_t>(number-firstHole);
        scores[index]=0;
        strokes=penalties=0;
        phase=RoundPhase::Playing;
        return true;
    }
    bool strike() {
        if (phase != RoundPhase::Playing) return false;
        ++strokes;
        return true;
    }
    bool penalty() {
        if (phase != RoundPhase::Playing || strokes == 0) return false;
        ++strokes;
        ++penalties;
        return true;
    }
    bool holeOut() {
        if (phase != RoundPhase::Playing || strokes == 0) return false;
        scores[index] = strokes;
        phase=RoundPhase::Finished;
        for(int score:scores)if(!score){phase=RoundPhase::Holed;break;}
        return true;
    }
    bool next() {
        if(phase!=RoundPhase::Holed)return false;
        // After out-of-order play, advance to the next unplayed hole, wrapping.
        for(std::size_t offset=1;offset<Count;++offset){
            const auto candidate=(index+offset)%Count;
            if(!scores[candidate])return selectHole(firstHole+static_cast<int>(candidate));
        }
        return false;
    }
    int total() const {
        int n = 0;
        for (auto score : scores) n += score;
        return n;
    }
    int completedPar() const {
        int n = 0;
        for (std::size_t j=0; j<Count; ++j) if (scores[j]) n += pars[j];
        return n;
    }
    int totalPar() const {
        int n = 0;
        for (auto par : pars) n += par;
        return n;
    }
};
}
