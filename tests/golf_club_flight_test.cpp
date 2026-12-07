#include "GolfClubs.h"
#include <cassert>
#include <iomanip>
#include <iostream>
using namespace golf;

struct Flight { double carry, apex, side, landingAngle; };
static Flight measure(Launch l,Air air={}) {
    Ball ball=launch({0,0,Radius},l);
    double apex=0.;
    for(int i=0;i<240*20;++i) {
        const auto before=ball;
        flight(ball,air);
        apex=std::max(apex,ball.pos.z-Radius);
        if(ball.pos.z<=Radius){
            const double t=(before.pos.z-Radius)/(before.pos.z-ball.pos.z);
            const Vec land=before.pos+(ball.pos-before.pos)*t;
            const Vec vel=before.vel+(ball.vel-before.vel)*t;
            return {land.x/.9144,apex/.9144,land.y/.9144,
                std::atan2(-vel.z,std::hypot(vel.x,vel.y))*180./Pi};
        }
    }
    assert(false && "Shot did not land");
    return {};
}
int main() {
    static_assert(ClubCount==14 && Putter==ClubCount-1);
    const std::array<const char*,Putter> names{"Driver","3W","4H","4i","5i","6i","7i","8i","9i","PW","GW","SW","LW"};
    double last=1000.;
    for(int c=Driver;c<Putter;++c){
        const auto shot=clubLaunch(ClubBag[c],c==Driver?Surface::Tee:Surface::Fairway,1.,0.,0.);
        const auto f=measure(shot);
        assert(f.carry<last-5. && f.carry>65. && f.carry<285.);
        assert(f.apex>10. && f.apex<48. && std::abs(f.side)<1e-10);
        last=f.carry;
        std::cout<<std::fixed<<std::setprecision(1)<<names[c]<<": "<<f.carry<<" yd carry, "
                 <<f.apex<<" yd apex, "<<f.landingAngle<<" deg descent, "<<std::setprecision(0)<<shot.rpm<<" rpm\n";
    }

    const auto& seven=ClubBag[Iron7];
    const auto low=clubLaunch(seven,Surface::Fairway,1.,0.,0.,FlightWindow::Low);
    const auto stock=clubLaunch(seven,Surface::Fairway,1.,0.,0.);
    const auto high=clubLaunch(seven,Surface::Fairway,1.,0.,0.,FlightWindow::High);
    const auto lowFlight=measure(low), stockFlight=measure(stock), highFlight=measure(high);
    assert(low.rpm<stock.rpm && stock.rpm<high.rpm);
    assert(low.elevation<stock.elevation && stock.elevation<high.elevation);
    assert(lowFlight.apex<stockFlight.apex && stockFlight.apex<highFlight.apex);
    assert(lowFlight.landingAngle<stockFlight.landingAngle && stockFlight.landingAngle<highFlight.landingAngle);
    std::cout<<std::setprecision(1)<<"7i low/stock/high apex (yd): "<<lowFlight.apex<<"/"<<stockFlight.apex<<"/"<<highFlight.apex<<"\n";
    const auto early=clubLaunch(seven,Surface::Fairway,1.,-.55,0.);
    const auto late=clubLaunch(seven,Surface::Fairway,1.,.55,0.);
    assert(early.yawDeg<0. && late.yawDeg>0. && early.axisDeg<0. && late.axisDeg>0.);
    assert(measure(early).side<0. && measure(late).side>0.);
    assert(late.mph<stock.mph);
    assert(measure(clubLaunch(seven,Surface::Fairway,.75,0.,0.)).carry<stockFlight.carry);
    const auto rough=clubLaunch(seven,Surface::Rough,1.,0.,0.);
    assert(rough.rpm<stock.rpm && rough.mph<stock.mph && measure(rough).carry<stockFlight.carry);
    assert(clubLaunch(ClubBag[Driver],Surface::Fairway,1.,0.,0.).mph<ClubBag[Driver].ballMph);

    const auto tilted=launch({},late);
    assert(std::abs(dot(tilted.vel,tilted.spin))<1e-8);
    assert(std::abs(norm(tilted.spin)-late.rpm*2.*Pi/60.)<1e-10);
    // A spin axis pointing down the flight path cannot produce lift.
    assert(std::abs(acceleration({50,0,0},{650,0,0},{}).z+G)<1e-10);
    assert(acceleration({50,0,0},{0,-650,0},{}).z>-G);
    // Higher backspin removes more forward speed on the same first green contact.
    Ball check{{},{11,0,-15},{0,-650,0},Phase::Flight};
    Ball run=check;
    run.spin={0,-125,0};
    impact(check,{0,0,1},Surface::Green);
    impact(run,{0,0,1},Surface::Green);
    assert(check.vel.x<run.vel.x);
}
