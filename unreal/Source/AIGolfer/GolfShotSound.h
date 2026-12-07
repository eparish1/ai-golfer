#pragma once
// Asset-free, deterministic shot foley; testable without the game engine.
#include "GolfPhysics.h"
#include <array>
#include <cstdint>
#include <vector>

namespace golf {
enum class ShotCue { None, Clean, Mishit, SandStrike, Putter, Turf, Sand, Hard, Splash, Cup,
    DriverStrike, WedgeStrike, RoughStrike, GreenBounce, RoughBounce, Count };
enum class StrikeKind { Wood, Iron, Wedge };

inline ShotCue strikeCue(Surface lie,double error,StrikeKind kind=StrikeKind::Iron) {
    if(lie==Surface::Bunker)return ShotCue::SandStrike;
    if(std::abs(error)>=.12)return ShotCue::Mishit;
    if(kind==StrikeKind::Wood)return ShotCue::DriverStrike;
    if(lie==Surface::Rough || lie==Surface::Woodland)return ShotCue::RoughStrike;
    return kind==StrikeKind::Wedge?ShotCue::WedgeStrike:ShotCue::Clean;
}
struct ContactCues {
    bool water=false, cup=false;
    unsigned bounces=0;
    double last=-1.;
    ShotCue impact(Surface surface,double normalSpeed,double seconds) {
        if(water || cup)return ShotCue::None;
        if(surface==Surface::Water){water=true;return ShotCue::Splash;}
        // Sound real impacts only, not terrain recontacts during settling.
        if(bounces>=4 || normalSpeed<(bounces?(surface==Surface::Path?.75:1.35):.40)
            || (bounces && seconds-last<.10))return ShotCue::None;
        last=seconds;
        ++bounces;
        switch(surface){
        case Surface::Bunker:return ShotCue::Sand;
        case Surface::Path:return ShotCue::Hard;
        case Surface::Green:return ShotCue::GreenBounce;
        case Surface::Rough:case Surface::Woodland:return ShotCue::RoughBounce;
        default:return ShotCue::Turf;
        }
    }
    ShotCue holeOut(){
        if(cup || water)return ShotCue::None;
        cup=true;
        return ShotCue::Cup;
    }
};

inline constexpr int ShotSampleRate=24000;
inline constexpr std::array<double,std::size_t(ShotCue::Count)> ShotSeconds{
    0.,.11,.13,.17,.07,.11,.14,.13,.30,.36,.13,.11,.15,.08,.12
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
        // Band-limited attack plus a little off-axis turf/face noise. The
        // tonal modes die quickly so they read as taps, not synthesizer notes.
        const double attack=std::exp(-t/.0034);
        const double brush=t>0.007?std::exp(-(t-.007)/.019)*std::min(1.,(t-.007)/.005):0.;
        const auto damp=[=](double f,double decay){return std::sin(2.*Pi*f*t)*std::exp(-t/decay);};
        double x=0.;
        switch(cue) {
        case ShotCue::DriverStrike:
            x=.69*high*attack+.26*damp(2850,.008)+.22*damp(1970,.014)+.23*damp(610,.014);break;
        case ShotCue::Clean:
            x=.58*high*attack+.31*damp(1620,.011)+.22*damp(755,.017)+.25*lp*brush;break;
        case ShotCue::WedgeStrike:
            x=.65*high*attack+.31*damp(2340,.007)+.14*damp(1080,.012)+.33*lp*brush;break;
        case ShotCue::RoughStrike:
            x=.39*high*attack+.32*damp(1040,.009)+.27*damp(385,.024)+.55*lp*brush;break;
        case ShotCue::Mishit:
            x=.43*lp*std::exp(-t/.021)+.29*damp(285,.022)+.16*damp(970,.008)+.28*high*attack;break;
        case ShotCue::SandStrike:
            x=(.74*lp+.52*high)*std::exp(-t/.012)+.56*lp*brush+.23*damp(282,.016);break;
        case ShotCue::Putter:
            x=.38*damp(1215,.009)+.22*damp(2640,.005)+.35*high*attack;break;
        case ShotCue::GreenBounce:
            x=.35*damp(325,.012)+.40*lp*std::exp(-t/.012)+.21*high*attack;break;
        case ShotCue::RoughBounce:
            x=.31*damp(205,.016)+.42*lp*std::exp(-t/.018)+.33*lp*brush;break;
        case ShotCue::Turf:
            x=.35*damp(266,.016)+.45*lp*std::exp(-t/.014)+.22*high*attack;break;
        case ShotCue::Sand:
            x=(.62*lp+.27*high)*std::exp(-t/.020)+.19*damp(170,.015);break;
        case ShotCue::Hard:
            x=.33*damp(2550,.014)+.24*damp(1510,.020)+.41*high*attack;break;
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
        const double fade=std::clamp(t/.0007,0.,1.)*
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
