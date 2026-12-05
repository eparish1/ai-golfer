#include "GolfWalker.h"
#include "GolfBall.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "Engine/GameViewportClient.h"
#include "UnrealClient.h"
#include "Camera/CameraActor.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"

AGolfWalker::AGolfWalker()
{
    PrimaryActorTick.bCanEverTick=true;
    GetCapsuleComponent()->InitCapsuleSize(34.0f, 88.0f);
    Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
    Camera->SetupAttachment(GetCapsuleComponent());
    Camera->SetRelativeLocation(FVector(0, 0, 76));
    Camera->bUsePawnControlRotation = true;
    Camera->SetFieldOfView(75.0f);
    bUseControllerRotationYaw = true;
    GetCharacterMovement()->bOrientRotationToMovement = false;
    GetCharacterMovement()->MaxWalkSpeed = 420;
    GetCharacterMovement()->MaxStepHeight = 35;
    GetCharacterMovement()->MaxFlySpeed = 1500;
    GetCharacterMovement()->BrakingDecelerationFlying = 1500;
}
void AGolfWalker::SetupPlayerInputComponent(UInputComponent* Input)
{
    Super::SetupPlayerInputComponent(Input);
    Input->BindAxis("MoveForward", this, &AGolfWalker::Forward);
    Input->BindAxis("MoveRight", this, &AGolfWalker::Right);
    Input->BindAxis("LookYaw", this, &AGolfWalker::LookYaw);
    Input->BindAxis("LookPitch", this, &AGolfWalker::LookPitch);
    Input->BindAction("Sprint", IE_Pressed, this, &AGolfWalker::Sprint);
    Input->BindAction("Sprint", IE_Released, this, &AGolfWalker::StopSprint);
    Input->BindAction("Fly", IE_Pressed, this, &AGolfWalker::ToggleFly);
    Input->BindAxis("Vertical", this, &AGolfWalker::Vertical);
    Input->BindAction("Reset", IE_Pressed, this, &AGolfWalker::ResetToTee);
    Input->BindAction("Screenshot", IE_Pressed, this, &AGolfWalker::CaptureScreenshot);
    Input->BindAction("ReferenceView", IE_Pressed, this, &AGolfWalker::CycleReferenceView);
    Input->BindAction("GolfHit", IE_Pressed, this, &AGolfWalker::PressShot);
    Input->BindAction("GolfHit", IE_Released, this, &AGolfWalker::ReleaseShot);
    Input->BindAction("GolfNextHole", IE_Pressed, this, &AGolfWalker::AdvanceRound);
    Input->BindAction("GolfNextClub", IE_Pressed, this, &AGolfWalker::NextClub);
    Input->BindAction("GolfPreviousClub", IE_Pressed, this, &AGolfWalker::PreviousClub);
    Input->BindAction("GolfResetBall", IE_Pressed, this, &AGolfWalker::ResetBall);
    Input->BindAction("GolfStats", IE_Pressed, this, &AGolfWalker::ShowShot);
    Input->BindAction("GolfGoToBall", IE_Pressed, this, &AGolfWalker::GoToBall);
}
void AGolfWalker::Forward(float V) { if (Controller && ReferenceView < 0) AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::X), V); }
void AGolfWalker::Right(float V) { if (Controller && ReferenceView < 0) AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::Y), V); }
void AGolfWalker::LookYaw(float V) { if (ReferenceView < 0) AddControllerYawInput(V); }
void AGolfWalker::LookPitch(float V) { if (ReferenceView < 0) AddControllerPitchInput(V); }
void AGolfWalker::Sprint() { GetCharacterMovement()->MaxWalkSpeed = 800; }
void AGolfWalker::StopSprint() { GetCharacterMovement()->MaxWalkSpeed = 420; }

