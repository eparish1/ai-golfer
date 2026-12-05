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
    {TEXT("Sand wedge"),75,35,9500}};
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
    const auto& C=Clubs[ClubIndex];
    if(Ball->Hit({C.Speed,C.Angle,C.Spin,0,Controller->GetControlRotation().Yaw}))
        GolfMessage(FString::Printf(TEXT("%s | %.0f mph | %.0f deg | %.0f rpm"),C.Name,C.Speed,C.Angle,C.Spin));
    else GolfMessage(TEXT("Ball moving or in water; reset after hazard"));
}
void AGolfWalker::NextClub(){ClubIndex=(ClubIndex+1)%UE_ARRAY_COUNT(Clubs);ShowShot();}
void AGolfWalker::PreviousClub(){ClubIndex=(ClubIndex+UE_ARRAY_COUNT(Clubs)-1)%UE_ARRAY_COUNT(Clubs);ShowShot();}
void AGolfWalker::ResetBall(){
    if(EnsureBall()&&!Ball->IsMoving()){
        if(Ball->PlaceAt(TeeLocation+TeeRotation.Vector()*100.))GolfMessage(TEXT("Ball reset to tee"));
        else GolfMessage(TEXT("Could not reset ball"));
    }
}
void AGolfWalker::ShowShot(){
    GolfMessage(FString::Printf(TEXT("%s | %s"),Clubs[ClubIndex].Name,IsValid(Ball)?*Ball->Summary():TEXT("Ball not launched")));
}
void AGolfWalker::GoToBall(){
    if(!IsValid(Ball)||Ball->IsMoving()||Ball->IsInWater()||ReferenceView>=0)return;
    FVector Near=Ball->GetActorLocation()-GetActorForwardVector()*150+FVector(0,0,100);
    GetCharacterMovement()->StopMovementImmediately();
    TeleportTo(Near,GetActorRotation());
}
