#include "GolfWalker.h"
#include "GolfCoursePaths.h"
#include "GolfRoundSession.h"
#include "Engine/GameInstance.h"
#include "GolfSundayPins.h"
#include "GolfBall.h"
#include "GolfPinVisual.h"
#include "GolfTeeMarkers.h"
#include "GolfTeeGeometry.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Controller.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "LandscapeProxy.h"
#include "Misc/FileHelper.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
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

bool AGolfWalker::LoadNine()
{
    // The same manifest drives Landscape import, surfaces and this runtime round.
    const FString MapName=GetWorld()->GetMapName();
    const bool bFront=IsCourseFrontNine(MapName);
    const bool bPebble=IsPebbleNine(MapName);
    const TCHAR* CourseId=bPebble
        ? (bFront?TEXT("pebble-front-nine"):TEXT("pebble-back-nine"))
        : (bFront?TEXT("augusta-front-nine"):TEXT("augusta-back-nine"));
    const int32 First=bFront?1:10;
    const TCHAR* Folder=NineFolder(MapName);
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
    if(!Layout->TryGetStringField(TEXT("course_id"),Identifier)||Identifier!=CourseId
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
            || !(*Record)->TryGetNumberField(TEXT("number"),Number)||Number!=First+N
            || !(*Record)->TryGetNumberField(TEXT("par"),Par)||(Par!=3.&&Par!=4.&&Par!=5.)
            || !(*Record)->TryGetStringField(TEXT("name"),H.Name)||H.Name.IsEmpty()||H.Name.Len()>75
            || !(*Record)->TryGetObjectField(TEXT("tee"),Tee)||!Tee||!Tee->IsValid()
            || !(*Tee)->TryGetNumberField(TEXT("yaw_deg"),H.Yaw)||!FMath::IsFinite(H.Yaw)
            || !ReadPoint(*Tee,TEXT("location_cm"),H.Tee)||!ReadPoint(*Record,TEXT("green_cm"),H.Green))return false;
        const auto InBounds=[&Extent](const FVector& P){
            return FMath::Abs(P.X)+100.<Extent.X && FMath::Abs(P.Y)+100.<Extent.Y && FMath::Abs(P.Z)<30000.;
        };
        if(!InBounds(H.Tee)||!InBounds(H.Green)||FVector::Dist2D(H.Tee,H.Green)<6000.)return false;
        if(bFront && !bPebble && (!ReadPoint(*Record,TEXT("sunday_pin_delta_cm"),H.SundayOffset) ||
                       H.SundayOffset.Size2D()>6500. || H.SundayOffset.Z!=0.))return false;
        H.Par=int32(Par);
        H.Tee+=Center;
        H.Green+=Center;
        Pars[N]=H.Par;
        Parsed.Add(MoveTemp(H));
    }
    auto* Instance=GetWorld()->GetGameInstance();
    const auto* Session=Instance?Instance->GetSubsystem<UGolfRoundSession>():nullptr;
    bFullRound=FParse::Param(FCommandLine::Get(),TEXT("GolfFullRound")) || (Session && Session->bFromClubhouse);
    if(bFullRound ? !LoadFullRoundNine(Pars,First) : !Round.start(Pars,First))return false;
    int32 StartHole=First;
    bSeasonMode=!bFullRound && !bPebble && !bFront && FParse::Param(FCommandLine::Get(),TEXT("Season")) && LoadSeason();
    bShowLeaderboard=bSeasonMode && Season.complete();
    if(!bSeasonMode && !bFullRound && FParse::Value(FCommandLine::Get(),TEXT("Hole="),StartHole)&&!Round.selectHole(StartHole))
        UE_LOG(LogTemp,Warning,TEXT("Invalid -Hole=%d; starting on hole %d."),StartHole,First);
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
    // Use the published Sunday setup without pulling pins toward flatter
    // spots. Validate against this map's actual collision and lie cache.
    FCollisionQueryParams Params(SCENE_QUERY_STAT(GolfCupGround),true,this);
    auto FindCup=[&](const FVector& P,FHitResult& Hit){
        return NewBall->IsGreenAt(P)&&NewBall->IsGreenAt(P+FVector(130,0,0))
            && NewBall->IsGreenAt(P-FVector(130,0,0)) && NewBall->IsGreenAt(P+FVector(0,130,0))
            && NewBall->IsGreenAt(P-FVector(0,130,0))
            && GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,350),
                P-FVector(0,0,350),ECC_Visibility,Params) && Hit.ImpactNormal.Z>=.8;
    };
    FHitResult Best;
    bool bUseSunday=false;
    if(!IsPebbleNine(GetWorld()->GetMapName()) &&
        (bSeasonMode || !FParse::Param(FCommandLine::Get(),TEXT("PracticePins")))){
        static_assert(UE_ARRAY_COUNT(golf::Sunday2026)==golf::Round::Count);
        const auto& Offset=golf::Sunday2026[Round.index];
        bUseSunday=FindCup(H.Green+(Round.firstHole==1?H.SundayOffset:FVector(Offset.x,Offset.y,0)),Best);
        if(!bUseSunday){
            Best=FHitResult();
            UE_LOG(LogTemp,Warning,TEXT("Sunday pin for hole %d did not fit this map; using practice pin."),Round.hole());
        }
    }
    if(!bUseSunday){
        double BestCost=TNumericLimits<double>::Max();
        for(int32 I=-3;I<=3;++I)for(int32 J=-3;J<=3;++J){
            if(I*I+J*J>9)continue;
            FHitResult Hit;
            if(!FindCup(H.Green+FVector(I*200.,J*200.,0),Hit))continue;
            const double Slope=Hit.ImpactNormal.Size2D()/Hit.ImpactNormal.Z;
            const double Cost=80.*FMath::Max(0.,Slope-.032)+.38*std::sqrt(double(I*I+J*J));
            if(Cost<BestCost){Best=Hit;BestCost=Cost;}
        }
    }
    if(!Best.bBlockingHit||!TeleportTo(H.Tee,Aim)){
        NewBall->Destroy();
        return false;
    }
    if(IsValid(Ball)){
        RemoveTickPrerequisiteActor(Ball);
        Ball->Destroy();
    }
    Ball=NewBall;
    AddTickPrerequisiteActor(Ball);
    ClearBroadcast();
    BroadcastFlow={};
    bSundayPin=bUseSunday;
    if(bSeasonMode){
        const auto& Event=golf::SeasonEvents[SeasonEvent];
        CourseWind=FVector(Event.windX,Event.windY,0.);
    }
    Ball->SetWind(CourseWind,bSeasonMode?golf::SeasonEvents[SeasonEvent].shear:0.);
    ShotStoppedAt=-1.;
    CupPoint=Best.ImpactPoint;
    CupNormal=Best.ImpactNormal;
    GreenReadAt=-1.;
    Ball->SetCup(CupPoint);
    TeeLocation=H.Tee;
    TeeRotation=Aim;
    ResetToTee();
    bHasPriorLie=bWasMoving=bCharging=bShowScorecard=bLastStrokeWasPutt=false;
    PuttRange=golf::PuttRange::Touch;
    ClubIndex=H.Par==3?golf::Iron7:golf::Driver;
    FlightWindow=golf::FlightWindow::Stock;
    ShortChoice=golf::ShortChoice::Auto;
    PreviewStyle=golf::ShortStyle::Full;
    PlaceFlag();
    PlaceTeeMarkers();
    WelcomeBroadcast();
    return true;
}

