#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "GolfRoundHUD.generated.h"

UCLASS()
class AIGOLFER_API AGolfRoundHUD : public AHUD
{
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
};
