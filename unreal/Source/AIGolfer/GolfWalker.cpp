#include "GolfWalker.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"

AGolfWalker::AGolfWalker()
{
    GetCapsuleComponent()->InitCapsuleSize(34.0f, 88.0f);
    Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
    Camera->SetupAttachment(GetCapsuleComponent());
    Camera->SetRelativeLocation(FVector(0, 0, 76));
    Camera->bUsePawnControlRotation = true;
    bUseControllerRotationYaw = true;
    GetCharacterMovement()->bOrientRotationToMovement = false;
    GetCharacterMovement()->MaxWalkSpeed = 420;
    GetCharacterMovement()->MaxStepHeight = 35;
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
}
void AGolfWalker::Forward(float V) { if (Controller) AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::X), V); }
void AGolfWalker::Right(float V) { if (Controller) AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::Y), V); }
void AGolfWalker::LookYaw(float V) { AddControllerYawInput(V); }
void AGolfWalker::LookPitch(float V) { AddControllerPitchInput(V); }
void AGolfWalker::Sprint() { GetCharacterMovement()->MaxWalkSpeed = 800; }
void AGolfWalker::StopSprint() { GetCharacterMovement()->MaxWalkSpeed = 420; }
