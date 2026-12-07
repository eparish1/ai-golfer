#include "GolfTeeGeometry.h"
#include <array>
#include <cassert>
#include <iostream>
#include <vector>
using namespace golf;

int main(){
    TeeOffsets chosen[2]{};
    // Wider points are ordinary grass; the narrower pair fits inside the tee.
    assert(chooseTeePair([&](int side,TeeOffsets d){
        chosen[side]=d;
        assert((side==0&&d.across<0.)||(side==1&&d.across>0.));
        return std::abs(d.across)<=105.?2:1;
    }));
    assert(chosen[0].across==-105.&&chosen[1].across==105.);
    assert(chosen[0].ahead==chosen[1].ahead&&chosen[0].ahead>0.);
    // Move both stones inward, never leave just one marker on ordinary grass.
    assert(chooseTeePair([&](int side,TeeOffsets d){
        chosen[side]=d;
        return std::abs(d.across)<=125.?1:(side==0?2:0);
    }));
    assert(chosen[0].across==-125.&&chosen[1].across==125.);
    assert(!chooseTeePair([](int side,TeeOffsets){return side==0?2:0;}));

    std::array<Vec,2> trim{};
    for(int variation:{0,1}){
        std::vector<TeeVertex> vertices;
        std::vector<std::array<int,3>> faces;
        makeTeeBlock(bool(variation),[&](TeeVertex v){vertices.push_back(v);return int(vertices.size())-1;},
            [&](int a,int b,int c){faces.push_back({a,b,c});});
        assert(faces.size()==72);
        for(auto f:faces){
            const auto a=vertices.at(f[0]),b=vertices.at(f[1]),c=vertices.at(f[2]);
            assert(dot(cross(b.point-a.point,c.point-a.point),a.normal+b.normal+c.normal)>1e-8);
        }
        for(const auto& v:vertices){
            assert(std::abs(v.point.x)<=9.5&&std::abs(v.point.y)<=6.5&&v.point.z>=-1.&&v.point.z<9.);
            assert(v.color.x>=0.&&v.color.y>=0.&&v.color.z>=0.);
        }
        trim[variation]=vertices.back().color;
    }
    assert(trim[0].y>trim[0].x&&trim[1].x>trim[1].y);
    std::cout<<"Terrain-aware tee marker pair and both 72-triangle styles passed\n";
}
