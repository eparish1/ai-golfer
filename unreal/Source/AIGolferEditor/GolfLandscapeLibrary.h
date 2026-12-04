#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "GolfLandscapeLibrary.generated.h"
class ALandscape;
class UMaterialInterface;
UCLASS()
class AIGOLFEREDITOR_API UGolfLandscapeLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    // Editor-only. Refuses a second landscape; does not save or destroy user assets.
    UFUNCTION(BlueprintCallable, Category="AI Golfer|Editor")
    static ALandscape* ImportHeightfield(const FString& RawPath, int32 Size,
        FVector Scale, UMaterialInterface* Material);
};
