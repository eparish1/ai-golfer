#include "GolfLandscapeLibrary.h"
#include "Editor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Landscape.h"
#include "LandscapeInfo.h"
#include "Materials/MaterialInterface.h"
#include "Materials/Material.h"
#include "Materials/MaterialExpressionTextureSample.h"
#include "Engine/Texture2D.h"
#include "Misc/FileHelper.h"
#include "ScopedTransaction.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "StaticMeshResources.h"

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
    if (TActorIterator<ALandscapeProxy> It(World); It)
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

AActor* UGolfLandscapeLibrary::PlaceTrees(UStaticMesh* Mesh, const TArray<FVector>& Locations,
    const TArray<float>& Heights, const FString& Label, float CullDistanceCm, bool bAnchorAtOrigin)
{
    if (!GEditor || !Mesh || Locations.Num() == 0 || Locations.Num() != Heights.Num()
        || Locations.Num() > 10000 || CullDistanceCm <= 0)
        return nullptr;
    UWorld* World = GEditor->GetEditorWorldContext().World();
    if (!World) return nullptr;
    for (TActorIterator<AActor> It(World); It; ++It)
        if (It->GetActorLabel() == Label) return nullptr;
    const FBox Box = Mesh->GetBoundingBox();
    const double ModelHeight = Box.Max.Z - Box.Min.Z;
    if (ModelHeight <= 0.01) return nullptr;
    for (int32 I=0; I<Locations.Num(); ++I)
        if (Locations[I].ContainsNaN() || !FMath::IsFinite(Heights[I]) || Heights[I]<50 || Heights[I]>5000)
            return nullptr;
    const FScopedTransaction Transaction(NSLOCTEXT("AIGolfer", "PlaceTrees", "Place golf trees"));
    AActor* Actor = World->SpawnActor<AActor>();
    if (!Actor) return nullptr;
    Actor->SetActorLabel(Label);
    auto* Instances = NewObject<UHierarchicalInstancedStaticMeshComponent>(Actor, NAME_None, RF_Transactional);
    Actor->AddInstanceComponent(Instances);
    Actor->SetRootComponent(Instances);
    Instances->SetStaticMesh(Mesh);
    Instances->SetMobility(EComponentMobility::Static);
    Instances->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Instances->SetCullDistances(FMath::RoundToInt(CullDistanceCm*0.85f), FMath::RoundToInt(CullDistanceCm));
    Instances->RegisterComponent();
    // Asymmetric crowns put the box center well away from the trunk.
    // Project pines are authored at the trunk origin; old assets keep box centering.
    const FVector Bottom(bAnchorAtOrigin ? 0. : Box.GetCenter().X,
        bAnchorAtOrigin ? 0. : Box.GetCenter().Y, Box.Min.Z);
    TArray<FTransform> Transforms;
    Transforms.Reserve(Locations.Num());
    for (int32 I=0; I<Locations.Num(); ++I)
    {
        const double Scale = Heights[I] / ModelHeight;
        const FQuat Rotation(FVector::UpVector, FMath::Fmod(I*2.39996323, 2*PI));
        const FVector Position = Locations[I] - Rotation.RotateVector(Bottom*Scale);
        Transforms.Emplace(Rotation, Position, FVector(Scale));
    }
    Instances->AddInstances(Transforms, false, true, true);
    Actor->MarkPackageDirty();
    return Actor;
}

int32 UGolfLandscapeLibrary::CountMeshTriangles(UStaticMesh* Mesh, int32 LODIndex)
{
    if (!Mesh || !Mesh->GetRenderData() || !Mesh->GetRenderData()->LODResources.IsValidIndex(LODIndex))
        return -1;
    return Mesh->GetRenderData()->LODResources[LODIndex].GetNumTriangles();
}

bool UGolfLandscapeLibrary::ReplaceTeaOliveSurface(UMaterial* Preview, const FString& SourceName, UTexture2D* Baked)
{
    if (!Preview || !Baked || !SourceName.StartsWith(TEXT("T_Surface_"))) return false;
    const FString Root=TEXT("/Game/AIGolfer/Generated/");
    const FString Legacy=Root+TEXT("AugustaFrontNine/TurfPreview/");
    bool Allowed=Preview->GetPathName().StartsWith(Legacy+TEXT("M_TeaOlive_"))
        && Baked->GetPathName().StartsWith(Legacy+TEXT("T_TeaOliveSurface_"));
    const TCHAR* Courses[]={TEXT("AugustaFrontNine"), TEXT("AugustaBackNine"), TEXT("AugustaBackNineSmooth")};
    for (const TCHAR* Course : Courses)
    {
        const FString Folder=Root+Course+TEXT("/TurfPolish/");
        Allowed |= Preview->GetPathName().StartsWith(Folder+TEXT("M_AugustaTurf_"))
            && Baked->GetPathName().StartsWith(Folder+TEXT("T_AugustaAlbedo_"));
    }
    if (!Allowed) return false;

    UMaterialExpressionTextureSample* Match=nullptr;
    for (const auto& Expression : Preview->GetExpressions())
    {
        auto* Sample=Cast<UMaterialExpressionTextureSample>(Expression.Get());
        if (Sample && Sample->Texture && Sample->Texture->GetName()==SourceName)
        {
            if (Match) return false;
            Match=Sample;
        }
    }
    if (!Match) return false;
    Preview->Modify();
    Match->Modify();
    Match->Texture=Baked;
    Preview->PostEditChange();
    Preview->MarkPackageDirty();
    return true;
}
