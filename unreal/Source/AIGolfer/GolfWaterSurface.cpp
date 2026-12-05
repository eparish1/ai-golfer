#include "GolfWaterSurface.h"
#include "ProceduralMeshComponent.h"
#include "Materials/MaterialInterface.h"
AGolfWaterSurface::AGolfWaterSurface()
{
    Surface = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("WaterMesh"));
    SetRootComponent(Surface);
    Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Surface->SetCastShadow(false);
}
bool AGolfWaterSurface::BuildSurface(const TArray<FVector>& Vertices,
    const TArray<int32>& Triangles, UMaterialInterface* Material)
{
    if (!Material || Vertices.IsEmpty() || Vertices.Num() > 810000
        || Triangles.IsEmpty() || Triangles.Num()%3 != 0 || Triangles.Num()>1200000)
        return false;
    for (const FVector& V : Vertices)
        if (V.ContainsNaN()) return false;
    for (int32 I : Triangles)
        if (!Vertices.IsValidIndex(I)) return false;
    TArray<FVector> Normals;
    TArray<FVector2D> UVs;
    TArray<FProcMeshTangent> Tangents;
    Normals.Init(FVector::UpVector, Vertices.Num());
    Tangents.Init(FProcMeshTangent(1,0,0), Vertices.Num());
    UVs.Reserve(Vertices.Num());
    for (const FVector& V : Vertices)
        UVs.Emplace(V.X/100.0,V.Y/100.0);
    Surface->Modify();
    Surface->CreateMeshSection_LinearColor(0,Vertices,Triangles,Normals,UVs,
        TArray<FLinearColor>(),Tangents,false);
    Surface->SetMaterial(0,Material);
    MarkPackageDirty();
    return true;
}
