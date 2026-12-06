#pragma once
#include "GolfPhysics.h"

namespace golf {
enum class ShortStyle { Full, Chip, Pitch, Splash };
enum class ShortChoice { Auto, Chip, Pitch, Full };
struct ShortProfile {
    double minYards,maxYards,loft,spin,chargeSeconds;
};
constexpr double Yard=.9144;

inline ShortStyle shortStyle(ShortChoice choice,Surface lie,double yards,bool putter,bool played) {
    if(putter || choice==ShortChoice::Full || lie==Surface::Green || lie==Surface::Water)
        return ShortStyle::Full;
    if(lie==Surface::Bunker)
        return yards<=45. || choice!=ShortChoice::Auto ? ShortStyle::Splash : ShortStyle::Full;
    if(choice==ShortChoice::Chip)return ShortStyle::Chip;
    if(choice==ShortChoice::Pitch)return ShortStyle::Pitch;
    // Never replace the selected tee club or a normal approach.
    if(!played || yards>42.)return ShortStyle::Full;
    if((lie==Surface::Fairway || lie==Surface::Path) && yards<=18.)return ShortStyle::Chip;
    return ShortStyle::Pitch;
}

inline ShortProfile shortProfile(ShortStyle style,Surface lie) {
    const bool rough=lie==Surface::Rough || lie==Surface::Woodland;
    switch(style) {
    case ShortStyle::Chip: return {.55,rough?9.:13.,rough?31.:26.,rough?420.:770.,1.68};
    case ShortStyle::Pitch: return {2.,rough?33.:39.,rough?53.:50.,rough?2850.:4950.,1.50};
    case ShortStyle::Splash: return {1.8,24.,62.,2750.,1.66};
    default: return {};
    }
}

inline double shortCarry(ShortProfile p,double charge) {
    return p.minYards + (p.maxYards-p.minYards)*std::pow(std::clamp(charge,0.,1.),1.46);
}

inline double shortCharge(ShortProfile p,double yards) {
    if(p.maxYards<=p.minYards)return 0.;
    return std::pow(std::clamp((yards-p.minYards)/(p.maxYards-p.minYards),0.,1.),1./1.46);
}

inline double levelCarry(const Launch& shot) {
    Ball b=launch({},shot);
    constexpr double step=1./100.;
    if(!(b.vel.z>0.))return 0.;
    const Air air;
    for(int i=0;i<650;++i) {
        const Vec prev=b.pos;
        flight(b,air,step);
        if(b.pos.z<=0.) {
            const double alpha=prev.z/(prev.z-b.pos.z);
            const Vec hit=prev+(b.pos-prev)*alpha;
            return std::hypot(hit.x,hit.y);
        }
    }
    return std::hypot(b.pos.x,b.pos.y);
}

inline Launch shortLaunch(ShortProfile p,double charge,double yaw) {
    const double u=std::clamp(charge,0.,1.);
    const double distance=shortCarry(p,u)*Yard;
    Launch shot{0.,p.loft,p.spin*(.55+.45*std::sqrt(u)),0.,0.};
    double lo=0.,hi=87.;
    // Invert standard-atmosphere level carry. Live flight still responds
    // to wind, elevation, terrain and the actual contact surface.
    for(int i=0;i<14;++i) {
        shot.mph=(lo+hi)*.5;
        if(levelCarry(shot)<distance)lo=shot.mph;
        else hi=shot.mph;
    }
    shot.mph=(lo+hi)*.5;
    shot.yawDeg=yaw;
    return shot;
}

inline double suggestedShortCharge(ShortStyle style,ShortProfile p,double pinYards) {
    const double fraction=style==ShortStyle::Chip?.37:style==ShortStyle::Splash?.87:.80;
    return shortCharge(p,std::max(0.,pinYards)*fraction);
}
} // namespace golf
