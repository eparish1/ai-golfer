#include "GolfLandscapeLibrary.h"
#include "Editor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Landscape.h"
#include "LandscapeInfo.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "ScopedTransaction.h"

ALandscape* UGolfLandscapeLibrary::ImportHeightfield(const FString& RawPath,
    int32 Size, FVector Scale, UMaterialInterface* Material)
{
    if (!GEditor || (Size != 253 && Size != 505 && Size != 1009 && Size != 2017)
        || Scale.ContainsNaN() || Scale.X <= 0 || Scale.Y <= 0 || Scale.Z <= 0)
    {
        UE_LOG(LogTemp, Error, TEXT("AI Golfer: invalid landscape import settings"));
        return nullptr;
    }
    UWorld* World = GEditor->GetEditorWorldContext().World();
    if (!World || World->GetWorldPartition())
    {
        UE_LOG(LogTemp, Error, TEXT("AI Golfer: use an empty, non-World-Partition editor level"));
        return nullptr;
    }
    for (TActorIterator<ALandscapeProxy> It(World); It; ++It)
    {
        UE_LOG(LogTemp, Error, TEXT("AI Golfer: level already contains a landscape"));
        return nullptr;
    }
    TArray<uint8> Raw;
    if (!FFileHelper::LoadFileToArray(Raw, *RawPath) || Raw.Num() != 2 * Size * Size)
    {
        UE_LOG(LogTemp, Error, TEXT("AI Golfer: invalid little-endian R16 payload"));
        return nullptr;
    }
    TArray<uint16> Heights;
    Heights.SetNumUninitialized(Size * Size);
    for (int32 I = 0; I < Heights.Num(); ++I)
        Heights[I] = uint16(Raw[2*I]) | (uint16(Raw[2*I+1]) << 8);
    const FScopedTransaction Transaction(NSLOCTEXT("AIGolfer", "ImportLandscape", "Import golf landscape"));
    const FVector Origin(-0.5*(Size-1)*Scale.X, -0.5*(Size-1)*Scale.Y, 0);
    FActorSpawnParameters Spawn;
    Spawn.ObjectFlags |= RF_Transactional;
    ALandscape* Landscape = World->SpawnActor<ALandscape>(Origin, FRotator::ZeroRotator, Spawn);
    if (!Landscape) return nullptr;
    Landscape->SetActorLabel(TEXT("AI Golfer - Landscape"));
    Landscape->SetActorScale3D(Scale);
    Landscape->LandscapeMaterial = Material;
    TMap<FGuid, TArray<uint16>> HeightLayers;
    HeightLayers.Add(FGuid(), MoveTemp(Heights));
    TMap<FGuid, TArray<FLandscapeImportLayerInfo>> MaterialLayers;
    MaterialLayers.Add(FGuid(), TArray<FLandscapeImportLayerInfo>());
    // UE 5.7 uses native landscape edit layers. No world-partition proxies.
    Landscape->Import(FGuid::NewGuid(), 0, 0, Size-1, Size-1, 2, 63,
        HeightLayers, *RawPath, MaterialLayers, ELandscapeImportAlphamapType::Additive,
        TArrayView<const FLandscapeLayer>());
    Landscape->RegisterAllComponents();
    if (ULandscapeInfo* Info = Landscape->GetLandscapeInfo())
        Info->UpdateLayerInfoMap(Landscape);
    Landscape->PostEditChange();
    Landscape->MarkPackageDirty();
    return Landscape;
}
