#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GolfPinVisual.generated.h"

class UProceduralMeshComponent;

UCLASS()
class AIGOLFER_API AGolfPinVisual : public AActor
{
    GENERATED_BODY()
public:
    AGolfPinVisual();
    bool Place(const FVector& Point,const FVector& Up,const FVector& Wind,bool bPebble);
    virtual void Tick(float DeltaSeconds) override;

private:
    UPROPERTY()
    TObjectPtr<UProceduralMeshComponent> Cup;
    UPROPERTY()
    TObjectPtr<UProceduralMeshComponent> Pole;
    UPROPERTY()
    TObjectPtr<UProceduralMeshComponent> Cloth;
    TArray<FVector> ClothPositions,ClothNormals;
    TArray<FLinearColor> ClothColors;
    double WindSpeed=0.;
    bool bPebbleFlag=false;
    void BuildCloth(bool bCreate);
};
