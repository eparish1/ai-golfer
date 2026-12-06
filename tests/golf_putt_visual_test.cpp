#include "GolfBallVisual.h"
#include "GolfGreenGrid.h"
#include <array>
#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

int main(){
    using namespace golf;
    const auto grid=GreenGrid::forPutt(17.4*30.48);
    assert(grid.front*grid.SampleCm>=18.*30.48);
    assert(grid.front>GreenGrid::forPutt(1.).front);
    assert(GreenGrid::forPutt(1.e5).front==GreenGrid::MaxFront);
    assert(grid.index(grid.Back,grid.Left)==0);
    assert(grid.index(grid.front,grid.Right)==grid.size()-1);
    assert(grid.drawsForward(0) && !grid.drawsForward(1));
    assert(grid.drawsAcross(2) && !grid.drawsAcross(3));
    assert(greenBeadOffset(.3,.05)>greenBeadOffset(.2,.05));
    assert(greenBeadOffset(.3,.05)>greenBeadOffset(.3,.01));
    for(double t=0.;t<25.;t+=.013)
        assert(std::abs(greenBeadOffset(t,.1))<GreenGrid::SampleCm);

    const auto turn=rollVisual({}, {2.*Pi*Radius,0,0},{0,0,1});
    assert(std::abs(turn.radians-2.*Pi)<1.e-12 && turn.axis.y>.999);
    assert(rollVisual({}, {0,0,.1}, {0,0,1}).radians==0.);
    const auto slope=rollVisual({}, {.05,0,.02}, unit({-.02,0,.05}));
    assert(std::abs(slope.radians-std::hypot(.05,.02)/Radius)<1.e-12);
    assert(slope.axis.y>.999);

    std::vector<BallSkinVertex> Vertices;
    std::vector<std::array<int,3>> Triangles;
    makeGolfSkin([&](BallSkinVertex V){Vertices.push_back(V);return int(Vertices.size())-1;},
                 [&](int A,int B,int C){Triangles.push_back({A,B,C});});
    assert(Vertices.size()==288*19 && Triangles.size()==288*30);
    double darkest=1.,lightest=0.;
    for(const auto& v:Vertices){
        const double radius=norm(v.position);
        assert(radius>=.977 && radius<=1.001);
        assert(std::abs(norm(v.normal)-1.)<1.e-10);
        darkest=std::min(darkest,v.color.x);
        lightest=std::max(lightest,v.color.x);
    }
    assert(darkest<.1 && lightest>.85);
    for(const auto& t:Triangles){
        const Vec A=Vertices[t[0]].position,B=Vertices[t[1]].position,C=Vertices[t[2]].position;
        assert(dot(cross(B-A,C-A),A)>1.e-9);
    }
    std::cout<<"Two-foot green grid, downhill cue, 288 dimples, stripe and no-slip visual roll passed\n";
}
