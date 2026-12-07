#pragma once
#include "GolfConditions.h"
#include "GolfSwing.h"
#include <array>
#include <cstddef>

// Game calibration, not manufacturer specs or a fitting model. Launch inputs
// are in degrees, mph and rpm; the integrator still runs in SI units.
namespace golf {
enum ClubId { Driver, Wood3, Hybrid4, Iron4, Iron5, Iron6, Iron7, Iron8, Iron9,
              PitchingWedge, GapWedge, SandWedge, LobWedge, Putter, ClubCount };
enum class FlightWindow { Stock, Low, High };

struct ClubSpec {
    double loft, dynamicLoft, attack, ballMph, stockRpm;
};
inline constexpr std::array<ClubSpec,ClubCount> ClubBag{{
    {10.5,16.0, 2.0,167,2800}, // Driver
    {15.0,17.2,-1.2,150,3400}, // 3 wood
    {21.0,19.5,-2.0,136,4200}, // 4 hybrid
    {23.0,19.0,-3.0,132,4700}, // 4 iron
    {26.0,20.0,-3.4,127,5100}, // 5 iron
    {30.0,21.4,-3.8,122,5800}, // 6 iron
    {34.0,23.0,-4.0,116,6500}, // 7 iron
    {38.0,25.8,-4.3,109,7300}, // 8 iron
    {42.0,29.1,-4.6,101,8100}, // 9 iron
    {46.0,32.5,-4.8, 94,8900}, // Pitching wedge
    {50.0,37.0,-4.8, 86,9300}, // Gap wedge
    {56.0,41.8,-4.6, 76,9200}, // Sand wedge
    {60.0,47.0,-4.3, 68,8500}, // Lob wedge
    { 3.0, 0.0, 0.0,  0,   0}, // Putter uses its own ground launch
}};
inline Launch clubLaunch(const ClubSpec& club,Surface lie,double charge,double strike,
                         double aim,FlightWindow window=FlightWindow::Stock) {
    const double p=std::clamp(charge,.14,SwingLimit);
    const double e=std::clamp(strike,-1.,1.);
    const bool driver=club.loft<=11.;
    const double loftChange=(window==FlightWindow::Low?-7.:window==FlightWindow::High?6.:0.)
        *(driver?.60:1.);
    const double speedScale=window==FlightWindow::Low?.94:window==FlightWindow::High?(driver?.89:.96):1.;
    const double dynamic=std::clamp(club.dynamicLoft+loftChange+1.6*e+2.0*(1.-std::min(p,1.)),4.,58.);
    const double loft=std::max(4.,dynamic-club.attack);
    const double neutralLoft=std::max(4.,club.dynamicLoft-club.attack);
    const double loftRatio=std::sin(loft*Pi/180.)/std::sin(neutralLoft*Pi/180.);
    // Approximate face-to-path contribution to start line and spin axis.
    // The same miss tilts the axis more at lower spin loft.
    const double faceToPath=6.0*e;
    const double axis=std::clamp(std::atan2(std::sin(faceToPath*Pi/180.),
        std::sin(loft*Pi/180.))*180./Pi,-28.,28.);
    Launch shot{club.ballMph*p*speedScale*strikeEfficiency(e,false),
        std::clamp(.82*dynamic+.18*club.attack,3.,53.),
        std::clamp(club.stockRpm*std::pow(p,.78)*loftRatio*(1.-.22*e*e),0.,11500.),
        axis,aim+.77*faceToPath};
    // Hitting driver off the deck is possible, but penalizes low-loft contact.
    if(driver && lie!=Surface::Tee){
        shot.mph*=.88;
        shot.elevation=std::max(3.,shot.elevation-3.);
    }
    return applyLie(shot,lie);
}
}
