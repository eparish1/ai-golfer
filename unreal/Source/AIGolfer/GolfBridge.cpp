#include "GolfBridge.h"
#include "ProceduralMeshComponent.h"
#include "KismetProceduralMeshLibrary.h"
#include "Materials/MaterialInterface.h"
AGolfBridge::AGolfBridge()
{
    Mesh=CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Masonry"));
    SetRootComponent(Mesh);
    Mesh->SetMobility(EComponentMobility::Static);
    Mesh->bUseComplexAsSimpleCollision=true;
    Mesh->SetCollisionProfileName(TEXT("BlockAll"));
}
bool AGolfBridge::BuildBridge(const TArray<FVector>& Vertices, const TArray<int32>& Triangles,
    const TArray<FVector>& Normals, const TArray<FVector2D>& UV, UMaterialInterface* Material)
{
    if (!Material || Vertices.IsEmpty() || Vertices.Num()>50000 || Normals.Num()!=Vertices.Num()
        || UV.Num()!=Vertices.Num() || Triangles.IsEmpty() || Triangles.Num()%3!=0 || Triangles.Num()>150000)
        return false;
    for (int32 I : Triangles)
        if (!Vertices.IsValidIndex(I)) return false;
    for (int32 I=0; I<Vertices.Num(); ++I)
        if (Vertices[I].ContainsNaN() || Normals[I].ContainsNaN()
            || !FMath::IsFinite(UV[I].X) || !FMath::IsFinite(UV[I].Y)) return false;
    TArray<FVector> GeneratedNormals;
    TArray<FProcMeshTangent> Tangents;
    UKismetProceduralMeshLibrary::CalculateTangentsForMesh(Vertices,Triangles,UV,GeneratedNormals,Tangents);
    Mesh->Modify();
    Mesh->CreateMeshSection_LinearColor(0,Vertices,Triangles,Normals,UV,TArray<FLinearColor>(),Tangents,true);
    Mesh->SetMaterial(0,Material);
    MarkPackageDirty();
    return true;
}
