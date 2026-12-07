#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GolfPhysics.h"
#include "GolfShotSound.h"
#include "GolfBall.generated.h"
class UStaticMeshComponent;
class UProceduralMeshComponent;
class USoundAttenuation;

struct FGolfShortPreview {
    TArray<FVector> Flight, Run;
    FVector Contact=FVector::ZeroVector, Finish=FVector::ZeroVector;
    bool bContact=false, bFinish=false, bWater=false, bCup=false;
};

UCLASS()
class AIGOLFER_API AGolfBall : public AActor
{
    GENERATED_BODY()
public:
    AGolfBall();
    virtual void Tick(float DeltaSeconds) override;
    bool PlaceAt(const FVector& Near);
    bool Hit(const golf::Launch& Shot,double StrikeError=0.,golf::StrikeKind Kind=golf::StrikeKind::Iron);
    bool Putt(double SpeedMps, double Yaw);
    void SetCup(const FVector& Point) { Cup=Point; bHasCup=true; }
    bool IsHoled() const { return State.phase==golf::Phase::Holed; }
    bool IsOutOfBounds() const { return State.phase==golf::Phase::OutOfBounds; }
    bool NeedsRelief() const { return IsInWater() || IsOutOfBounds(); }
    bool HasSurfaceData() const { return !SurfaceBytes.IsEmpty(); }
    bool IsGreenAt(const FVector& Point) const { return SurfaceAt(Point)==golf::Surface::Green; }
    bool IsOnGreen() const { return IsGreenAt(GetActorLocation()); }
    bool IsMoving() const { return State.phase==golf::Phase::Flight || State.phase==golf::Phase::Roll; }
    bool IsInWater() const { return State.phase==golf::Phase::Water; }
    void SetWind(FVector WindMps,double WindShear=0.);
    FString Summary() const;
    golf::Surface LieSurface() const { return SurfaceAt(GetActorLocation()); }
    bool LieNormal(FVector& Normal) const;
    bool SampleGreen(const FVector& Near,FVector& Point,FVector& Up) const;
    int32 SampleTeeMarker(const FVector& Near,FVector& Point,FVector& Up) const;
    void PreviewShortShot(const golf::Launch& Shot,FGolfShortPreview& Out) const;
    void PreviewPutt(double SpeedMps,double Yaw,TArray<FVector>& Points) const;
    const TArray<FVector>& FlightTrail() const { return Trail; }
    bool HasShotData() const { return HasShot; }
    bool GetDistances(double& CarryYards,double& TotalYards) const;
protected:
    virtual void BeginPlay() override;
private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UStaticMeshComponent> Mesh;
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UProceduralMeshComponent> DimpleMesh;
    FQuat DisplayRotation=FQuat::Identity;
    void PrepareVisualBall();
    UPROPERTY(Transient)
    TObjectPtr<USoundAttenuation> ShotAttenuation;
    golf::ContactCues ShotContacts;
    void PrepareShotSound();
    void PlayShotCue(golf::ShotCue Cue,const FVector& Point,double Volume,double Pitch=1.);
    golf::Ball State;
    golf::Air Air;
    golf::Vec Start, Landing;
    TArray<FVector> Trail;
    double Accumulator=0, FlightTime=0, Apex=0, ShotTime=0;
    bool HasLanding=false, HasShot=false;
    TArray<uint8> SurfaceBytes;
    uint32 Cols=0,Rows=0;
    double Width=0,Depth=0;
    FVector CourseCenter=FVector::ZeroVector, Cup=FVector::ZeroVector;
    bool bHasCup=false;
    bool InCourse(FVector World) const;
    bool ReadyToStrike() const;
    void BeginShot();
    void LoadSurface();
    golf::Surface SurfaceAt(FVector World) const;
    bool GroundAt(FVector World,FHitResult& Hit) const;
    void Advance();
};