void AGolfWalker::ToggleHoleSelector()
{
    if(!bRoundReady || bSeasonMode || bFullRound)return;
    if(bHoleSelector){bHoleSelector=false;return;}
    if(!IsValid(Ball)||Ball->IsMoving()||bCharging)return;
    bHoleSelector=true;
    SelectedHole=Round.hole();
    GetCharacterMovement()->StopMovementImmediately();
}
void AGolfWalker::PreviousHoleChoice()
{
    if(bHoleSelector)SelectedHole=SelectedHole==Round.firstHole?Round.firstHole+8:SelectedHole-1;
}
void AGolfWalker::NextHoleChoice()
{
    if(bHoleSelector)SelectedHole=SelectedHole==Round.firstHole+8?Round.firstHole:SelectedHole+1;
}
void AGolfWalker::AdvanceRound()
{
    if(!bRoundReady)return;
    if(bHoleSelector){
        if(!IsValid(Ball)||Ball->IsMoving()||bCharging){bHoleSelector=false;return;}
        const golf::Round Previous=Round;
        const int32 Choice=SelectedHole;
        bHoleSelector=false;
        if(!Round.selectHole(Choice)||!SetUpCurrentHole()){
            Round=Previous;
            if(GEngine)GEngine->AddOnScreenDebugMessage(-1,8,FColor::Orange,
                TEXT("Could not load selected tee or cup. Previous hole retained."));
        }
        return;
    }
    if(Round.phase==golf::RoundPhase::Playing || bFullRoundScoreError)return;
    if(bFullRound && Round.phase==golf::RoundPhase::Finished){
        TravelFullRound();
        return;
    }
    if(bSeasonScoreError)return;
    if(bSeasonUnsaved){
        bSeasonUnsaved=!SaveSeason(Season);
        if(bSeasonUnsaved)return;
    }
    const golf::Round Previous=Round;
    const golf::Season PreviousSeason=Season;
    const std::size_t PreviousEvent=SeasonEvent;
    const bool bNewSeason=bSeasonMode && Season.complete();
    if(Round.phase==golf::RoundPhase::Holed){
        if(!Round.next())return;
    }else if(bSeasonMode){
        if(bNewSeason){
            if(!Season.newSeason())return;
            SeasonEvent=0;
        }else ++SeasonEvent;
        if(!Season.restoreRound(Round,Previous.pars,SeasonEvent)){
            Season=PreviousSeason;
            SeasonEvent=PreviousEvent;
            Round=Previous;
            return;
        }
    }else Round.start(Previous.pars,Previous.firstHole);
    if(!SetUpCurrentHole()){
        Round=Previous;
        Season=PreviousSeason;
        SeasonEvent=PreviousEvent;
        if(GEngine)GEngine->AddOnScreenDebugMessage(-1,8,FColor::Orange,
            TEXT("Could not load the next tee or cup. Check terrain and play data."));
        return;
    }
    // Keep the completed save until the first score of the new season is posted.
    bShowLeaderboard=false;
}

