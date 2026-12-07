#pragma once
#include "GolfPhysics.h"

namespace golf {
struct TeeOffsets { double across, ahead; }; // centimetres from the ball
// Keep the ball centred, preferring a legal low pair on the teeing surface.
// The sampler returns 2 for tee turf, 1 for another safe lawn, 0 otherwise.
template<class Sample>
bool chooseTeePair(Sample sample) {
    constexpr TeeOffsets candidates[]{{180,32},{150,32},{125,30},{105,25},
                                      {85,22},{125,12},{105,12},{85,12}};
    for(int required : {2,1}){
        for(auto d:candidates){
            const int left=sample(0,TeeOffsets{-d.across,d.ahead});
            const int right=sample(1,d);
            if(left>=required&&right>=required)return true;
        }
    }
    return false;
}

struct TeeVertex { Vec point,normal,color; };
template<class Vertex,class Triangle>
void makeTeeBlock(bool pebble,Vertex add,Triangle tri) {
    constexpr Vec corners[]{{1.,.68,0},{.76,1.,0},{-.76,1.,0},{-1.,.68,0},
                             {-1.,-.68,0},{-.76,-1.,0},{.76,-1.,0},{1.,-.68,0}};
    constexpr double z[]{-.45,1.15,2.05,7.2,8.6};
    constexpr double scale[]{.88,1.,1.,.99,.80};
    const Vec body=pebble?Vec{.37,.118,.052}:Vec{.042,.166,.084};
    const Vec trim=pebble?Vec{.78,.61,.34}:Vec{.79,.63,.28};
    const Vec colors[]{body*.58,trim,body,body*.86};
    for(int k=0;k<4;++k)for(int j=0;j<8;++j){
        const int next=(j+1)%8;
        const auto point=[&](int c,int level){
            return Vec{9.5*corners[c].x*scale[level],6.5*corners[c].y*scale[level],z[level]};
        };
        const Vec a=point(j,k),b=point(next,k),c=point(next,k+1),d=point(j,k+1);
        const Vec n=unit(cross(b-a,c-a));
        const double shade=.92+.08*(.5+.5*n.y);
        const int ia=add(TeeVertex{a,n,colors[k]*shade}), ib=add(TeeVertex{b,n,colors[k]*shade});
        const int ic=add(TeeVertex{c,n,colors[k]*shade}), id=add(TeeVertex{d,n,colors[k]*shade});
        tri(ia,ib,ic);tri(ia,ic,id);
    }
    const int center=add(TeeVertex{{0,0,z[4]},{0,0,1},body*1.18});
    int top[8]{};
    for(int j=0;j<8;++j)
        top[j]=add(TeeVertex{{9.5*corners[j].x*scale[4],6.5*corners[j].y*scale[4],z[4]},
            {0,0,1},body*1.04});
    for(int j=0;j<8;++j)tri(center,top[j],top[(j+1)%8]);
}
}
