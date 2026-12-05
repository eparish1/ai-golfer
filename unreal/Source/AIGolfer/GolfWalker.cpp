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
    Input->BindAction("GolfHit", IE_Pressed, this, &AGolfWalker::HitShot);
    Input->BindAction("GolfNextClub", IE_Pressed, this, &AGolfWalker::NextClub);
    Input->BindAction("GolfPreviousClub", IE_Pressed, this, &AGolfWalker::PreviousClub);
    Input->BindAction("GolfResetBall", IE_Pressed, this, &AGolfWalker::ResetBall);
    Input->BindAction("GolfStats", IE_Pressed, this, &AGolfWalker::ShowShot);
    Input->BindAction("GolfGoToBall", IE_Pressed, this, &AGolfWalker::GoToBall);
    Input->BindAction("GolfFollow",IE_Pressed,this,&AGolfWalker::ToggleFollow);
    Input->BindAction("GolfPowerUp",IE_Pressed,this,&AGolfWalker::PowerUp);
    Input->BindAction("GolfPowerDown",IE_Pressed,this,&AGolfWalker::PowerDown);
    Input->BindAction("GolfLoftUp",IE_Pressed,this,&AGolfWalker::LoftUp);
    Input->BindAction("GolfLoftDown",IE_Pressed,this,&AGolfWalker::LoftDown);
    Input->BindAction("GolfSpinUp",IE_Pressed,this,&AGolfWalker::SpinUp);
    Input->BindAction("GolfSpinDown",IE_Pressed,this,&AGolfWalker::SpinDown);
    Input->BindAction("GolfAxisLeft",IE_Pressed,this,&AGolfWalker::AxisLeft);
    Input->BindAction("GolfAxisRight",IE_Pressed,this,&AGolfWalker::AxisRight);
    Input->BindAction("GolfStimpUp",IE_Pressed,this,&AGolfWalker::StimpUp);
    Input->BindAction("GolfStimpDown",IE_Pressed,this,&AGolfWalker::StimpDown);
    Input->BindAction("GolfDrop",IE_Pressed,this,&AGolfWalker::DropBall);
}
void AGolfWalker::Forward(float V) { if (Controller && ReferenceView < 0 && !bFollowing) AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::X), V); }
void AGolfWalker::Right(float V) { if (Controller && ReferenceView < 0 && !bFollowing) AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::Y), V); }
void AGolfWalker::LookYaw(float V) { if (ReferenceView < 0 && !bFollowing) AddControllerYawInput(V); }
void AGolfWalker::LookPitch(float V) { if (ReferenceView < 0 && !bFollowing) AddControllerPitchInput(V); }
void AGolfWalker::Sprint() { GetCharacterMovement()->MaxWalkSpeed = 800; }
void AGolfWalker::StopSprint() { GetCharacterMovement()->MaxWalkSpeed = 420; }

