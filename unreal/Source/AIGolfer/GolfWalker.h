#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GolfWalker.generated.h"

class UCameraComponent;
class AGolfBall;

UCLASS()
class AIGOLFER_API AGolfWalker : public ACharacter
{
    GENERATED_BODY()
public:
    AGolfWalker();
    virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UCameraComponent> Camera;
    void Forward(float Value);
    void Right(float Value);
    void LookYaw(float Value);
    void LookPitch(float Value);
    void Sprint();
    void StopSprint();
    void ToggleFly();
    void Vertical(float Value);
    void ResetToTee();
    void CaptureScreenshot();
    void CycleReferenceView();
    void HitShot();
    void NextClub();
    void PreviousClub();
    void ResetBall();
    void ShowShot();
    void GoToBall();
    void ToggleFollow();
    void PowerUp();
    void PowerDown();
    void LoftUp();
    void LoftDown();
    void SpinUp();
    void SpinDown();
    void AxisLeft();
    void AxisRight();
    void StimpUp();
    void StimpDown();
    void DropBall();
    void ClearShotAdjustments();
    void EndFollow();
    int32 ClubIndex=2;
    int32 Strokes=0,Penalties=0;
    double Power=1.,LoftOffset=0.,SpinOffset=0.,SpinAxis=0.,Stimp=10.;
    bool bFollowing=false;
    UPROPERTY()
    TObjectPtr<AGolfBall> Ball;
    bool EnsureBall();
    int32 ReferenceView = -1;
    FVector TeeLocation;
    FRotator TeeRotation;
    virtual void BeginPlay() override;
    bool bFlying = false;
};
