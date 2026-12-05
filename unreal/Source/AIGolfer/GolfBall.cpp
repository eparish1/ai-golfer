#include "GolfBall.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "LandscapeProxy.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "GameFramework/Pawn.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraTypes.h"
#include "DrawDebugHelpers.h"
#include "Engine/Engine.h"

namespace {
golf::Vec SI(FVector v){return {v.X/100.,v.Y/100.,v.Z/100.};}
FVector UE(golf::Vec v){return FVector(v.x*100.,v.y*100.,v.z*100.);}
golf::Vec Normal(FVector v){return {v.X,v.Y,v.Z};}
double Horizontal(golf::Vec a,golf::Vec b){return std::hypot(a.x-b.x,a.y-b.y);}
}
AGolfBall::AGolfBall(){
    PrimaryActorTick.bCanEverTick=true;
    Mesh=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("GolfBallMesh"));
    SetRootComponent(Mesh);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetMobility(EComponentMobility::Movable);
    if(auto* Sphere=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"))){
        Mesh->SetStaticMesh(Sphere);
        Mesh->SetRelativeScale3D(FVector(2*golf::Radius));
    }
}
void AGolfBall::BeginPlay(){Super::BeginPlay();LoadSurface();FindCup();}
void AGolfBall::LoadSurface(){
    for(TActorIterator<ALandscapeProxy> It(GetWorld());It;++It){
        FVector Extent;It->GetActorBounds(false,CourseCenter,Extent);break;
    }
    const FString Map=GetWorld()->GetMapName();
    const FString Folder=Map.Contains(TEXT("Hole12_Lidar"))?TEXT("hole12-lidar"):TEXT("hole12");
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
    State={SI(Hit.ImpactPoint+Hit.ImpactNormal*(golf::Radius*100.+.1)),{},{},golf::Phase::Rest};
    Accumulator=0;HasLanding=HasShot=false;FlightTime=Apex=0;Trail.Reset();TrailClock=0;
    SetActorLocation(UE(State.pos));return true;
}
bool AGolfBall::Hit(const golf::Launch& Shot,bool bPutt){
    if(IsMoving()||IsInWater()||IsHoled())return false;
    if(bPutt){
        FHitResult Floor;
        if(!GroundAt(UE(State.pos),Floor))return false;
        State=golf::putt(State.pos,Shot.mph,Shot.yawDeg,Normal(Floor.ImpactNormal));
    }else State=golf::launch(State.pos,Shot);
    Start=State.pos;Landing=Start;
    bPuttShot=bPutt;HasShot=true;HasLanding=bPutt;FlightTime=Apex=Accumulator=0;
    Trail.Reset();Trail.Add(UE(Start));TrailClock=0;
    CameraForward=FRotator(0,Shot.yawDeg,0).Vector();
    return true;
}
bool AGolfBall::DropAtPreviousLie(){
    if(!IsInWater()||!HasShot)return false;
    return PlaceAt(UE(Start));
}
bool AGolfBall::OnGreen() const {return SurfaceAt(GetActorLocation())==golf::Surface::Green;}
double AGolfBall::DistanceToCupYards() const {return bHasCup?Horizontal(State.pos,Cup)/.9144:-1.;}
void AGolfBall::FindCup(){
    // Existing generated maps already have a reference camera at the green target.
    // Snap to the nearest classified green pixel, not a surveyed tournament pin.
    if(SurfaceBytes.IsEmpty())return;
    FVector Target;bool Found=false;
    for(TActorIterator<ACameraActor> It(GetWorld());It;++It)
        if(It->ActorHasTag(FName(TEXT("AIGolferReference1")))){Target=It->GetActorLocation();Found=true;break;}
    if(!Found)return;
    double Best=1e30;FVector BestPoint;
    for(uint32 Y=0;Y<Rows;++Y)for(uint32 X=0;X<Cols;++X){
        if(SurfaceBytes[28+Y*Cols+X]!=static_cast<uint8>(golf::Surface::Green))continue;
        FVector P(CourseCenter.X+((X+.5)/Cols-.5)*Width,CourseCenter.Y+((Y+.5)/Rows-.5)*Depth,Target.Z);
        double D=FVector::DistSquared2D(P,Target);
        if(D<Best){Best=D;BestPoint=P;}
    }
    FHitResult Floor;
    if(Best<2500.*2500. && GroundAt(BestPoint,Floor)){
        Cup=SI(Floor.ImpactPoint+FVector(0,0,100*golf::Radius));bHasCup=true;
    }
}
void AGolfBall::DrawCourseMarkers() const{
    for(int32 I=1;I<Trail.Num();++I)
        DrawDebugLine(GetWorld(),Trail[I-1],Trail[I],FColor(255,210,70),false,0,0,2.);
    if(!bHasCup||IsHoled())return;
    FVector P=UE(Cup)-FVector(0,0,100*golf::Radius);
    DrawDebugCircle(GetWorld(),P+FVector(0,0,1),5.4,32,FColor::Black,false,0,0,1.5,FVector::ForwardVector,FVector::RightVector,false);
    FVector Top=P+FVector(0,0,210);
    DrawDebugLine(GetWorld(),P,Top,FColor::White,false,0,0,2.);
    DrawDebugLine(GetWorld(),Top,Top+FVector(40,0,-15),FColor::Red,false,0,0,5.);
    DrawDebugLine(GetWorld(),Top+FVector(40,0,-15),Top+FVector(0,0,-30),FColor::Red,false,0,0,5.);
    DrawDebugLine(GetWorld(),Top,Top+FVector(0,0,-30),FColor::Red,false,0,0,5.);
}
void AGolfBall::CalcCamera(float DeltaTime,FMinimalViewInfo& OutResult){
    (void)DeltaTime;
    FVector Target=GetActorLocation();
    FVector Location=Target-CameraForward*650+FVector(0,0,240);
    FHitResult Floor;
    if(GroundAt(Location,Floor))Location.Z=FMath::Max(Location.Z,Floor.ImpactPoint.Z+180.);
    OutResult.Location=Location;
    OutResult.Rotation=(Target-Location).Rotation();
    OutResult.FOV=72.f;
}
void AGolfBall::SetWind(FVector WindMps){Air.wind=Normal(WindMps);}
void AGolfBall::Advance(){
    if(State.phase==golf::Phase::Flight){
        const golf::Ball Previous=State;
        golf::flight(State,Air);
        FCollisionQueryParams Params(SCENE_QUERY_STAT(GolfFlight),true,this);
        if(GetOwner())Params.AddIgnoredActor(GetOwner());
        FHitResult Hit;
        if(GetWorld()->SweepSingleByChannel(Hit,UE(Previous.pos),UE(State.pos),FQuat::Identity,ECC_Visibility,
            FCollisionShape::MakeSphere(golf::Radius*100.),Params)){
            const double Fraction=FMath::Clamp(double(Hit.Time),0.,1.);
            State=Previous;golf::flight(State,Air,golf::Dt*Fraction);
            State.pos=SI(Hit.Location+Hit.ImpactNormal*.1);
            if(!HasLanding){Landing=State.pos;HasLanding=true;FlightTime+=golf::Dt*Fraction;}
            const auto Surface=SurfaceAt(Hit.ImpactPoint);
            golf::impact(State,Normal(Hit.ImpactNormal),Surface);
        }else if(!HasLanding)FlightTime+=golf::Dt;
        Apex=std::max(Apex,State.pos.z-Start.z);
        if(State.pos.z<Start.z-200 || (!HasLanding&&FlightTime>30)){State.phase=golf::Phase::Rest;State.vel={};}
    }else if(State.phase==golf::Phase::Roll){
        FHitResult Hit;
        if(!GroundAt(UE(State.pos),Hit)){State.phase=golf::Phase::Flight;return;}
        const auto Previous=State.pos;
        golf::roll(State,Normal(Hit.ImpactNormal),SurfaceAt(Hit.ImpactPoint),golf::Dt,Stimp);
        FHitResult Next;
        if(GroundAt(UE(State.pos),Next)){
            const FVector Floor=Next.ImpactPoint+Next.ImpactNormal*(100*golf::Radius+.1);
            if(UE(State.pos).Z-Floor.Z>15 && State.phase!=golf::Phase::Water){State.phase=golf::Phase::Flight;}
            else State.pos=SI(Floor);
        }else if(State.phase==golf::Phase::Roll)State.phase=golf::Phase::Flight;
        if(bHasCup&&(State.phase==golf::Phase::Roll||State.phase==golf::Phase::Rest)&&
           golf::cupCapture(Previous,State.pos,Cup,golf::norm(State.vel))){
            State.pos=Cup;State.vel={};State.spin={};State.phase=golf::Phase::Holed;
        }
    }
}
void AGolfBall::Tick(float DeltaSeconds){
    Super::Tick(DeltaSeconds);
    DrawCourseMarkers();
    if(!IsMoving())return;
    Accumulator+=FMath::Clamp(double(DeltaSeconds),0.,.25);
    while(Accumulator>=golf::Dt && IsMoving()){
        Advance();Accumulator-=golf::Dt;TrailClock+=golf::Dt;
        if(TrailClock>=.08 && Trail.Num()<600){Trail.Add(UE(State.pos));TrailClock=0;}
    }
    SetActorLocation(UE(State.pos));
    if(!IsMoving()&&HasShot){
        Trail.Add(UE(State.pos));
        UE_LOG(LogTemp,Display,TEXT("%s"),*Summary());
        if(GEngine)GEngine->AddOnScreenDebugMessage(-1,6,FColor::White,Summary());
    }
}
FString AGolfBall::Summary() const {
    if(!HasShot)return TEXT("Ball ready");
    const TCHAR* Phase=IsHoled()?TEXT("Holed"):IsInWater()?TEXT("Water hazard"):IsMoving()?TEXT("In motion"):TEXT("At rest");
    return FString::Printf(TEXT("%s | carry %.1f yd | total %.1f yd | apex %.1f yd | flight %.2f s"),
        Phase,Horizontal(Start,HasLanding?Landing:State.pos)/.9144,Horizontal(Start,State.pos)/.9144,Apex/.9144,FlightTime);
}
