#pragma once

#include "GolfPhysics.h"

// Tiny runtime pin meshes. Coordinates are centimetres; the cup insert is an
// optical recess above the solid landscape, not a collision or terrain edit.
namespace golf {
struct PinVertex { Vec point, normal, color; };
inline constexpr int PinFlagColumns=12, PinFlagRows=5;
inline constexpr double FlagHeight=211.;
inline constexpr double VisualCupRadius=CupRadius*100.;

template<class Vertex, class Triangle>
void makeCupInsert(Vertex add,Triangle tri) {
    constexpr int Sides=48;
    constexpr double R=VisualCupRadius;
    constexpr double radii[]{R+.26,R+.08,R-.06,R-.32,R-.65,R-1.04,0.};
    constexpr double height[]{.18,.24,.23,.20,.17,.14,.14};
    constexpr Vec colors[]{{.106,.179,.067},{.192,.263,.101},{.025,.043,.019},
        {.071,.074,.056},{.016,.019,.014},{.003,.004,.003},{.002,.003,.002}};
    int ring[6][Sides]{};
    for(int k=0;k<6;++k)for(int j=0;j<Sides;++j){
        const double a=2.*Pi*j/Sides,c=std::cos(a),s=std::sin(a);
        // A muted liner highlight on one side falls into the dark centre.
        const double tint=k==3?.52+.48*(.5+.5*std::cos(a+.8)):1.;
        ring[k][j]=add(PinVertex{{radii[k]*c,radii[k]*s,height[k]},{0,0,1},colors[k]*tint});
    }
    const int center=add(PinVertex{{0,0,height[6]},{0,0,1},colors[6]});
    for(int j=0;j<Sides;++j){
        const int n=(j+1)%Sides;
        for(int k=0;k<5;++k){
            tri(ring[k][j],ring[k][n],ring[k+1][n]);
            tri(ring[k][j],ring[k+1][n],ring[k+1][j]);
        }
        tri(ring[5][j],ring[5][n],center);
    }
}

template<class Vertex,class Triangle>
void makeFlagstick(Vertex add,Triangle tri) {
    constexpr int Sides=12;
    constexpr double levels[]{0.,3.,5.,15.,16.,66.,67.,163.,164.,202.,203.,212.,214.};
    constexpr double widths[]{.72,.72,.56,.56,.53,.53,.49,.49,.44,.44,.52,.52,.18};
    constexpr Vec white{.83,.83,.75}, black{.018,.024,.020}, metal{.31,.34,.31};
    constexpr Vec bands[]{metal,metal,white,white,black,black,white,white,white,metal,metal,white};
    for(int k=0;k<12;++k){
        int rings[2][Sides]{};
        for(int p=0;p<2;++p)for(int j=0;j<Sides;++j){
            const double a=2.*Pi*j/Sides;
            const Vec n{std::cos(a),std::sin(a),0};
            rings[p][j]=add(PinVertex{{widths[k+p]*n.x,widths[k+p]*n.y,levels[k+p]},n,bands[k]});
        }
        for(int j=0;j<Sides;++j){
            const int n=(j+1)%Sides;
            tri(rings[0][j],rings[0][n],rings[1][n]);
            tri(rings[0][j],rings[1][n],rings[1][j]);
        }
    }
}

inline Vec flagClothPoint(double u,double v,double seconds,double wind) {
    const double tension=std::clamp(wind/7.,0.,1.);
    const double wave=seconds*(4.+3.*tension)-7.*u+1.7*v;
    const double sway=(2.2+1.35*tension)*std::sin(wave)+1.2*std::sin(wave*.57+1.3);
    return {.55+u*(33.+11.*tension),
            u*u*sway,
            FlagHeight-v*(28.-2.5*u)-u*u*(7.-4.6*tension)+u*u*1.3*std::cos(wave)};
}
template<class Vertex,class Triangle>
void makeFlagCloth(double seconds,double wind,bool pebble,Vertex add,Triangle tri) {
    // The hoist stays pinned. Duplicate reversed faces for the default
    // one-sided engine material; cloth doesn't need a physics simulation.
    for(int side : {1,-1}){
        int sheet[PinFlagRows+1][PinFlagColumns+1]{};
        for(int j=0;j<=PinFlagRows;++j)for(int i=0;i<=PinFlagColumns;++i){
            const double u=double(i)/PinFlagColumns,v=double(j)/PinFlagRows;
            const Vec p=flagClothPoint(u,v,seconds,wind);
            const Vec du=flagClothPoint(u+.001,v,seconds,wind)-flagClothPoint(u-.001,v,seconds,wind);
            const Vec dv=flagClothPoint(u,v+.001,seconds,wind)-flagClothPoint(u,v-.001,seconds,wind);
            const Vec n=unit(cross(du,dv))*double(side);
            const bool seam=i==0||i==PinFlagColumns||j==0||j==PinFlagRows;
            const Vec cloth=pebble?Vec{.92,.89,.78}:Vec{.92,.70,.086};
            const double fold=std::clamp(.86+.14*std::abs(n.y)-.065*std::abs(n.x),.73,1.);
            sheet[j][i]=add(PinVertex{p,n,cloth*(fold*(seam?.85:1.))});
        }
        for(int j=0;j<PinFlagRows;++j)for(int i=0;i<PinFlagColumns;++i){
            const int a=sheet[j][i],b=sheet[j][i+1],c=sheet[j+1][i+1],d=sheet[j+1][i];
            if(side>0){tri(a,b,c);tri(a,c,d);}
            else {tri(a,c,b);tri(a,d,c);}
        }
    }
}
}
