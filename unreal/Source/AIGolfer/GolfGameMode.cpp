#include "GolfGameMode.h"
#include "GolfWalker.h"
#include "GolfRoundHUD.h"
#include "GolfTreeDensity.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
AGolfGameMode::AGolfGameMode()
{
    DefaultPawnClass = AGolfWalker::StaticClass();
    HUDClass = AGolfRoundHUD::StaticClass();
}

void AGolfGameMode::StartPlay()
{
    if (UWorld* World = GetWorld();
        World && FParse::Param(FCommandLine::Get(), TEXT("GolfLightTrees")))
    {
        int32 Removed = 0;
        int32 Total = 0;
        const FName NativeTreeTag(TEXT("AIGolferNativeTree"));
        // Each nine has its own world. Thin existing instances once, before
        // gameplay starts, without modifying map assets or rebuilding them.
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            AActor* Actor = *It;
            auto* Trees = Cast<UHierarchicalInstancedStaticMeshComponent>(Actor->GetRootComponent());
            const UStaticMesh* Mesh = Trees ? Trees->GetStaticMesh() : nullptr;
            if (!Mesh || Trees->GetCollisionEnabled() != ECollisionEnabled::NoCollision)
            {
                continue;
            }
            const FString Path = Mesh->GetPathName();
            const bool bLegacyTree = Path.StartsWith(TEXT("/Game/AIGolfer/Vegetation/Preview/pine/"))
                || Path.StartsWith(TEXT("/Game/AIGolfer/Vegetation/Preview/broadleaf/"))
                || Path.StartsWith(TEXT("/Game/AIGolfer/Vegetation/pine/"))
                || Path.StartsWith(TEXT("/Game/AIGolfer/Vegetation/broadleaf/"));
            const int32 Count = Trees->GetInstanceCount();
            // Leave small groups and non-tree landscaping alone.
            if (Count < 20 || (!Actor->ActorHasTag(NativeTreeTag) && !bLegacyTree))
            {
                continue;
            }
            Total += Count;
            TArray<int32> Remove;
            for (int32 Index = Count - 1; Index >= 0; --Index)
            {
                if (!GolfTreeDensity::Keep(static_cast<uint32>(Index)))
                {
                    Remove.Add(Index);
                }
            }
            if (Remove.Num() > 0 && Trees->RemoveInstances(Remove, true))
            {
                Removed += Remove.Num();
            }
        }
        UE_LOG(LogTemp, Display, TEXT("Light trees: removed %d of %d eligible instances"), Removed, Total);
    }
    Super::StartPlay();
}
