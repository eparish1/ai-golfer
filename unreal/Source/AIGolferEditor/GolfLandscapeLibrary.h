#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "GolfLandscapeLibrary.generated.h"
class ALandscape;
class UMaterial;
class UMaterialInterface;
class UTexture2D;
class UStaticMesh;
UCLASS()
class AIGOLFEREDITOR_API UGolfLandscapeLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    // Editor-only. Refuses a second landscape; does not save or destroy user assets.
    UFUNCTION(BlueprintCallable, Category="AI Golfer|Editor")
    static ALandscape* ImportHeightfield(const FString& RawPath, int32 Size,
        FVector Scale, UMaterialInterface* Material);
    UFUNCTION(BlueprintCallable, Category="AI Golfer|Editor")
    static int32 CountMeshTriangles(UStaticMesh* Mesh, int32 LODIndex);
    // Only accepts the generated experiment duplicate, never the baseline.
    UFUNCTION(BlueprintCallable, Category="AI Golfer|Editor")
    static bool ReplaceTeaOliveSurface(UMaterial* Preview, const FString& SourceName, UTexture2D* Baked);
    UFUNCTION(BlueprintCallable, Category="AI Golfer|Editor")
    static AActor* PlaceTrees(UStaticMesh* Mesh, const TArray<FVector>& Locations,
        const TArray<float>& Heights, const FString& Label, float CullDistanceCm, bool bAnchorAtOrigin = false);
};
