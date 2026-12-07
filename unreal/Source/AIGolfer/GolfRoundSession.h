#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "GolfFullRound.h"
#include "GolfRoundSession.generated.h"

// Game instance survives OpenLevel; the two landscape worlds do not.
UCLASS()
class AIGOLFER_API UGolfRoundSession : public UGameInstanceSubsystem
{
    GENERATED_BODY()
public:
    golf::FullRound Card;
    bool bFromClubhouse=false, bUseOriginalBack=false;
    bool bResetAtFrontTee=false, bPebble=false;
};
