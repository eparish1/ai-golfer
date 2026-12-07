#include "GolfPinGeometry.h"
#include <array>
#include <cassert>
#include <iostream>
#include <vector>
using namespace golf;

struct Mesh {
    std::vector<PinVertex> v;
    std::vector<std::array<int,3>> faces;
    auto add(){return [this](PinVertex p){v.push_back(p);return int(v.size())-1;};}
    auto tri(){return [this](int a,int b,int c){faces.push_back({a,b,c});};}
    void verify() const {
        for(const auto& p:v){
            assert(std::isfinite(norm(p.point)));
            assert(std::abs(norm(p.normal)-1.)<1e-9);
            assert(p.color.x>=0&&p.color.x<=1&&p.color.y>=0&&p.color.y<=1&&p.color.z>=0&&p.color.z<=1);
        }
        for(auto f:faces){
            const auto a=v.at(f[0]), b=v.at(f[1]), c=v.at(f[2]);
            assert(dot(cross(b.point-a.point,c.point-a.point),a.normal+b.normal+c.normal)>1e-7);
        }
    }
};
int main(){
    Mesh cup,pole,flag,later,pebble;
    makeCupInsert(cup.add(),cup.tri());
    makeFlagstick(pole.add(),pole.tri());
    makeFlagCloth(0.,3.,false,flag.add(),flag.tri());
    makeFlagCloth(1.,3.,false,later.add(),later.tri());
    makeFlagCloth(0.,3.,true,pebble.add(),pebble.tri());
    for(const auto* m:{&cup,&pole,&flag,&later,&pebble})m->verify();
    assert(std::abs(std::hypot(cup.v[0].point.x,cup.v[0].point.y)-VisualCupRadius-.26)<1e-12);
    assert(cup.v.back().color.x<.01 && cup.v.back().point.z>=0);
    assert(std::abs(pole.v.back().point.z-214.)<1e-12);
    const int layer=(PinFlagRows+1)*(PinFlagColumns+1);
    assert(flag.v.size()==std::size_t(layer*2) && flag.faces==later.faces);
    for(int v=0;v<layer;++v){
        assert(norm(flag.v[v].point-flag.v[v+layer].point)==0.);
        assert(dot(flag.v[v].normal,flag.v[v+layer].normal)<-.999);
    }
    assert(norm(flag.v[0].point-later.v[0].point)==0.); // fixed hoist
    assert(norm(flag.v[PinFlagColumns].point-later.v[PinFlagColumns].point)>.25);
    assert(pebble.v[0].color.z>flag.v[0].color.z);
    assert(flagClothPoint(1.,0.,0.,7.).x>flagClothPoint(1.,0.,0.,0.).x);
    assert(cup.faces.size()+pole.faces.size()+flag.faces.size()<1100);
    assert(capturesCup({-.1,0,Radius},{.1,0,Radius},{},1.0));
    std::cout<<"Pin visuals: "<<cup.faces.size()+pole.faces.size()+flag.faces.size()
             <<" triangles, slope insert dimensions, cloth motion, winding and cup capture passed\n";
}
