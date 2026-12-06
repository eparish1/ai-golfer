#pragma once
#include "GolfPhysics.h"

namespace golf {
struct BallRollVisual { Vec axis; double radians; };
inline BallRollVisual rollVisual(Vec before,Vec after,Vec up) {
    up=unit(up);
    const Vec travel=after-before;
    const Vec tangent=travel-up*dot(up,travel);
    const Vec axis=cross(up,tangent);
    const double length=norm(axis);
    if(length<=1e-9)return {};
    return {axis/length,length/Radius};
}

struct BallSkinVertex {
    Vec position,normal,color;
};
inline BallSkinVertex golfSkin(Vec direction,Vec center,double inset,double rimTilt) {
    const Vec n=unit(direction);
    const Vec normal=unit(n+unit(center-n*dot(center,n))*rimTilt);
    const auto band=unit(Vec{.57,.39,.72});
    const double ink=1.-std::clamp((std::abs(dot(n,band)-.045)-.032)/.095,0.,1.);
    // Per-vertex dimple shading keeps the ball readable even on the Air
    // profile with dynamic global illumination disabled.
    const double shade=1.-8.5*inset;
    const Vec shell{.90*shade,.88*shade,.82*shade};
    const Vec paint{.04,.075,.12};
    return {n*(1.-inset),normal,shell*(1.-ink)+paint*ink};
}

// One dimple on each of 8*Subdivisions^2 spherical
// triangles. Identical boundary vertices make adjacent patches meet.
template<class AddVertex,class AddTriangle>
void makeGolfSkin(AddVertex vertex,AddTriangle triangle) {
    constexpr int Subdivisions=6;
    const Vec compass[4]={{1,0,0},{0,1,0},{-1,0,0},{0,-1,0}};
    const auto patch=[&](Vec a,Vec b,Vec c){
        if(dot(cross(b-a,c-a),a)<0.)std::swap(b,c);
        const Vec center=unit(a+b+c);
        const Vec outer[6]={a,(a+b)*.5,b,(b+c)*.5,c,(c+a)*.5};
        const int mid=vertex(golfSkin(center,center,.022,0.));
        int Rings[3][6];
        for(int i=0;i<6;++i){
            Rings[0][i]=vertex(golfSkin(center*.63+outer[i]*.37,center,.014,.18));
            Rings[1][i]=vertex(golfSkin(center*.25+outer[i]*.75,center,.001,.065));
            Rings[2][i]=vertex(golfSkin(outer[i],center,0.,0.));
        }
        for(int i=0;i<6;++i){
            const int j=(i+1)%6;
            triangle(mid,Rings[0][i],Rings[0][j]);
            for(int k=0;k<2;++k){
                triangle(Rings[k][i],Rings[k+1][i],Rings[k+1][j]);
                triangle(Rings[k][i],Rings[k+1][j],Rings[k][j]);
            }
        }
    };
    for(double z : {-1.,1.})for(int face=0;face<4;++face){
        const Vec a{0,0,z},b=compass[face],c=compass[(face+1)%4];
        const auto point=[&](int i,int j){
            return a+(b-a)*(double(i)/Subdivisions)+(c-a)*(double(j)/Subdivisions);
        };
        for(int i=0;i<Subdivisions;++i)for(int j=0;j<Subdivisions-i;++j){
            patch(point(i,j),point(i+1,j),point(i,j+1));
            if(i+j<Subdivisions-1)patch(point(i+1,j),point(i+1,j+1),point(i,j+1));
        }
    }
}
} // namespace golf
