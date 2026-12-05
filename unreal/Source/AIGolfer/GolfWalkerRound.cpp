#include "GolfWalker.h"
#include "GolfCoursePaths.h"
#include "GolfBall.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Controller.h"
#include "LandscapeProxy.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace {
bool ReadPoint(const TSharedPtr<FJsonObject>& Obj,const TCHAR* Field,FVector& Out)
{
    const TArray<TSharedPtr<FJsonValue>>* V=nullptr;
    double X,Y,Z;
    if(!Obj || !Obj->TryGetArrayField(Field,V) || !V || V->Num()!=3
        || !(*V)[0]->TryGetNumber(X) || !(*V)[1]->TryGetNumber(Y) || !(*V)[2]->TryGetNumber(Z))return false;
    if(!FMath::IsFinite(X)||!FMath::IsFinite(Y)||!FMath::IsFinite(Z))return false;
    Out=FVector(X,Y,Z);
    return true;
}
}

bool AGolfWalker::LoadBackNine()
{
    // The same manifest drives Landscape import, surfaces and this runtime round.
    const TCHAR* Folder=BackNineFolder(GetWorld()->GetMapName());
    if(!Folder)return false;
    const FString Path=FPaths::ConvertRelativePathToFull(
        FPaths::ProjectDir()/TEXT("../data/unreal")/Folder/TEXT("landscape.json"));
    FString Payload;
    TSharedPtr<FJsonObject> Layout;
    if(!FFileHelper::LoadFileToString(Payload,*Path)||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Payload),Layout)||
        !Layout.IsValid())return false;
    double Version=0.;
    FString Identifier;
    const TArray<TSharedPtr<FJsonValue>>* Entries=nullptr;
    if(!Layout->TryGetStringField(TEXT("course_id"),Identifier)||Identifier!=TEXT("augusta-back-nine")
        || !Layout->TryGetNumberField(TEXT("schema_version"),Version)||Version!=1.
        || !Layout->TryGetArrayField(TEXT("holes"),Entries)||!Entries||Entries->Num()!=int32(golf::Round::Count))return false;
    TActorIterator<ALandscapeProxy> It(GetWorld());
    if(!It)return false;
    FVector Center, Extent;
    It->GetActorBounds(false,Center,Extent);
    Center.Z=It->GetActorLocation().Z;
    TArray<FHole> Parsed;
    std::array<int,golf::Round::Count> Pars{};
    for(int32 N=0;N<Entries->Num();++N){
        const TSharedPtr<FJsonObject>* Record=nullptr, *Tee=nullptr;
        double Number=0.,Par=0.;
        FHole H;
        if(!(*Entries)[N]->TryGetObject(Record)||!Record||!Record->IsValid()
            || !(*Record)->TryGetNumberField(TEXT("number"),Number)||Number!=10.+N
            || !(*Record)->TryGetNumberField(TEXT("par"),Par)||(Par!=3.&&Par!=4.&&Par!=5.)
            || !(*Record)->TryGetStringField(TEXT("name"),H.Name)||H.Name.IsEmpty()||H.Name.Len()>75
            || !(*Record)->TryGetObjectField(TEXT("tee"),Tee)||!Tee||!Tee->IsValid()
            || !(*Tee)->TryGetNumberField(TEXT("yaw_deg"),H.Yaw)||!FMath::IsFinite(H.Yaw)
            || !ReadPoint(*Tee,TEXT("location_cm"),H.Tee)||!ReadPoint(*Record,TEXT("green_cm"),H.Green))return false;
        const auto InBounds=[&Extent](const FVector& P){
            return FMath::Abs(P.X)+100.<Extent.X && FMath::Abs(P.Y)+100.<Extent.Y && FMath::Abs(P.Z)<30000.;
        };
        if(!InBounds(H.Tee)||!InBounds(H.Green)||FVector::Dist2D(H.Tee,H.Green)<6000.)return false;
        H.Par=int32(Par);
        H.Tee+=Center;
        H.Green+=Center;
        Pars[N]=H.Par;
        Parsed.Add(MoveTemp(H));
    }
    if(!Round.start(Pars))return false;
    Holes=MoveTemp(Parsed);
    return true;
}

