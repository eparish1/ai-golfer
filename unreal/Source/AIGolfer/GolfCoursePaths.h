#pragma once

#include "CoreMinimal.h"

// GetMapName can have an editor PIE prefix. Match the full authored suffix.
inline bool IsFrontNine(const FString& MapName)
{
    return MapName.EndsWith(TEXT("AugustaFrontNine"));
}

inline const TCHAR* NineFolder(const FString& MapName)
{
    if(IsFrontNine(MapName))return TEXT("front-nine");
    if(MapName.EndsWith(TEXT("AugustaBackNineSmooth")))return TEXT("back-nine-smooth");
    if(MapName.EndsWith(TEXT("AugustaBackNine")))return TEXT("back-nine");
    return nullptr;
}

inline const TCHAR* BackNineFolder(const FString& MapName)
{
    if(MapName.EndsWith(TEXT("AugustaBackNineSmooth"))) return TEXT("back-nine-smooth");
    if(MapName.EndsWith(TEXT("AugustaBackNine"))) return TEXT("back-nine");
    return nullptr;
}
