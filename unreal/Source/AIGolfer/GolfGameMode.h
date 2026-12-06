#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GolfGameMode.generated.h"
UCLASS()
class AIGOLFER_API AGolfGameMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    AGolfGameMode();
    void StartPlay() override;
};