void AGolfWalker::PlaceTeeMarkers()
{
    const FVector Forward=TeeRotation.Vector();
    const FVector Right=FVector::CrossProduct(FVector::UpVector,Forward).GetSafeNormal();
    const FVector BallAt=Ball->GetActorLocation();
    FVector Points[2],Normals[2];
    if(!golf::chooseTeePair([&](int Side,golf::TeeOffsets Offset){
        const FVector Candidate=BallAt+Forward*Offset.ahead+Right*Offset.across;
        return Ball->SampleTeeMarker(Candidate,Points[Side],Normals[Side]);
    })){
        if(IsValid(TeeMarkers))TeeMarkers->SetActorHiddenInGame(true);
        return;
    }
    if(!IsValid(TeeMarkers)){
        FActorSpawnParameters Spawn;
        Spawn.Owner=this;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        TeeMarkers=GetWorld()->SpawnActor<AGolfTeeMarkers>(AGolfTeeMarkers::StaticClass(),
            BallAt,FRotator::ZeroRotator,Spawn);
    }
    if(IsValid(TeeMarkers) &&
        !TeeMarkers->Place(Points,Normals,Forward,GetWorld()->GetMapName().Contains(TEXT("PebbleBeach"))))
        TeeMarkers->SetActorHiddenInGame(true);
}
void AGolfWalker::PlaceFlag()
{
    if(!IsValid(PinVisual)){
        FActorSpawnParameters Spawn;
        Spawn.Owner=this;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        PinVisual=GetWorld()->SpawnActor<AGolfPinVisual>(AGolfPinVisual::StaticClass(),
            CupPoint,FRotator::ZeroRotator,Spawn);
    }
    if(IsValid(PinVisual)){
        const bool bPebbleFlag=GetWorld()->GetMapName().Contains(TEXT("PebbleBeach"));
        if(PinVisual->Place(CupPoint,CupNormal,CourseWind,bPebbleFlag)){
            if(IsValid(FlagPole))FlagPole->Destroy();
            if(IsValid(PinFlag))PinFlag->Destroy();
            return;
        }
        PinVisual->Destroy();
        PinVisual=nullptr;
    }
    // The engine vertex-color material can be stripped in some cooked builds.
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