void AGolfWalker::BeginPlay()
{
    Super::BeginPlay();
    TeeLocation = GetActorLocation();
    TeeRotation = GetActorRotation();
}
void AGolfWalker::ToggleFly()
{
    if (ReferenceView >= 0 || bFollowing) return;
    bFlying = !bFlying;
    GetCharacterMovement()->SetMovementMode(bFlying ? MOVE_Flying : MOVE_Falling);
}
void AGolfWalker::Vertical(float V)
{
    if (bFlying && ReferenceView < 0 && !bFollowing) AddMovementInput(FVector::UpVector, V);
}
void AGolfWalker::ResetToTee()
{
    EndFollow();
    if (APlayerController* PC = Cast<APlayerController>(Controller)) PC->SetViewTarget(this);
    ReferenceView = -1;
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
    EndFollow();
    TArray<ACameraActor*> Views;
    for (int32 Index=0; Index<3; ++Index)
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
    {TEXT("Sand wedge"),75,35,9500},{TEXT("Putter"),8,0,0}};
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
void AGolfWalker::HitShot(){
    if(!Controller||ReferenceView>=0||!EnsureBall())return;
    if(bFollowing){GolfMessage(TEXT("Press C to return to aim view"));return;}
    if(Ball->IsHoled()){GolfMessage(TEXT("Hole complete; T starts a new round"));return;}
    if(Ball->IsInWater()){GolfMessage(TEXT("Water: press B to replay previous lie with one penalty stroke"));return;}
    const auto& C=Clubs[ClubIndex];
    const bool Putter=ClubIndex==UE_ARRAY_COUNT(Clubs)-1;
    golf::Launch Shot{C.Speed*Power,Putter?0.:FMath::Clamp(C.Angle+LoftOffset,1.,65.),
        Putter?0.:FMath::Clamp(C.Spin+SpinOffset,0.,12000.),Putter?0.:SpinAxis,Controller->GetControlRotation().Yaw};
    Ball->SetStimp(Stimp);
    if(Ball->Hit(Shot,Putter)){
        ++Strokes;
        GolfMessage(FString::Printf(TEXT("Stroke %d | %s | %.1f mph | %.0f deg | %.0f rpm | axis %.0f deg"),
            Strokes+Penalties,C.Name,Shot.mph,Shot.elevation,Shot.rpm,Shot.axisDeg));
    }else GolfMessage(TEXT("Ball moving or launch unavailable"));
}
void AGolfWalker::ClearShotAdjustments(){Power=1.;LoftOffset=SpinOffset=SpinAxis=0.;}
void AGolfWalker::NextClub(){ClubIndex=(ClubIndex+1)%UE_ARRAY_COUNT(Clubs);ClearShotAdjustments();ShowShot();}
void AGolfWalker::PreviousClub(){ClubIndex=(ClubIndex+UE_ARRAY_COUNT(Clubs)-1)%UE_ARRAY_COUNT(Clubs);ClearShotAdjustments();ShowShot();}
void AGolfWalker::PowerUp(){Power=FMath::Min(1.25,Power+.05);ShowShot();}
void AGolfWalker::PowerDown(){Power=FMath::Max(.05,Power-.05);ShowShot();}
void AGolfWalker::LoftUp(){LoftOffset=FMath::Min(25.,LoftOffset+1);ShowShot();}
void AGolfWalker::LoftDown(){LoftOffset=FMath::Max(-30.,LoftOffset-1);ShowShot();}
void AGolfWalker::SpinUp(){SpinOffset=FMath::Min(10000.,SpinOffset+500);ShowShot();}
void AGolfWalker::SpinDown(){SpinOffset=FMath::Max(-10000.,SpinOffset-500);ShowShot();}
void AGolfWalker::AxisLeft(){SpinAxis=FMath::Max(-45.,SpinAxis-3);ShowShot();}
void AGolfWalker::AxisRight(){SpinAxis=FMath::Min(45.,SpinAxis+3);ShowShot();}
void AGolfWalker::StimpUp(){Stimp=FMath::Min(15.,Stimp+1);ShowShot();}
void AGolfWalker::StimpDown(){Stimp=FMath::Max(5.,Stimp-1);ShowShot();}
void AGolfWalker::EndFollow(){
    if(!bFollowing)return;
    if(auto* PC=Cast<APlayerController>(Controller))PC->SetViewTarget(this);
    bFollowing=false;
}
void AGolfWalker::ToggleFollow(){
    if(bFollowing){EndFollow();return;}
    if(!IsValid(Ball)||ReferenceView>=0)return;
    if(auto* PC=Cast<APlayerController>(Controller)){
        GetCharacterMovement()->StopMovementImmediately();
        PC->SetViewTarget(Ball);bFollowing=true;
    }
}
void AGolfWalker::DropBall(){
    if(IsValid(Ball)&&Ball->DropAtPreviousLie()){
        ++Penalties;EndFollow();GoToBall();ShowShot();
    }else GolfMessage(TEXT("Penalty replay requires a ball in water"));
}
void AGolfWalker::ResetBall(){
    if(EnsureBall()&&!Ball->IsMoving()){
        if(Ball->PlaceAt(TeeLocation+TeeRotation.Vector()*100.)){
            Strokes=Penalties=0;ClubIndex=2;ClearShotAdjustments();ResetToTee();
            GolfMessage(TEXT("New round: ball reset to tee"));
        }
        else GolfMessage(TEXT("Could not reset ball"));
    }
}
void AGolfWalker::ShowShot(){
    const auto& C=Clubs[ClubIndex];
    const bool Putter=ClubIndex==UE_ARRAY_COUNT(Clubs)-1;
    const FString Shot=FString::Printf(TEXT("%s | %.1f mph | loft %.0f | spin %.0f | axis %.0f | stimp %.0f"),
        C.Name,C.Speed*Power,Putter?0.:FMath::Clamp(C.Angle+LoftOffset,1.,65.),
        Putter?0.:FMath::Clamp(C.Spin+SpinOffset,0.,12000.),Putter?0.:SpinAxis,Stimp);
    FString Status=IsValid(Ball)?Ball->Summary():TEXT("Ball not launched");
    if(IsValid(Ball)&&Ball->HasCup())Status+=FString::Printf(TEXT(" | %.1f yd to pin"),Ball->DistanceToCupYards());
    if(IsValid(Ball)&&Ball->IsHoled())Status+=FString::Printf(TEXT(" | Hole 12 finished: %d (%+d vs par 3)"),Strokes+Penalties,Strokes+Penalties-3);
    GolfMessage(FString::Printf(TEXT("%s\\nStrokes %d + penalties %d | %s"),*Shot,Strokes,Penalties,*Status));
}
void AGolfWalker::GoToBall(){
    if(!IsValid(Ball)||Ball->IsMoving()||Ball->IsInWater()||ReferenceView>=0)return;
    EndFollow();
    if(Ball->OnGreen()&&!Ball->IsHoled()){ClubIndex=UE_ARRAY_COUNT(Clubs)-1;ClearShotAdjustments();}
    FVector Near=Ball->GetActorLocation()-GetActorForwardVector()*150+FVector(0,0,100);
    GetCharacterMovement()->StopMovementImmediately();
    if(TeleportTo(Near,GetActorRotation()))ShowShot();
}
