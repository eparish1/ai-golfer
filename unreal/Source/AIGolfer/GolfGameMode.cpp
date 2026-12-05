#include "GolfGameMode.h"
#include "GolfWalker.h"
AGolfGameMode::AGolfGameMode()
{
    DefaultPawnClass = AGolfWalker::StaticClass();
}
