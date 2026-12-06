#include "GolfTreeDensity.h"
#include <cassert>

int main()
{
    for (unsigned Start = 0; Start < 5000; Start += 500)
    {
        unsigned Kept = 0;
        for (unsigned Index = Start; Index < Start + 500; ++Index)
        {
            Kept += GolfTreeDensity::Keep(Index);
        }
        assert(Kept > 260 && Kept < 340);
    }
}