bool AGolfWalker::SetUpCurrentHole()
{
    const FHole& H=Holes[static_cast<int32>(Round.index)];
    FActorSpawnParameters Spawn;
    Spawn.Owner=this;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    AGolfBall* NewBall=GetWorld()->SpawnActor<AGolfBall>(AGolfBall::StaticClass(),H.Tee,FRotator::ZeroRotator,Spawn);
    const FRotator Aim(0,H.Yaw,0);
    if(!NewBall)return false;
    if(!NewBall->HasSurfaceData() || !NewBall->PlaceAt(H.Tee+Aim.Vector()*100.)){
        NewBall->Destroy();
        return false;
    }
    // A mapped green endpoint is an aiming reference, not an actual pin.
    // Prefer a flatter playable spot nearby and leave a margin to the fringe.
    FCollisionQueryParams Params(SCENE_QUERY_STAT(GolfCupGround),true,this);
    FHitResult Best;
    double BestCost=TNumericLimits<double>::Max();
    for(int32 I=-3;I<=3;++I)for(int32 J=-3;J<=3;++J){
        if(I*I+J*J>9)continue;
        const FVector P=H.Green+FVector(I*200.,J*200.,0);
        if(!NewBall->IsGreenAt(P)||!NewBall->IsGreenAt(P+FVector(130,0,0))
            || !NewBall->IsGreenAt(P-FVector(130,0,0)) || !NewBall->IsGreenAt(P+FVector(0,130,0))
            || !NewBall->IsGreenAt(P-FVector(0,130,0)))continue;
        FHitResult Hit;
        if(!GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,350),
            P-FVector(0,0,350),ECC_Visibility,Params)||Hit.ImpactNormal.Z<.8)continue;
        const double Slope=Hit.ImpactNormal.Size2D()/Hit.ImpactNormal.Z;
        const double Cost=80.*FMath::Max(0.,Slope-.032)+.38*std::sqrt(double(I*I+J*J));
        if(Cost<BestCost){Best=Hit;BestCost=Cost;}
    }
    if(!Best.bBlockingHit||!TeleportTo(H.Tee,Aim)){
        NewBall->Destroy();
        return false;
    }
    if(IsValid(Ball))Ball->Destroy();
    Ball=NewBall;
    Ball->SetWind(CourseWind);
    ShotStoppedAt=-1.;
    CupPoint=Best.ImpactPoint;
    Ball->SetCup(CupPoint);
    TeeLocation=H.Tee;
    TeeRotation=Aim;
    ResetToTee();
    bHasPriorLie=bWasMoving=bCharging=bShowScorecard=false;
    ClubIndex=H.Par==3?2:0;
    PlaceFlag();
    return true;
}

void AGolfWalker::AdvanceRound()
{
    if(!bRoundReady||Round.phase==golf::RoundPhase::Playing)return;
    const golf::Round Previous=Round;
    if(Round.phase==golf::RoundPhase::Holed)Round.next();
    else Round.start(Previous.pars);
    if(!SetUpCurrentHole()){
        Round=Previous;
        if(GEngine)GEngine->AddOnScreenDebugMessage(-1,8,FColor::Orange,
            TEXT("Could not load the next tee or cup. Check terrain and play data."));
    }
}

void AGolfWalker::PlaceFlag()
{
    if(!IsValid(FlagPole)){
        FActorSpawnParameters Spawn;
        Spawn.Owner=this;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        FlagPole=GetWorld()->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(),
            CupPoint,FRotator::ZeroRotator,Spawn);
        if(!IsValid(FlagPole))return;
        auto* Mesh=FlagPole->GetStaticMeshComponent();
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder")));
        FlagPole->SetActorScale3D(FVector(.018,.018,1.5));
    }
    FlagPole->SetActorLocation(CupPoint+FVector(0,0,75));
    const FRotator Heading(0,CourseWind.Rotation().Yaw,0);
    if(!IsValid(PinFlag)){
        FActorSpawnParameters Spawn;
        Spawn.Owner=this;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        PinFlag=GetWorld()->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(),CupPoint,Heading,Spawn);
        if(!IsValid(PinFlag))return;
        auto* Mesh=PinFlag->GetStaticMeshComponent();
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube")));
        PinFlag->SetActorScale3D(FVector(.36,.012,.24));
    }
    PinFlag->SetActorLocationAndRotation(CupPoint+FVector(0,0,134)+Heading.Vector()*18.,Heading);
}
