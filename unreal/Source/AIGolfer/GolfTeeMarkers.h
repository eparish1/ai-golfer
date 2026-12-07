#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GolfTeeMarkers.generated.h"

class UProceduralMeshComponent;

UCLASS()
class AIGOLFER_API AGolfTeeMarkers : public AActor
{
    GENERATED_BODY()
public:
    AGolfTeeMarkers();
    bool Place(const FVector* Points,const FVector* Normals,const FVector& Forward,bool bPebble);

private:
    UPROPERTY()
    TObjectPtr<UProceduralMeshComponent> Left;
    UPROPERTY()
    TObjectPtr<UProceduralMeshComponent> Right;
};
