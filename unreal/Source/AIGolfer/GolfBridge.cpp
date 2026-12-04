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
    const TArray<FVector>& Normals, const TArray<FVector2D>& UV, UMaterialInterface* Material,
    int32 StoneIndexCount, UMaterialInterface* DeckMaterial)
{
    if (!Material || !DeckMaterial || StoneIndexCount <= 0 || StoneIndexCount >= Triangles.Num() || StoneIndexCount%3 != 0 || Vertices.IsEmpty() || Vertices.Num()>50000 || Normals.Num()!=Vertices.Num()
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
    TArray<int32> Stone, Deck;
    Stone.Append(Triangles.GetData(), StoneIndexCount);
    Deck.Append(Triangles.GetData()+StoneIndexCount, Triangles.Num()-StoneIndexCount);
    Mesh->ClearAllMeshSections();
    Mesh->CreateMeshSection_LinearColor(0,Vertices,Stone,Normals,UV,TArray<FLinearColor>(),Tangents,true);
    Mesh->CreateMeshSection_LinearColor(1,Vertices,Deck,Normals,UV,TArray<FLinearColor>(),Tangents,true);
    Mesh->SetMaterial(0,Material);
    Mesh->SetMaterial(1,DeckMaterial);
    MarkPackageDirty();
    return true;
}