void AGolfWalker::BeginPlay()
{
    Super::BeginPlay();
    TeeLocation = GetActorLocation();
    TeeRotation = GetActorRotation();
    if (GetWorld()->GetMapName().EndsWith(TEXT("AugustaBackNine")) && !LoadBackNine())
        UE_LOG(LogTemp,Error,TEXT("Back-nine course data missing or invalid; prepare it with setup-back-nine.sh."));
}
void AGolfWalker::ToggleFly()
{
    if (ReferenceView >= 0) return;
    bFlying = !bFlying;
    GetCharacterMovement()->SetMovementMode(bFlying ? MOVE_Flying : MOVE_Falling);
}
void AGolfWalker::Vertical(float V)
{
    if (bFlying && ReferenceView < 0) AddMovementInput(FVector::UpVector, V);
}
void AGolfWalker::ResetToTee()
{
    if (APlayerController* PC = Cast<APlayerController>(Controller)) PC->SetViewTarget(this);
    ReferenceView = -1;
    bCharging=false;
    GetCharacterMovement()->StopMovementImmediately();
    if (TeleportTo(TeeLocation, TeeRotation))
    {
        if (Controller) Controller->SetControlRotation(TeeRotation);
        bFlying = false;
        GetCharacterMovement()->SetMovementMode(MOVE_Falling);
    }
}
void AGolfWalker::CaptureScreenshot()
{
    FScreenshotRequest::RequestScreenshot(false);
}

void AGolfWalker::CycleReferenceView()
{
    APlayerController* PC = Cast<APlayerController>(Controller);
    if (!PC || !GetWorld()) return;
    TArray<ACameraActor*> Views;
    // Hole 12 has three reference cameras; the back nine has one per hole.
    const int32 Count=GetWorld()->GetMapName().EndsWith(TEXT("AugustaBackNine"))?9:3;
    for (int32 Index=0; Index<Count; ++Index)
    {
        const FName Tag(*FString::Printf(TEXT("AIGolferReference%d"), Index));
        for (TActorIterator<ACameraActor> It(GetWorld()); It; ++It)
        {
            if (It->ActorHasTag(Tag))
            {
                Views.Add(*It);
                break;
            }
        }
    }
    if (Views.IsEmpty()) return;
    ++ReferenceView;
    bCharging=false;
    GetCharacterMovement()->StopMovementImmediately();
    if (ReferenceView >= Views.Num())
    {
        ReferenceView = -1;
        PC->SetViewTarget(this);
    }
    else PC->SetViewTarget(Views[ReferenceView]);
}

