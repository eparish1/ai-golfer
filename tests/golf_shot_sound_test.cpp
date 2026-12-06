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
    ContactCues ground;
    assert(ground.impact(Surface::Bunker)==ShotCue::Sand);
    assert(ground.impact(Surface::Fairway)==ShotCue::None);
    assert(ground.impact(Surface::Water)==ShotCue::Splash);
    assert(ground.impact(Surface::Water)==ShotCue::None);
    assert(ground.holeOut()==ShotCue::None);
    ContactCues green;
    assert(green.impact(Surface::Green)==ShotCue::Turf);
    assert(green.holeOut()==ShotCue::Cup);
    assert(green.holeOut()==ShotCue::None);
    ContactCues path;
    assert(path.impact(Surface::Path)==ShotCue::Hard);
    ContactCues firstWater;
    assert(firstWater.impact(Surface::Water)==ShotCue::Splash);
    assert(firstWater.impact(Surface::Path)==ShotCue::None);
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
    assert(frames*sizeof(std::int16_t)<100000);
    std::cout<<"Nine bounded shot sounds and contact routing passed ("<<frames*sizeof(std::int16_t)<<" PCM bytes)\n";
}
