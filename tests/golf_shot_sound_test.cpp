#include "GolfShotSound.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <string>

int main(int argc,char** argv){
    using namespace golf;
    assert(strikeCue(Surface::Fairway,.01)==ShotCue::Clean);
    assert(strikeCue(Surface::Tee,-.4)==ShotCue::Mishit);
    assert(strikeCue(Surface::Bunker,0.)==ShotCue::SandStrike);
    assert(strikeCue(Surface::Tee,0.,StrikeKind::Wood)==ShotCue::DriverStrike);
    assert(strikeCue(Surface::Fairway,0.,StrikeKind::Wedge)==ShotCue::WedgeStrike);
    assert(strikeCue(Surface::Rough,0.)==ShotCue::RoughStrike);
    ContactCues ground;
    assert(ground.impact(Surface::Bunker,10.,1.)==ShotCue::Sand);
    assert(ground.impact(Surface::Fairway,5.,1.03)==ShotCue::None);
    assert(ground.impact(Surface::Fairway,.5,1.2)==ShotCue::None);
    assert(ground.impact(Surface::Fairway,3.,1.3)==ShotCue::Turf);
    assert(ground.impact(Surface::Woodland,2.,1.6)==ShotCue::RoughBounce);
    assert(ground.impact(Surface::Path,.9,1.8)==ShotCue::Hard);
    assert(ground.impact(Surface::Path,4.,2.)==ShotCue::None);
    assert(ground.impact(Surface::Water,0.,2.3)==ShotCue::Splash);
    assert(ground.impact(Surface::Water,0.,2.6)==ShotCue::None);
    assert(ground.holeOut()==ShotCue::None);
    ContactCues green;
    assert(green.impact(Surface::Green,6.,1.)==ShotCue::GreenBounce);
    assert(green.holeOut()==ShotCue::Cup);
    assert(green.holeOut()==ShotCue::None);
    assert(green.impact(Surface::Path,6.,2.)==ShotCue::None);
    ContactCues firstWater;
    assert(firstWater.impact(Surface::Water,0.,1.)==ShotCue::Splash);
    assert(firstWater.impact(Surface::Path,6.,2.)==ShotCue::None);
    assert(shotPCM(ShotCue::None).empty());

    std::size_t frames=0;
    for(std::size_t i=1;i<std::size_t(ShotCue::Count);++i){
        auto cue=ShotCue(i);
        const auto& pcm=shotPCM(cue);
        assert(pcm==synthesizeShot(cue));
        assert(pcm.size()==std::size_t(ShotSeconds[i]*ShotSampleRate));
        assert(pcm.front()==0&&pcm.back()==0);
        int peak=0;
        double power=0., dc=0.;
        for(auto sample:pcm){
            peak=std::max(peak,std::abs(int(sample)));
            const double unit=sample/32768.;
            power+=unit*unit;
            dc+=unit;
        }
        assert(peak>1200 && peak<30000);
        assert(power/pcm.size()>.0002 && power/pcm.size()<.05);
        assert(std::abs(dc/pcm.size())<.015);
        for(std::size_t j=1;j<i;++j)assert(pcm!=shotPCM(ShotCue(j)));
        frames+=pcm.size();
        if(argc==2){
            std::ofstream raw(std::string(argv[1])+"/"+std::to_string(i)+".pcm",std::ios::binary);
            raw.write(reinterpret_cast<const char*>(pcm.data()),pcm.size()*sizeof(pcm[0]));
            assert(raw.good());
        }
    }
    assert(frames*sizeof(std::int16_t)<112000);
    std::cout<<"Fourteen bounded shot sounds and contact routing passed ("<<frames*sizeof(std::int16_t)<<" PCM bytes)\n";
}