namespace {
struct Club { const TCHAR* Name; double Speed, Angle, Spin; };
constexpr Club Clubs[]={
    {TEXT("Driver"),165,12,2600},{TEXT("5 iron"),132,14,4500},
    {TEXT("7 iron"),120,17,6500},{TEXT("9 iron"),100,24,8000},
    {TEXT("Sand wedge"),75,35,9500},{TEXT("Putter"),0,0,0}};
constexpr int32 PutterIndex=UE_ARRAY_COUNT(Clubs)-1;
void GolfMessage(const FString& Text){if(GEngine)GEngine->AddOnScreenDebugMessage(-1,5,FColor::White,Text);}
}
bool AGolfWalker::EnsureBall(){
    if(IsValid(Ball))return true;
    FActorSpawnParameters Params;Params.Owner=this;
    Ball=GetWorld()->SpawnActor<AGolfBall>(AGolfBall::StaticClass(),TeeLocation,FRotator::ZeroRotator,Params);
    if(!Ball)return false;
    if(!Ball->PlaceAt(TeeLocation+TeeRotation.Vector()*100.)){
        Ball->Destroy();Ball=nullptr;GolfMessage(TEXT("No dry tee surface found"));return false;
    }
    return true;
}
float AGolfWalker::ShotPower() const {
    return FMath::Clamp(float((GetWorld()->GetTimeSeconds()-ChargeStart)/1.4),0.f,1.f);
}
void AGolfWalker::PressShot(){
    if(Holes.IsEmpty()){HitShot(1.f);return;}
    if(!bRoundReady || Round.phase!=golf::RoundPhase::Playing || ReferenceView>=0 || bFlying
        || !Controller || !EnsureBall() || Ball->IsMoving() || Ball->NeedsRelief())return;
    bCharging=true;
    ChargeStart=GetWorld()->GetTimeSeconds();
}
void AGolfWalker::ReleaseShot(){
    if(!bCharging)return;
    const float Power=ShotPower();
    bCharging=false;
    HitShot(Power);
}
void AGolfWalker::HitShot(float Power){
    if(!Controller||ReferenceView>=0||!EnsureBall())return;
    if(!Holes.IsEmpty()&&(!bRoundReady||Round.phase!=golf::RoundPhase::Playing||bFlying))return;
    const auto& C=Clubs[ClubIndex];
    const FVector Lie=Ball->GetActorLocation();
    const double Yaw=Controller->GetControlRotation().Yaw;
    const bool bPutt=ClubIndex==PutterIndex;
    const double Speed=bPutt?4.6*FMath::Max(double(Power),.025):C.Speed*FMath::Max(double(Power),.14);
    const bool bHit=bPutt?Ball->Putt(Speed,Yaw):Ball->Hit({Speed,C.Angle,C.Spin*std::sqrt(FMath::Max(double(Power),.14)),0,Yaw});
    if(!bHit){GolfMessage(TEXT("Ball not ready. Wait or take relief with T."));return;}
    if(bRoundReady){
        Round.strike();
        PriorLie=Lie;
        bHasPriorLie=true;
        bWasMoving=true;
    }else if(bPutt)GolfMessage(FString::Printf(TEXT("Putter | %.1f m/s"),Speed));
    else GolfMessage(FString::Printf(TEXT("%s | %.0f mph | %.0f deg"),C.Name,Speed,C.Angle));
}
void AGolfWalker::Tick(float DeltaSeconds){
    Super::Tick(DeltaSeconds);
    if(Holes.IsEmpty())return;
    if(!bRoundReady&&Controller){
        if(!SetUpCurrentHole()){
            GolfMessage(TEXT("Could not set up the back nine. Check course terrain and play data."));
            Holes.Reset();
        }else bRoundReady=true;
    }
    if(!bRoundReady||!IsValid(Ball))return;
    if(Ball->IsHoled()){
        if(Round.holeOut())bShowScorecard=true;
    }else if(bWasMoving&&!Ball->IsMoving()&&!Ball->NeedsRelief()&&Ball->IsOnGreen()){
        ClubIndex=PutterIndex;
    }
    bWasMoving=Ball->IsMoving();
}
void AGolfWalker::NextClub(){
    if(bCharging)return;
    ClubIndex=(ClubIndex+1)%UE_ARRAY_COUNT(Clubs);
    if(Holes.IsEmpty())ShowShot();
}
void AGolfWalker::PreviousClub(){
    if(bCharging)return;
    ClubIndex=(ClubIndex+UE_ARRAY_COUNT(Clubs)-1)%UE_ARRAY_COUNT(Clubs);
    if(Holes.IsEmpty())ShowShot();
}
void AGolfWalker::ResetBall(){
    if(!Holes.IsEmpty()){
        if(!bRoundReady||!bHasPriorLie||Round.phase!=golf::RoundPhase::Playing
            || !IsValid(Ball)||Ball->IsMoving())return;
        if(Ball->PlaceAt(PriorLie)){
            Round.penalty();
            bHasPriorLie=false;
            bWasMoving=false;
            GolfMessage(TEXT("Played again from previous lie: one penalty stroke."));
            GoToBall();
        }
        return;
    }
    if(EnsureBall()&&!Ball->IsMoving()){
        if(Ball->PlaceAt(TeeLocation+TeeRotation.Vector()*100.))GolfMessage(TEXT("Ball reset to tee"));
        else GolfMessage(TEXT("Could not reset ball"));
    }
}
void AGolfWalker::ShowShot(){
    if(!Holes.IsEmpty()){bShowScorecard=!bShowScorecard;return;}
    GolfMessage(FString::Printf(TEXT("%s | %s"),Clubs[ClubIndex].Name,IsValid(Ball)?*Ball->Summary():TEXT("Ball not launched")));
}
void AGolfWalker::GoToBall(){
    if(!IsValid(Ball)||Ball->IsMoving()||Ball->NeedsRelief()||Ball->IsHoled()||ReferenceView>=0)return;
    FRotator Aim=GetActorRotation();
    if(bRoundReady){
        const FVector Toward=CupPoint-Ball->GetActorLocation();
        if(Toward.SizeSquared2D()>1.)Aim=FRotator(0,Toward.Rotation().Yaw,0);
    }
    const FVector Near=Ball->GetActorLocation()-Aim.Vector()*150+FVector(0,0,120);
    GetCharacterMovement()->StopMovementImmediately();
    if(TeleportTo(Near,Aim)){
        if(Controller) Controller->SetControlRotation(Aim);
        bFlying=false;
        GetCharacterMovement()->SetMovementMode(MOVE_Falling);
    }
}
bool AGolfWalker::RoundTarget(FVector& Target) const {
    if(!bRoundReady||Round.phase!=golf::RoundPhase::Playing||ReferenceView>=0)return false;
    Target=CupPoint+FVector(0,0,150);
    return true;
}
void AGolfWalker::RoundHUD(TArray<FString>& Lines,float& Power) const {
    Power=bCharging?ShotPower():-1.f;
    if(Holes.IsEmpty())return;
    if(!bRoundReady){Lines.Add(TEXT("Loading back nine…"));return;}
    const auto& Hole=Holes[static_cast<int32>(Round.index)];
    switch(Round.phase) {
    case golf::RoundPhase::Playing:
        Lines.Add(FString::Printf(TEXT("HOLE %d  |  %s  |  PAR %d"),Round.hole(),*Hole.Name,Hole.Par));
        if(IsValid(Ball)){
            const double Yards=FVector::Dist2D(CupPoint,Ball->GetActorLocation())/91.44;
            Lines.Add(FString::Printf(TEXT("%s   /   %.1f yd to pin   /   %d strokes"),Clubs[ClubIndex].Name,Yards,Round.strokes));
            if(Ball->NeedsRelief())
                Lines.Add(Ball->IsInWater()?TEXT("Water. Press T to rehit (+1 penalty)."):TEXT("Out of bounds. Press T to rehit (+1 penalty)."));
            else if(Ball->IsMoving())Lines.Add(TEXT("Ball in motion"));
            else Lines.Add(TEXT("Hold click to set power, release to strike. Q/E club, G go to ball."));
        }
        break;
    case golf::RoundPhase::Holed:
        Lines.Add(FString::Printf(TEXT("HOLE %d  |  %d strokes"),Round.hole(),Round.strokes));
        Lines.Add(TEXT("Enter: next tee"));
        break;
    case golf::RoundPhase::Finished:
        Lines.Add(FString::Printf(TEXT("BACK NINE COMPLETE  |  %d strokes  |  %+d to par"),Round.total(),Round.total()-Round.totalPar()));
        Lines.Add(TEXT("Enter: new round"));
        break;
    }
    if(bShowScorecard||Round.phase!=golf::RoundPhase::Playing){
        Lines.Add(TEXT("Hole     Par     Strokes"));
        for(std::size_t idx=0;idx<golf::Round::Count;++idx){
            const FString Value=Round.scores[idx]?FString::FromInt(Round.scores[idx]):TEXT("–");
            Lines.Add(FString::Printf(TEXT(" %2d        %d         %s"),10+int(idx),Round.pars[idx],*Value));
        }
        Lines.Add(FString::Printf(TEXT("Completed: %d strokes / %+d to par"),Round.total(),Round.total()-Round.completedPar()));
    }else Lines.Add(TEXT("Tab: scorecard"));
}
