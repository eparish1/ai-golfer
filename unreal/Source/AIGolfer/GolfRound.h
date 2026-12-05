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
    int strokes = 0, penalties = 0;
    RoundPhase phase = RoundPhase::Playing;

    bool start(const std::array<int, Count>& setup) {
        for (int par : setup) if (par < 3 || par > 5) return false;
        *this = Round{};
        pars = setup;
        return true;
    }
    int hole() const { return 10 + static_cast<int>(index); }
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
        phase = index+1 == Count ? RoundPhase::Finished : RoundPhase::Holed;
        return true;
    }
    bool next() {
        if (phase != RoundPhase::Holed || index+1 >= Count) return false;
        ++index;
        strokes = penalties = 0;
        phase = RoundPhase::Playing;
        return true;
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
