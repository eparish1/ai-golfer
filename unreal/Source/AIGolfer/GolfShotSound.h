#pragma once
// Asset-free, deterministic shot foley; testable without the game engine.
#include "GolfPhysics.h"
#include <array>
#include <cstdint>
#include <vector>

namespace golf {
enum class ShotCue { None, Clean, Mishit, SandStrike, Putter, Turf, Sand, Hard, Splash, Cup, Count };

inline ShotCue strikeCue(Surface lie,double error) {
    if(lie==Surface::Bunker)return ShotCue::SandStrike;
    return std::abs(error)<.12?ShotCue::Clean:ShotCue::Mishit;
}
struct ContactCues {
    bool landing=false, water=false, cup=false;
    ShotCue impact(Surface surface) {
        if(surface==Surface::Water){
            if(water)return ShotCue::None;
            water=landing=true;
            return ShotCue::Splash;
        }
        if(landing)return ShotCue::None;
        landing=true;
        if(surface==Surface::Bunker)return ShotCue::Sand;
        if(surface==Surface::Path)return ShotCue::Hard;
        return ShotCue::Turf;
    }
    ShotCue holeOut(){
        if(cup || water)return ShotCue::None;
        cup=true;
        return ShotCue::Cup;
    }
};

inline constexpr int ShotSampleRate=24000;
inline constexpr std::array<double,std::size_t(ShotCue::Count)> ShotSeconds{
    0.,.12,.13,.16,.07,.12,.15,.13,.34,.43
};

inline std::vector<std::int16_t> synthesizeShot(ShotCue cue) {
    const auto kind=std::size_t(cue);
    if(kind>=ShotSeconds.size()||cue==ShotCue::None)return {};
    const double duration=ShotSeconds[kind];
    std::vector<std::int16_t> pcm(std::size_t(duration*ShotSampleRate));
    std::uint32_t rng=std::uint32_t(kind)*20707u+39233u;
    double lp=0., sheen=0.;
    for(std::size_t i=0;i<pcm.size();++i) {
        const double t=double(i)/ShotSampleRate;
        rng=rng*1664525u+1013904223u;
        const double raw=double(rng>>8)/8388607.5-1.;
        lp+=.19*(raw-lp);
        sheen+=.50*(raw-sheen);
        const double high=raw-sheen;
        const auto damp=[=](double f,double decay){return std::sin(2.*Pi*f*t)*std::exp(-t/decay);};
        double x=0.;
        switch(cue) {
        case ShotCue::Clean:
            x=.43*high*std::exp(-t/.010)+.32*damp(1480,.016)+.20*damp(370,.030); break;
        case ShotCue::Mishit:
            x=.40*lp*std::exp(-t/.027)+.31*damp(210,.026)+.10*damp(715,.020); break;
        case ShotCue::SandStrike:
            x=(.48*lp+.18*high)*(1.+.3*std::sin(2.*Pi*43.*t))*std::exp(-t/.031)+.14*damp(255,.018); break;
        case ShotCue::Putter:
            x=.34*damp(955,.012)+.14*damp(2195,.006)+.17*high*std::exp(-t/.005); break;
        case ShotCue::Turf:
            x=.32*damp(135,.022)+.29*lp*std::exp(-t/.027); break;
        case ShotCue::Sand:
            x=(.50*lp+.17*high)*std::exp(-t/.038)+.11*damp(185,.010); break;
        case ShotCue::Hard:
            x=.27*damp(2470,.018)+.20*damp(1190,.027)+.27*high*std::exp(-t/.008); break;
        case ShotCue::Splash: {
            const double bubble=std::max(0.,t-.042);
            x=(.56*lp+.22*high)*std::exp(-t/.075)+
                (t>.042?.22*std::sin(2.*Pi*(305.*bubble+420.*bubble*bubble))*std::exp(-bubble/.094):0.);
            break;
        }
        case ShotCue::Cup:
            x=.21*damp(1060,.044)+.17*damp(1685,.059)+.17*high*std::exp(-t/.019);
            // A short second clack as the ball falls into the liner.
            if(t>.076){
                const double d=t-.076;
                x+=(.24*std::sin(2.*Pi*420.*d)+.09*lp)*std::exp(-d/.063)*std::min(1.,d/.002);
            }
            break;
        default:break;
        }
        const double fade=std::clamp(t/.0012,0.,1.)*
            std::clamp((duration-t-1./ShotSampleRate)/.014,0.,1.);
        pcm[i]=std::int16_t(std::lround(32767.*std::clamp(x*fade,-.95,.95)));
    }
    if(!pcm.empty())pcm.back()=0;
    return pcm;
}

inline const std::vector<std::int16_t>& shotPCM(ShotCue cue) {
    static const auto bank=[]{
        std::array<std::vector<std::int16_t>,std::size_t(ShotCue::Count)> result;
        for(std::size_t i=1;i<result.size();++i)result[i]=synthesizeShot(ShotCue(i));
        return result;
    }();
    const auto i=std::size_t(cue);
    return bank[i<bank.size()?i:0];
}
}
