#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GolfPhysics.h"
#include "GolfBall.generated.h"
class UStaticMeshComponent;

UCLASS()
class AIGOLFER_API AGolfBall : public AActor
{
    GENERATED_BODY()
public:
    AGolfBall();
    virtual void Tick(float DeltaSeconds) override;
    bool PlaceAt(const FVector& Near);
    bool Hit(const golf::Launch& Shot,bool bPutt=false);
    bool IsHoled() const { return State.phase==golf::Phase::Holed; }
    bool OnGreen() const;
    bool DropAtPreviousLie();
    bool HasCup() const { return bHasCup; }
    void SetStimp(double Feet) { Stimp=FMath::Clamp(Feet,5.,15.); }
    double DistanceToCupYards() const;
    virtual void CalcCamera(float DeltaTime,FMinimalViewInfo& OutResult) override;
    bool IsMoving() const { return State.phase==golf::Phase::Flight || State.phase==golf::Phase::Roll; }
    bool IsInWater() const { return State.phase==golf::Phase::Water; }
    void SetWind(FVector WindMps);
    FString Summary() const;
protected:
    virtual void BeginPlay() override;
private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UStaticMeshComponent> Mesh;
    golf::Ball State;
    golf::Air Air;
    golf::Vec Start, Landing, Cup;
    bool bHasCup=false,bPuttShot=false;
    double Stimp=10.;
    TArray<FVector> Trail;
    double TrailClock=0;
    FVector CameraForward=FVector::ForwardVector;
    void FindCup();
    void DrawCourseMarkers() const;
    double Accumulator=0, FlightTime=0, Apex=0;
    bool HasLanding=false, HasShot=false;
    TArray<uint8> SurfaceBytes;
    uint32 Cols=0,Rows=0;
    double Width=0,Depth=0;
    FVector CourseCenter=FVector::ZeroVector;
    void LoadSurface();
    golf::Surface SurfaceAt(FVector World) const;
    bool GroundAt(FVector World,FHitResult& Hit) const;
    void Advance();
};
