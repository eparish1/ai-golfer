#include "GolfGameMode.h"
#include "GolfWalker.h"
#include "GolfRoundHUD.h"
#include "GolfClubhouseUI.h"
#include "Kismet/GameplayStatics.h"
#include "GolfTreeDensity.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
AGolfGameMode::AGolfGameMode()
{
    DefaultPawnClass = AGolfWalker::StaticClass();
    HUDClass = AGolfRoundHUD::StaticClass();
}

void AGolfGameMode::InitGame(const FString& MapName,const FString& Options,FString& ErrorMessage)
{
    if(UGameplayStatics::GetCurrentLevelName(this,true)==TEXT("Entry")){
        DefaultPawnClass=nullptr;
        SpectatorClass=nullptr;
        HUDClass=AGolfClubhouseHUD::StaticClass();
        PlayerControllerClass=AGolfClubhouseController::StaticClass();
        bStartPlayersAsSpectators=true;
    }
    Super::InitGame(MapName,Options,ErrorMessage);
}

void AGolfGameMode::StartPlay()
{
    const bool bLightTrees = FParse::Param(FCommandLine::Get(), TEXT("GolfLightTrees"));
    const bool bReportPines = FParse::Param(FCommandLine::Get(), TEXT("GolfFullRound"));
    if (UWorld* World = GetWorld(); World && (bLightTrees || bReportPines))
    {
        const bool bTreeRenderBudget = FParse::Param(FCommandLine::Get(), TEXT("GolfTreeRenderBudget"));
        int32 BudgetedClusters = 0;
        int32 TexturedPines = 0;
        int32 OtherManagedPines = 0;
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
            const bool bKnownPine = Path.StartsWith(TEXT("/Game/AIGolfer/Vegetation/Preview/pine/"))
                || Path.StartsWith(TEXT("/Game/AIGolfer/Vegetation/pine/"));
            const bool bLegacyTree = bKnownPine
                || Path.StartsWith(TEXT("/Game/AIGolfer/Vegetation/Preview/broadleaf/"))
                || Path.StartsWith(TEXT("/Game/AIGolfer/Vegetation/broadleaf/"));
            const bool bTaggedTree = Actor->ActorHasTag(NativeTreeTag);
            const int32 Count = Trees->GetInstanceCount();
            if (bReportPines && (bKnownPine || (bTaggedTree && Mesh->GetName().Contains(TEXT("pine")))))
            {
                const bool bTextured = Path.Contains(TEXT("/pine/augusta_pine_v2_"))
                    || Path.Contains(TEXT("/pine/augusta_pine_v3_"))
                    || Path.Contains(TEXT("/pine/augusta_pine_v4_"));
                (bTextured ? TexturedPines : OtherManagedPines) += Count;
                UE_LOG(LogTemp, Display, TEXT("Augusta pines: %s (%d instances, %d asset LODs)"),
                    *Path, Count, Mesh->GetNumLODs());
            }
            // Leave small groups and non-tree landscaping alone.
            if (!bLightTrees || Count < 20 || (!bTaggedTree && !bLegacyTree))
            {
                continue;
            }
            if (bTreeRenderBudget)
            {
                constexpr int32 MaxEndCm = 37500;
                constexpr int32 FadeStartCm = 32500;
                const int32 AuthoredEnd = Trees->InstanceEndCullDistance;
                if (AuthoredEnd <= 0 || AuthoredEnd > MaxEndCm)
                {
                    const int32 AuthoredStart = Trees->InstanceStartCullDistance;
                    Trees->SetCullDistances(AuthoredStart > 0 ? FMath::Min(AuthoredStart, FadeStartCm)
                        : FadeStartCm, MaxEndCm);
                }
                // Keep lighting and shadows on the rest of the course.
                Trees->SetCastShadow(false);
                ++BudgetedClusters;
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
        if (bReportPines)
        {
            UE_LOG(LogTemp, Display, TEXT("Augusta pines [%s]: %d textured, %d other managed pine instances before thinning"),
                *World->GetMapName(), TexturedPines, OtherManagedPines);
        }
        if (bLightTrees)
        {
            UE_LOG(LogTemp, Display, TEXT("Light trees: removed %d of %d instances; render budget on %d groups"),
                Removed, Total, BudgetedClusters);
        }
    }
    Super::StartPlay();
}
