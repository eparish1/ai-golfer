#pragma once

#include "CoreMinimal.h"
#include "Engine/TimerHandle.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "GolfClubhouse.h"
#include "GolfClubhouseUI.generated.h"

UCLASS()
class AIGOLFER_API AGolfClubhouseController : public APlayerController
{
    GENERATED_BODY()
public:
    void BeginPlay() override;
    void SetupInputComponent() override;
    const golf::Clubhouse& Menu() const {return State;}
    bool bAugustaReady=false, bPebbleReady=false;
private:
    void UseMenuInput();
    void RefreshCourses();
    void Accept();
    void Back();
    void Move();
    void Click();
    void StartRound(bool bPebble);
    void RecoverTravel();
    golf::Clubhouse State;
    bool bOriginalBack=false;
    FTimerHandle TravelTimeout;
};

class UTexture2D;

UCLASS()
class AIGOLFER_API AGolfClubhouseHUD : public AHUD
{
    GENERATED_BODY()
public:
    void BeginPlay() override;
    void DrawHUD() override;

private:
    UPROPERTY(Transient) TObjectPtr<UTexture2D> TitleArt;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> AugustaArt;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> PebbleArt;
};
