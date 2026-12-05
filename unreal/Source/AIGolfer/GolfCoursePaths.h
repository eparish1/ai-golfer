#pragma once

#include "CoreMinimal.h"

// GetMapName can have an editor PIE prefix. Match the full authored suffix.
inline const TCHAR* BackNineFolder(const FString& MapName)
{
    if(MapName.EndsWith(TEXT("AugustaBackNineSmooth"))) return TEXT("back-nine-smooth");
    if(MapName.EndsWith(TEXT("AugustaBackNine"))) return TEXT("back-nine");
    return nullptr;
}
