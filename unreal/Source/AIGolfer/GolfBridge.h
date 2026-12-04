#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GolfBridge.generated.h"
class UProceduralMeshComponent;
class UMaterialInterface;
UCLASS()
class AIGOLFER_API AGolfBridge : public AActor
{
    GENERATED_BODY()
public:
    AGolfBridge();
    UFUNCTION(BlueprintCallable, Category="AI Golfer|Architecture")
    bool BuildBridge(const TArray<FVector>& Vertices, const TArray<int32>& Triangles,
        const TArray<FVector>& Normals, const TArray<FVector2D>& UV, UMaterialInterface* Material,
        int32 StoneIndexCount, UMaterialInterface* DeckMaterial);
private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UProceduralMeshComponent> Mesh;
};
