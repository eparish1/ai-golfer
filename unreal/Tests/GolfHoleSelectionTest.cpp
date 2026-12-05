// c++ -std=c++17 unreal/Tests/GolfHoleSelectionTest.cpp -o /tmp/golf-hole-test && /tmp/golf-hole-test
#include "../Source/AIGolfer/GolfRound.h"
#include <cassert>
int main(){
    golf::Round r;
    const std::array<int,golf::Round::Count> pars{4,4,3,5,4,5,3,4,4};
    assert(r.start(pars));
    assert(r.hole()==10);
    assert(!r.selectHole(9)&&!r.selectHole(19)&&r.hole()==10);
    assert(r.strike()&&r.strike()&&r.holeOut());
    assert(r.selectHole(18)&&r.hole()==18&&r.strokes==0&&r.scores[0]==2);
    assert(r.strike()&&r.holeOut()&&r.phase==golf::RoundPhase::Holed);
    assert(r.next()&&r.hole()==11); // wrap, skip completed 10
    assert(r.strike()&&r.penalty());
    assert(r.selectHole(12)&&r.strokes==0&&r.penalties==0);
    assert(r.selectHole(10)&&r.scores[0]==0&&r.scores[8]==1);
    assert(r.strike()&&r.holeOut());
    for(int hole=11;hole<=17;++hole){
        assert(r.next()&&r.hole()==hole);
        assert(r.strike()&&r.holeOut());
    }
    assert(r.phase==golf::RoundPhase::Finished);
    assert(r.total()==9&&!r.next());
}
