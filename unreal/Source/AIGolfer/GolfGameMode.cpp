#include "GolfGameMode.h"
#include "GolfWalker.h"
#include "GolfRoundHUD.h"
AGolfGameMode::AGolfGameMode()
{
    DefaultPawnClass = AGolfWalker::StaticClass();
    HUDClass = AGolfRoundHUD::StaticClass();
}
