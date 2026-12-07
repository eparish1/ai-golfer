#pragma once
// Standalone SI-unit ball physics. No Unreal types or dependencies.
#include <cmath>
#include <algorithm>
namespace golf {
struct Vec {
    double x=0,y=0,z=0;
    Vec operator+(Vec b) const { return {x+b.x,y+b.y,z+b.z}; }
    Vec operator-(Vec b) const { return {x-b.x,y-b.y,z-b.z}; }
    Vec operator*(double s) const { return {x*s,y*s,z*s}; }
    Vec operator/(double s) const { return *this*(1/s); }
};
inline double dot(Vec a,Vec b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline Vec cross(Vec a,Vec b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline double norm(Vec v){return std::sqrt(dot(v,v));}
inline Vec unit(Vec v){double l=norm(v);return l>1e-12?v/l:Vec{};}
constexpr double Pi=3.14159265358979323846, Radius=.021335, Mass=.04593, G=9.80665;
constexpr double Dt=1./240.;
constexpr double CupRadius=.054;
enum class Surface { Rough, Fairway, Tee, Green, Bunker, Water, Path, Woodland };
enum class Phase { Rest, Flight, Roll, Water, OutOfBounds, Holed };
struct Ground { double restitution, friction, rollDecel, tangentialRetention; };
inline Ground properties(Surface s){
    switch(s){
    case Surface::Green:return {.23,.28,.55,.68};
    case Surface::Fairway:case Surface::Tee:return {.28,.30,1.7,.78};
    case Surface::Rough:case Surface::Woodland:return {.15,.52,3.4,.60};
    case Surface::Bunker:return {.08,.65,6.0,.35};
    case Surface::Path:return {.60,.18,.7,.95};
    default:return {0,1,10,0};
    }
}
struct Launch { double mph=120,elevation=17,rpm=6500,axisDeg=0,yawDeg=0; };
struct Air {
    double density=1.225;
    Vec wind{};
    double spinDecay=0.08;
    double windShear=0.;           // expected fractional gain aloft
    double windReferenceZ=0.;      // launch lie height in metres
};
struct Ball { Vec pos{},vel{},spin{}; Phase phase=Phase::Rest; };
inline Ball launch(Vec pos,Launch l){
    double e=l.elevation*Pi/180,y=l.yawDeg*Pi/180,a=l.axisDeg*Pi/180;
    Vec f{std::cos(y),std::sin(y),0}, r{-std::sin(y),std::cos(y),0};
    Vec direction=f*std::cos(e)+Vec{0,0,std::sin(e)};
    Vec vel=direction*(l.mph*.44704);
    // Tilt the spin axis about the launch direction, not world vertical.
    // Negative lateral gives upward Magnus lift; positive tilt curves right.
    Vec liftAxis=cross(direction,r);
    Vec spin=(r*(-std::cos(a))+liftAxis*std::sin(a))*(l.rpm*2*Pi/60);
    return {pos,vel,spin,Phase::Flight};
}
inline Ball putt(Vec pos, double speed, double yawDeg, Vec normal) {
    const double y=yawDeg*Pi/180;
    const Vec forward{std::cos(y),std::sin(y),0};
    normal=unit(normal);
    const Vec tangent=unit(forward-normal*dot(forward,normal))*speed;
    return {pos,tangent,cross(normal,tangent)/Radius,Phase::Roll};
}
// The terrain stays solid, so the cup is a gameplay capture zone. Use the
// swept segment to avoid skipping the cup at a low frame rate or along a slope.
inline bool capturesCup(Vec from, Vec to, Vec cup, double speed) {
    constexpr double MaxSpeed=1.8;
    if (speed>MaxSpeed) return false;
    const Vec d=to-from;
    const double xy=d.x*d.x+d.y*d.y;
    const double t=xy>1e-16?std::clamp(((cup.x-from.x)*d.x+(cup.y-from.y)*d.y)/xy,0.,1.):0.;
    const Vec at=from+d*t;
    const double h=at.z-cup.z;
    // A dying putt can drop near the lip; a fast putt must cross much
    // closer to the center. Account for the finite radius of the ball.
    const double captureRadius=CupRadius-Radius*std::clamp(speed/MaxSpeed,0.,1.);
    return h>=-Radius && h<=Radius+.025 &&
        std::hypot(at.x-cup.x,at.y-cup.y)<=captureRadius;
}

inline Vec windAtHeight(const Air& air,double z){
    // Smoothly approach the exposed wind as the ball climbs. This is a
    // launch-relative gameplay model, not a surveyed atmospheric profile.
    if(air.windShear==0.)return air.wind;
    const double h=std::max(0.,z-air.windReferenceZ);
    const double scale=1.+air.windShear*h/(h+12.);
    return {air.wind.x*scale,air.wind.y*scale,air.wind.z};
}
inline Vec acceleration(Vec vel,Vec spin,const Air& air,double z=0.){
    Vec u=vel-windAtHeight(air,z); double speed=norm(u);
    Vec a{0,0,-G};
    if(speed<1e-8 || air.density<=0)return a;
    double ratio=Radius*norm(spin)/speed;
    // Initial engineering fit only, not fitted to a particular commercial ball.
    double cd=.23+.11*std::clamp(ratio,0.,1.);
    const Vec magnus=cross(spin,u);
    // Spin parallel to the air-relative velocity does not produce lift.
    const double spinCross=norm(magnus);
    const double liftScale=spinCross>1e-12?std::min(1.2*Radius/(speed*speed),.32/spinCross):0.;
    double q=.5*air.density*Pi*Radius*Radius*speed*speed/Mass;
    return a-u*(q*cd/speed)+magnus*(q*liftScale);
}
inline void flight(Ball& b,const Air& air,double dt=Dt){
    // Explicit midpoint: second order position, velocity and spin evolution.
    Vec a=acceleration(b.vel,b.spin,air,b.pos.z);
    Vec mid=b.vel+a*(dt*.5);
    Vec spinMid=b.spin*std::exp(-air.spinDecay*dt*.5);
    const double midZ=b.pos.z+b.vel.z*dt*.5;
    b.pos=b.pos+mid*dt;
    b.vel=b.vel+acceleration(mid,spinMid,air,midZ)*dt;
    b.spin=b.spin*std::exp(-air.spinDecay*dt);
}
inline void impact(Ball& b,Vec normal,Surface surface){
    if(surface==Surface::Water){b.vel={};b.spin={};b.phase=Phase::Water;return;}
    normal=unit(normal); const double vn=dot(b.vel,normal);
    if(vn>=0)return;
    Ground p=properties(surface);
    const double incoming=-vn;
    // Compliant ground absorbs more energy on harder landings. Firm surfaces
    // retain more rebound. These are playability fits, not measured course data.
    const double load=incoming/(incoming+8.);
    const double restitution=p.restitution*(1.+.14*(1-load)-.20*load);
    const double rebound=restitution*incoming;
    const Vec tangent=b.vel-normal*vn;
    // Tangential contact slip includes spin at the bottom of the ball. A
    // Coulomb-limited impulse trades backspin for forward speed (or a check).
    const Vec arm=normal*(-Radius);
    const Vec slip=tangent+cross(b.spin,arm);
    const double slipSpeed=norm(slip);
    const double limit=p.friction*(1+restitution)*incoming;
    const Vec dv=slipSpeed>1e-12?slip*(-std::min(limit/slipSpeed,1./3.5)):Vec{};
    // A grazing bounce should not lose the same fraction of speed as a steep
    // landing. Scale the extra turf/deformation loss by the impact angle.
    const double incidence=incoming/std::hypot(norm(tangent),incoming);
    const double grazing=surface==Surface::Path?.30:.75;
    const double retention=1.-(1.-p.tangentialRetention)*(grazing+(1.-grazing)*incidence);
    b.vel=(tangent+dv)*retention+normal*rebound;
    b.spin=b.spin+cross(arm,dv)*(2.5/(Radius*Radius));
    // Blend into rolling below a sub-centimetre hop instead of jittering
    // against the ground at 240 Hz.
    if(rebound<.42){
        const Vec rollingTangent=b.vel-normal*dot(b.vel,normal);
        // Project onto rolling using the coupled linear/angular inertia.
        // Forcing rolling spin at unchanged speed can create kinetic energy.
        const Vec residualSlip=rollingTangent+cross(b.spin,arm);
        b.vel=rollingTangent-residualSlip/3.5;
        b.spin=cross(normal,b.vel)/Radius;
        b.phase=norm(b.vel)<.08?Phase::Rest:Phase::Roll;
        if(b.phase==Phase::Rest){b.vel={};b.spin={};}
    }
}
inline void roll(Ball& b,Vec normal,Surface surface,double dt=Dt){
    if(surface==Surface::Water){b.phase=Phase::Water;b.vel={};b.spin={};return;}
    normal=unit(normal); Ground p=properties(surface);
    Vec gravity{0,0,-G};
    Vec slope=(gravity-normal*dot(gravity,normal))*(5./7.);
    Vec old=b.vel-normal*dot(b.vel,normal);
    Vec next=old+slope*dt;
    double speed=norm(next);
    double resistance=p.rollDecel*dt;
    b.vel=next*(speed>resistance?1-resistance/speed:0);
    b.pos=b.pos+(old+b.vel)*(.5*dt);
    b.spin=cross(normal,b.vel)/Radius;
    if(norm(b.vel)<.035 && norm(slope)<=p.rollDecel){b.vel={};b.spin={};b.phase=Phase::Rest;}
}
}
