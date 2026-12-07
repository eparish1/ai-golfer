#include "GolfBall.h"
#include "GolfBallVisual.h"
#include "GolfCoursePaths.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/Engine.h"
#include "Materials/Material.h"
#include "ProceduralMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "LandscapeProxy.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "GameFramework/Pawn.h"

namespace {
golf::Vec ToSIVector(FVector v){return {v.X/100.,v.Y/100.,v.Z/100.};}
FVector ToUnrealVector(golf::Vec v){return FVector(v.x*100.,v.y*100.,v.z*100.);}
golf::Vec Normal(FVector v){return {v.X,v.Y,v.Z};}
double Horizontal(golf::Vec a,golf::Vec b){return std::hypot(a.x-b.x,a.y-b.y);}
}
AGolfBall::AGolfBall(){
    PrimaryActorTick.bCanEverTick=true;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("BallCenter")));
    Mesh=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("GolfBallMesh"));
    Mesh->SetupAttachment(GetRootComponent());
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetMobility(EComponentMobility::Movable);
    if(auto* Sphere=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"))){
        Mesh->SetStaticMesh(Sphere);
        Mesh->SetRelativeScale3D(FVector(2*golf::Radius));
    }
    DimpleMesh=CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("DimpledBall"));
    DimpleMesh->SetupAttachment(GetRootComponent());
    DimpleMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    DimpleMesh->SetMobility(EComponentMobility::Movable);
}
void AGolfBall::PrepareVisualBall(){
    // The built-in vertex-color material is already supplied by Unreal in
    // development builds. The stock sphere remains a fallback for cooked
    // profiles that omit it; neither case needs a new map or imported asset.
    auto* Material=GEngine?GEngine->VertexColorMaterial.Get():nullptr;
    if(!Material)return;
    struct FGeometry {
        TArray<FVector> Positions, Normals;
        TArray<FLinearColor> Colors;
        TArray<int32> Indices;
    };
    static const FGeometry Skin=[](){
        FGeometry Result;
        golf::makeGolfSkin(
            [&Result](const golf::BallSkinVertex& V){
                Result.Normals.Emplace(V.normal.x,V.normal.y,V.normal.z);
                Result.Colors.Emplace(float(V.color.x),float(V.color.y),float(V.color.z),1.f);
                return Result.Positions.Add(ToUnrealVector(V.position*golf::Radius));
            },
            [&Result](int A,int B,int C){
                // Unreal's procedural mesh uses clockwise triangles.
                Result.Indices.Add(A);Result.Indices.Add(C);Result.Indices.Add(B);
            });
        return Result;
    }();
    DimpleMesh->SetMaterial(0,Material);
    DimpleMesh->CreateMeshSection_LinearColor(0,Skin.Positions,Skin.Indices,Skin.Normals,
        TArray<FVector2D>(),Skin.Colors,TArray<FProcMeshTangent>(),false,false);
    Mesh->SetVisibility(false);
    Mesh->SetCastShadow(false);
}
void AGolfBall::BeginPlay(){
    Super::BeginPlay();
    PrepareVisualBall();
    LoadSurface();
    PrepareShotSound();
}
void AGolfBall::LoadSurface(){
    for(TActorIterator<ALandscapeProxy> It(GetWorld());It;++It){
        FVector Extent;It->GetActorBounds(false,CourseCenter,Extent);break;
    }
    const FString Map=GetWorld()->GetMapName();
    const TCHAR* Nine=NineFolder(Map);
    const FString Folder=Nine?Nine:
        Map.Contains(TEXT("Hole12_Lidar"))?TEXT("hole12-lidar"):TEXT("hole12");
    const FString Path=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()/TEXT("../data/unreal")/Folder/TEXT("play_surface.bin"));
    if(!FFileHelper::LoadFileToArray(SurfaceBytes,*Path)||SurfaceBytes.Num()<28 ||
        FMemory::Memcmp(SurfaceBytes.GetData(),"GLF1",4)!=0){
        SurfaceBytes.Reset();UE_LOG(LogTemp,Warning,TEXT("Golf surface missing: %s; defaulting to fairway"),*Path);return;
    }
    const uint8* P=SurfaceBytes.GetData();
    FMemory::Memcpy(&Cols,P+4,4);FMemory::Memcpy(&Rows,P+8,4);
    FMemory::Memcpy(&Width,P+12,8);FMemory::Memcpy(&Depth,P+20,8);
    if(Cols==0||Rows==0||Cols>8192||Rows>8192||uint64(Cols)*Rows+28!=uint64(SurfaceBytes.Num())||
       !FMath::IsFinite(Width)||!FMath::IsFinite(Depth)||Width<=0||Depth<=0){
        SurfaceBytes.Reset();Cols=Rows=0;UE_LOG(LogTemp,Warning,TEXT("Invalid golf surface data"));
    }
}
bool AGolfBall::InCourse(FVector World) const {
    return HasSurfaceData() && FMath::Abs(World.X-CourseCenter.X)<.5*Width
        && FMath::Abs(World.Y-CourseCenter.Y)<.5*Depth;
}
golf::Surface AGolfBall::SurfaceAt(FVector World) const {
    if(SurfaceBytes.IsEmpty())return golf::Surface::Fairway;
    double X=(World.X-CourseCenter.X)/Width+.5,Y=(World.Y-CourseCenter.Y)/Depth+.5;
    if(X<0||X>=1||Y<0||Y>=1)return golf::Surface::Rough;
    uint8 Value=SurfaceBytes[28+int32(Y*Rows)*Cols+int32(X*Cols)];
    return Value<=7?static_cast<golf::Surface>(Value):golf::Surface::Rough;
}
bool AGolfBall::GroundAt(FVector World,FHitResult& Hit) const {
    FCollisionQueryParams Params(SCENE_QUERY_STAT(GolfGround),true,this);
    if(GetOwner())Params.AddIgnoredActor(GetOwner());
    return GetWorld()->LineTraceSingleByChannel(Hit,World+FVector(0,0,200),World-FVector(0,0,1000),ECC_Visibility,Params);
}
bool AGolfBall::PlaceAt(const FVector& Near){
    FHitResult Hit;
    if(!GroundAt(Near,Hit)||SurfaceAt(Hit.ImpactPoint)==golf::Surface::Water)return false;
    State={ToSIVector(Hit.ImpactPoint+Hit.ImpactNormal*(golf::Radius*100.+.1)),{},{},golf::Phase::Rest};
    Trail.Reset();
    Accumulator=0;HasLanding=HasShot=false;FlightTime=Apex=0;
    DisplayRotation=FQuat::Identity;
    SetActorLocationAndRotation(ToUnrealVector(State.pos),DisplayRotation);
    return true;
}
bool AGolfBall::ReadyToStrike() const {
    return !IsMoving() && !NeedsRelief() && !IsHoled();
}
void AGolfBall::BeginShot() {
    Trail.Reset();
    if (State.phase==golf::Phase::Flight) Trail.Add(ToUnrealVector(State.pos));
    ShotContacts={};
    Start=State.pos;
    Air.windReferenceZ=Start.z;
    Landing=Start;
    HasShot=true;
    HasLanding=false;
    FlightTime=Apex=ShotTime=Accumulator=0;
}
bool AGolfBall::Hit(const golf::Launch& Shot,double StrikeError,golf::StrikeKind Kind){
    if(!ReadyToStrike())return false;
    const auto Cue=golf::strikeCue(LieSurface(),StrikeError,Kind);
    State=golf::launch(State.pos,Shot);
    BeginShot();
    const double Effort=FMath::Clamp(Shot.mph/155.,0.,1.);
    PlayShotCue(Cue,GetActorLocation(),.31+.56*std::sqrt(Effort),.91+.17*Effort);
    return true;
}
bool AGolfBall::Putt(double SpeedMps,double Yaw){
    FHitResult Hit;
    if(!ReadyToStrike() || SpeedMps<=0 || !GroundAt(ToUnrealVector(State.pos),Hit))return false;
    State=golf::putt(State.pos,SpeedMps,Yaw,Normal(Hit.ImpactNormal));
    BeginShot();
    HasLanding=true;
    const double Effort=FMath::Clamp(SpeedMps/4.6,0.,1.);
    PlayShotCue(golf::ShotCue::Putter,GetActorLocation(),.38+.28*Effort,.93+.16*Effort);
    return true;
}
void AGolfBall::SetWind(FVector WindMps,double WindShear){
    Air.wind=Normal(WindMps);
    Air.windShear=WindShear;
}
bool AGolfBall::LieNormal(FVector& Normal) const {
    FHitResult Hit;
    if(!GroundAt(GetActorLocation(),Hit))return false;
    Normal=Hit.ImpactNormal;
    return true;
}
bool AGolfBall::SampleGreen(const FVector& Near,FVector& Point,FVector& Up) const {
    FHitResult Hit;
    if(!GroundAt(Near,Hit)||SurfaceAt(Hit.ImpactPoint)!=golf::Surface::Green||Hit.ImpactNormal.Z<.8)return false;
    Point=Hit.ImpactPoint; Up=Hit.ImpactNormal;
    return true;
}
int32 AGolfBall::SampleTeeMarker(const FVector& Near,FVector& Point,FVector& Up) const {
    FHitResult Hit;
    if(!GroundAt(Near,Hit)||!Cast<ALandscapeProxy>(Hit.GetActor())||
        Hit.ImpactNormal.Z<.9||FMath::Abs(Near.Z-Hit.ImpactPoint.Z)>36.)return 0;
    const auto Surface=SurfaceAt(Hit.ImpactPoint);
    if(Surface!=golf::Surface::Tee&&Surface!=golf::Surface::Fairway&&Surface!=golf::Surface::Rough)return 0;
    Point=Hit.ImpactPoint;
    Up=Hit.ImpactNormal;
    return Surface==golf::Surface::Tee?2:1;
}
void AGolfBall::PreviewPutt(double SpeedMps,double Yaw,TArray<FVector>& Points) const {
    Points.Reset();
    if(!ReadyToStrike()||SpeedMps<=0)return;
    FVector Point,Up;
    if(!SampleGreen(GetActorLocation(),Point,Up))return;
    auto Trial=golf::putt(State.pos,SpeedMps,Yaw,Normal(Up));
    constexpr double Step=1./30.;
    Points.Add(ToUnrealVector(Trial.pos)+FVector(0,0,2.));
    for(int I=0;I<300 && Trial.phase==golf::Phase::Roll;++I){
        const auto Previous=Trial.pos;
        const double Speed=golf::norm(Trial.vel);
        golf::roll(Trial,Normal(Up),golf::Surface::Green,Step);
        if(!SampleGreen(ToUnrealVector(Trial.pos),Point,Up))break;
        Trial.pos=ToSIVector(Point+FVector(0,0,(100*golf::Radius+.1)/Up.Z));
        if(bHasCup&&golf::capturesCup(Previous,Trial.pos,ToSIVector(Cup),Speed)){
            Points.Add(Cup+FVector(0,0,3.));break;
        }
        if(I%3==2||Trial.phase==golf::Phase::Rest)Points.Add(ToUnrealVector(Trial.pos)+FVector(0,0,2.));
    }
}
bool AGolfBall::GetDistances(double& CarryYards,double& TotalYards) const {
    TotalYards=Horizontal(Start,State.pos)/.9144;
    CarryYards=HasLanding?Horizontal(Start,Landing)/.9144:0.;
    return HasLanding;
}
void AGolfBall::Advance(){
    const double StepStart=ShotTime;
    ShotTime+=golf::Dt;
    if(State.phase==golf::Phase::Flight){
        const bool bBeforeLanding=!HasLanding;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(GolfFlight),true,this);
        if(GetOwner())Params.AddIgnoredActor(GetOwner());
        const auto Sphere=FCollisionShape::MakeSphere(golf::Radius*100.);
        double Remaining=golf::Dt;
        // Consume the unused portion of a contact step for a rebounding ball.
        // Ordinary flight still uses one sweep; the bound handles pinches.
        for(int Contact=0; Contact<3 && Remaining>1e-7 && State.phase==golf::Phase::Flight; ++Contact){
            const auto Previous=State;
            golf::flight(State,Air,Remaining);
            Apex=std::max(Apex,Previous.pos.z-Start.z);
            FHitResult Hit;
            if(!GetWorld()->SweepSingleByChannel(Hit,ToUnrealVector(Previous.pos),ToUnrealVector(State.pos),
                FQuat::Identity,ECC_Visibility,Sphere,Params)){
                if(!HasLanding)FlightTime+=Remaining;
                break;
            }
            const double ToContact=Remaining*FMath::Clamp(double(Hit.Time),0.,1.);
            Remaining-=ToContact;
            State=Previous; golf::flight(State,Air,ToContact);
            const double PushOut=Hit.bStartPenetrating?FMath::Max(double(Hit.PenetrationDepth),0.)+.1:.1;
            State.pos=ToSIVector(Hit.Location+Hit.ImpactNormal*PushOut);
            const auto Surface=SurfaceAt(Hit.ImpactPoint);
            const auto Up=Normal(Hit.ImpactNormal);
            const double Approach=-golf::dot(State.vel,Up);
            if(!HasLanding)FlightTime+=ToContact;
            if(Approach<=0. && Surface!=golf::Surface::Water)continue;
            if(!HasLanding){Landing=State.pos;HasLanding=true;}
            golf::impact(State,Up,Surface);
            if(ShotAttenuation){
                const auto Cue=ShotContacts.impact(Surface,Approach,StepStart+golf::Dt-Remaining);
                const double Effort=std::sqrt(FMath::Clamp(Approach/23.,0.,1.));
                const double Tail=ShotContacts.bounces>1?.83:1.;
                const double Gain=Surface==golf::Surface::Path?1.1:Surface==golf::Surface::Rough?.8:1.;
                PlayShotCue(Cue,Hit.ImpactPoint,(.15+.59*Effort)*Tail*Gain,.86+.24*Effort);
            }
        }
        // Sample the actual first flight every 2 m, not a predicted line.
        // Bound allocation and draw cost even if a ball never lands.
        const FVector At=ToUnrealVector(State.pos);
        if(bBeforeLanding && Trail.Num()<256 && !Trail.IsEmpty()
            && (HasLanding || FVector::DistSquared(Trail.Last(),At)>=40000.))Trail.Add(At);
        Apex=std::max(Apex,State.pos.z-Start.z);
        if(bHasCup && !InCourse(ToUnrealVector(State.pos))) {
            State.phase=golf::Phase::OutOfBounds; State.vel={}; State.spin={};
        } else if(State.pos.z<Start.z-200 || (!HasLanding&&FlightTime>30)) {
            State.phase=bHasCup?golf::Phase::OutOfBounds:golf::Phase::Rest; State.vel={};
        }
    }else if(State.phase==golf::Phase::Roll){
        const golf::Vec Previous=State.pos;
        const double Speed=golf::norm(State.vel);
        FHitResult Hit;
        if(!GroundAt(ToUnrealVector(State.pos),Hit)){State.phase=golf::Phase::Flight;return;}
        golf::roll(State,Normal(Hit.ImpactNormal),SurfaceAt(Hit.ImpactPoint));
        if(State.phase==golf::Phase::Water)
            PlayShotCue(ShotContacts.impact(golf::Surface::Water,0.,ShotTime),Hit.ImpactPoint,.44,.91);
        FHitResult Next;
        const bool bHasFloor=GroundAt(ToUnrealVector(State.pos),Next);
        if(bHasFloor){
            // The vertical trace already fixes XY. Adding the normal offset in XY
            // each 240 Hz step creates a spurious downhill displacement.
            const FVector Floor=Next.ImpactPoint+FVector(0,0,(100*golf::Radius+.1)/FMath::Max(Next.ImpactNormal.Z,.25));
            if(ToUnrealVector(State.pos).Z-Floor.Z>15 && State.phase!=golf::Phase::Water){State.phase=golf::Phase::Flight;}
            else State.pos=ToSIVector(Floor);
        }else if(State.phase==golf::Phase::Roll)State.phase=golf::Phase::Flight;
        // Integrate only physical rolling displacement, before the cup
        // snaps the ball down; relief and teleports must not spin the mesh.
        if(bHasFloor && (State.phase==golf::Phase::Roll || State.phase==golf::Phase::Rest)){
            const auto Rotation=golf::rollVisual(Previous,State.pos,Normal(Next.ImpactNormal));
            if(Rotation.radians>0.){
                DisplayRotation=FQuat(FVector(Rotation.axis.x,Rotation.axis.y,Rotation.axis.z),
                                      Rotation.radians)*DisplayRotation;
            }
        }
        if(bHasCup && State.phase!=golf::Phase::Water) {
            if(!InCourse(ToUnrealVector(State.pos))) {
                State.phase=golf::Phase::OutOfBounds; State.vel={}; State.spin={};
            } else if(State.phase!=golf::Phase::Flight &&
                      golf::capturesCup(Previous,State.pos,ToSIVector(Cup),Speed)) {
                State.phase=golf::Phase::Holed; State.pos=ToSIVector(Cup)-golf::Vec{0,0,2*golf::Radius};
                PlayShotCue(ShotContacts.holeOut(),Cup,.72);
                State.vel={}; State.spin={};
            }
        }
    }
}
void AGolfBall::Tick(float DeltaSeconds){
    Super::Tick(DeltaSeconds);
    if(!IsMoving())return;
    Accumulator+=FMath::Clamp(double(DeltaSeconds),0.,.25);
    while(Accumulator>=golf::Dt && IsMoving()){Advance();Accumulator-=golf::Dt;}
    DisplayRotation.Normalize();
    SetActorLocationAndRotation(ToUnrealVector(State.pos),DisplayRotation);
    if(!IsMoving()&&HasShot)UE_LOG(LogTemp,Display,TEXT("%s"),*Summary());
}
FString AGolfBall::Summary() const {
    if(!HasShot)return TEXT("Ball ready");
    const TCHAR* Phase=IsHoled()?TEXT("Holed"):IsInWater()?TEXT("Water hazard"):
        IsOutOfBounds()?TEXT("Out of bounds"):IsMoving()?TEXT("In motion"):TEXT("At rest");
    return FString::Printf(TEXT("%s | carry %.1f yd | total %.1f yd | apex %.1f yd | flight %.2f s"),
        Phase,Horizontal(Start,HasLanding?Landing:State.pos)/.9144,Horizontal(Start,State.pos)/.9144,Apex/.9144,FlightTime);
}
