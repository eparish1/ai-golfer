#include "GolfPinVisual.h"
#include "GolfPinGeometry.h"
#include "Components/SceneComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Materials/Material.h"
#include "ProceduralMeshComponent.h"

namespace {
FVector Pos(golf::Vec V){return FVector(V.x,V.y,V.z);}
FLinearColor Tint(golf::Vec V){return FLinearColor(float(V.x),float(V.y),float(V.z),1.f);}
struct FPinSection {
    TArray<FVector> Positions,Normals;
    TArray<FLinearColor> Colors;
    TArray<int32> Indices;
    int32 Add(const golf::PinVertex& V){
        Normals.Add(Pos(V.normal));
        Colors.Add(Tint(V.color));
        return Positions.Add(Pos(V.point));
    }
    void Triangle(int32 A,int32 B,int32 C){
        // ProceduralMesh expects clockwise front faces.
        Indices.Add(A);Indices.Add(C);Indices.Add(B);
    }
    void Apply(UProceduralMeshComponent& Mesh) const {
        const TArray<FVector2D> UV;
        Mesh.CreateMeshSection_LinearColor(0,Positions,Indices,Normals,UV,UV,UV,UV,
            Colors,TArray<FProcMeshTangent>(),false,false);
    }
};
}
AGolfPinVisual::AGolfPinVisual()
{
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.bStartWithTickEnabled=false;
    PrimaryActorTick.TickInterval=1.f/20.f;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("PinOrigin")));
    Cup=CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("CupRim"));
    Pole=CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Flagstick"));
    Cloth=CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("FlagCloth"));
    for(auto* Component : {Cup.Get(),Pole.Get(),Cloth.Get()}){
        Component->SetupAttachment(GetRootComponent());
        Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Component->SetGenerateOverlapEvents(false);
        Component->SetMobility(EComponentMobility::Movable);
    }
    Cup->SetCastShadow(false);
}
bool AGolfPinVisual::Place(const FVector& Point,const FVector& Up,const FVector& Wind,bool bPebble)
{
    auto* Material=GEngine?GEngine->VertexColorMaterial.Get():nullptr;
    if(!Material)return false;
    SetActorLocation(Point);
    Cup->SetRelativeRotation(FQuat::FindBetweenNormals(FVector::UpVector,Up.GetSafeNormal()));
    Cloth->SetRelativeRotation(FRotator(0.,Wind.Rotation().Yaw,0.));
    WindSpeed=Wind.Size2D();
    bPebbleFlag=bPebble;
    if(!Cup->GetNumSections()){
        Cup->SetMaterial(0,Material);
        Pole->SetMaterial(0,Material);
        Cloth->SetMaterial(0,Material);
        FPinSection Rim,Shaft;
        golf::makeCupInsert([&](const golf::PinVertex& V){return Rim.Add(V);},
            [&](int A,int B,int C){Rim.Triangle(A,B,C);});
        golf::makeFlagstick([&](const golf::PinVertex& V){return Shaft.Add(V);},
            [&](int A,int B,int C){Shaft.Triangle(A,B,C);});
        Rim.Apply(*Cup);
        Shaft.Apply(*Pole);
    }
    BuildCloth(!Cloth->GetNumSections());
    SetActorTickEnabled(true);
    return true;
}
void AGolfPinVisual::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    BuildCloth(false);
}
void AGolfPinVisual::BuildCloth(bool bCreate)
{
    ClothPositions.Reset();
    ClothNormals.Reset();
    ClothColors.Reset();
    TArray<int32> Indices;
    golf::makeFlagCloth(GetWorld()->GetTimeSeconds(),WindSpeed,bPebbleFlag,
        [&](const golf::PinVertex& V){
            ClothNormals.Add(Pos(V.normal));
            ClothColors.Add(Tint(V.color));
            return ClothPositions.Add(Pos(V.point));
        },[&](int A,int B,int C){
            if(bCreate){Indices.Add(A);Indices.Add(C);Indices.Add(B);}
        });
    const TArray<FVector2D> UV;
    if(bCreate)
        Cloth->CreateMeshSection_LinearColor(0,ClothPositions,Indices,ClothNormals,
            UV,UV,UV,UV,ClothColors,TArray<FProcMeshTangent>(),false,false);
    else
        Cloth->UpdateMeshSection_LinearColor(0,ClothPositions,ClothNormals,
            UV,UV,UV,UV,ClothColors,TArray<FProcMeshTangent>(),false);
}
