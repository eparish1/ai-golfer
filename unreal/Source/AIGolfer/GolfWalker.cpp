#include "GolfWalker.h"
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
