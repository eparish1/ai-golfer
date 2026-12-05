#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GolfWaterSurface.generated.h"
class UProceduralMeshComponent;
class UMaterialInterface;
UCLASS()
class AIGOLFER_API AGolfWaterSurface : public AActor
{
    GENERATED_BODY()
public:
    AGolfWaterSurface();
    UFUNCTION(BlueprintCallable, Category="AI Golfer|Water")
    bool BuildSurface(const TArray<FVector>& Vertices, const TArray<int32>& Triangles,
                      UMaterialInterface* Material);
private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UProceduralMeshComponent> Surface;
};
