#include "GolfTeeMarkers.h"
#include "GolfTeeGeometry.h"
#include "Components/SceneComponent.h"
#include "Engine/Engine.h"
#include "Materials/Material.h"
#include "Math/RotationMatrix.h"
#include "ProceduralMeshComponent.h"

AGolfTeeMarkers::AGolfTeeMarkers()
{
    PrimaryActorTick.bCanEverTick=false;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("TeeMarkers")));
    Left=CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("LeftMarker"));
    Right=CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("RightMarker"));
    for(auto* Mesh : {Left.Get(),Right.Get()}){
        Mesh->SetupAttachment(GetRootComponent());
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetGenerateOverlapEvents(false);
    }
}
bool AGolfTeeMarkers::Place(const FVector* Points,const FVector* Normals,const FVector& Forward,bool bPebble)
{
    auto* Material=GEngine?GEngine->VertexColorMaterial.Get():nullptr;
    if(!Material)return false;
    SetActorLocation((Points[0]+Points[1])*.5);
    UProceduralMeshComponent* Pair[]{Left.Get(),Right.Get()};
    for(int32 I=0;I<2;++I){
        auto& Mesh=*Pair[I];
        if(!Mesh.GetNumSections()){
            TArray<FVector> Vertices,NormalsLocal;
            TArray<FLinearColor> Colors;
            TArray<int32> Indices;
            golf::makeTeeBlock(bPebble,[&](const golf::TeeVertex& V){
                NormalsLocal.Emplace(V.normal.x,V.normal.y,V.normal.z);
                Colors.Emplace(float(V.color.x),float(V.color.y),float(V.color.z),1.f);
                return Vertices.Emplace(V.point.x,V.point.y,V.point.z);
            },[&](int A,int B,int C){Indices.Add(A);Indices.Add(C);Indices.Add(B);});
            const TArray<FVector2D> UV;
            Mesh.SetMaterial(0,Material);
            Mesh.CreateMeshSection_LinearColor(0,Vertices,Indices,NormalsLocal,UV,UV,UV,UV,
                Colors,TArray<FProcMeshTangent>(),false,false);
        }
        Mesh.SetWorldLocationAndRotation(Points[I],FRotationMatrix::MakeFromZX(Normals[I],Forward).Rotator());
    }
    SetActorHiddenInGame(false);
    return true;
}
