#include "GolfWalker.h"
#include "GolfCoursePaths.h"
#include "GolfRoundSession.h"
#include "HAL/PlatformMisc.h"
#include "GolfBall.h"
#include "GolfPinVisual.h"
#include "GolfTeeMarkers.h"
#include "Engine/StaticMeshActor.h"
#include "GolfConditions.h"
#include "GolfGreenGrid.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "DrawDebugHelpers.h"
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
    Input->BindAction("GolfLeaderboard", IE_Pressed, this, &AGolfWalker::ToggleLeaderboard);
    Input->BindAction("GolfNextHole", IE_Pressed, this, &AGolfWalker::AdvanceRound);
    Input->BindAction("GolfNextClub", IE_Pressed, this, &AGolfWalker::NextClub);
    Input->BindAction("GolfPreviousClub", IE_Pressed, this, &AGolfWalker::PreviousClub);
    Input->BindAction("GolfResetBall", IE_Pressed, this, &AGolfWalker::ResetBall);
    Input->BindAction("GolfStats", IE_Pressed, this, &AGolfWalker::ShowShot);
    Input->BindAction("GolfGoToBall", IE_Pressed, this, &AGolfWalker::GoToBall);
    Input->BindAction("GolfPuttView", IE_Pressed, this, &AGolfWalker::TogglePuttView);
    Input->BindAction("GolfPuttRange", IE_Pressed, this, &AGolfWalker::TogglePuttRange);
    Input->BindAction("GolfShortChoice", IE_Pressed, this, &AGolfWalker::CycleShortChoice);
    Input->BindAction("GolfFlightWindow", IE_Pressed, this, &AGolfWalker::CycleFlightWindow);
    Input->BindAction("GolfSwingMode", IE_Pressed, this, &AGolfWalker::ToggleSwingMode);
    Input->BindAction("GolfFollowCamera", IE_Pressed, this, &AGolfWalker::ToggleFollowCamera);
    Input->BindAction("GolfCancelSwing", IE_Pressed, this, &AGolfWalker::CancelSwing);
    Input->BindAction("GolfHoleSelector", IE_Pressed, this, &AGolfWalker::ToggleHoleSelector);
    Input->BindAction("GolfPreviousHoleChoice", IE_Pressed, this, &AGolfWalker::PreviousHoleChoice);
    Input->BindAction("GolfNextHoleChoice", IE_Pressed, this, &AGolfWalker::NextHoleChoice);
}
void AGolfWalker::Forward(float V) { if (Controller && ReferenceView < 0 && !bFollowing && !bCharging && !bHoleSelector) AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::X), V); }
void AGolfWalker::Right(float V) { if (Controller && ReferenceView < 0 && !bFollowing && !bCharging && !bHoleSelector) AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::Y), V); }
void AGolfWalker::LookYaw(float V) { if (ReferenceView < 0 && !bFollowing && !bHoleSelector) AddControllerYawInput(V*(bPuttView?.28f:1.f)); }
void AGolfWalker::LookPitch(float V) { if (ReferenceView < 0 && !bFollowing && !bHoleSelector) AddControllerPitchInput(V); }
void AGolfWalker::Sprint() { GetCharacterMovement()->MaxWalkSpeed = 800; }
void AGolfWalker::StopSprint() { GetCharacterMovement()->MaxWalkSpeed = 420; }

void AGolfWalker::BeginPlay()
{
    Super::BeginPlay();
    FString DisplayName=FPlatformMisc::GetEnvironmentVariable(TEXT("AIGOLFER_PLAYER_NAME"));
    DisplayName.ReplaceInline(TEXT("\r"),TEXT(" "));
    DisplayName.ReplaceInline(TEXT("\n"),TEXT(" "));
    DisplayName.ReplaceInline(TEXT("\t"),TEXT(" "));
    DisplayName.TrimStartAndEndInline();
    if(!DisplayName.IsEmpty())ScorebugPlayer=DisplayName.Left(40);
    SetupBroadcast();
    TeeLocation = GetActorLocation();
    TeeRotation = GetActorRotation();
    if (NineFolder(GetWorld()->GetMapName()) && !LoadNine())
        UE_LOG(LogTemp,Error,TEXT("Nine-hole course data missing or invalid; prepare the matching front- or back-nine map."));
}
void AGolfWalker::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    StopFollowCamera(false);
    if(IsValid(FollowCamera))FollowCamera->Destroy();
    if(IsValid(PinVisual))PinVisual->Destroy();
    if(IsValid(TeeMarkers))TeeMarkers->Destroy();
    if(IsValid(FlagPole))FlagPole->Destroy();
    if(IsValid(PinFlag))PinFlag->Destroy();
    ClearBroadcast();
    Super::EndPlay(EndPlayReason);
}
void AGolfWalker::ToggleFly()
{
    if(bHoleSelector)return;
    if (ReferenceView >= 0) return;
    StopFollowCamera(false);
    bPuttView=false;
    bCharging=false;
    bFlying = !bFlying;
    GetCharacterMovement()->SetMovementMode(bFlying ? MOVE_Flying : MOVE_Falling);
}
void AGolfWalker::Vertical(float V)
{
    if (bFlying && ReferenceView < 0 && !bHoleSelector) AddMovementInput(FVector::UpVector, V);
}
void AGolfWalker::ResetToTee()
{
    bHoleSelector=false;
    StopFollowCamera(false);
    if (APlayerController* PC = Cast<APlayerController>(Controller)) PC->SetViewTarget(this);
    ReferenceView = -1;
    bPuttView=false;
    CancelSwing();
    LastStrike.Reset();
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
    if(bHoleSelector)return;
    APlayerController* PC = Cast<APlayerController>(Controller);
    if (!PC || !GetWorld()) return;
    TArray<ACameraActor*> Views;
    // Hole 12 has three reference cameras; the back nine has one per hole.
    // Keep the tour on the current hole. Old maps still have a single overview.
    const FString Map=GetWorld()->GetMapName();
    const bool bFront=IsCourseFrontNine(Map);
    const bool bBackNine=!bFront && NineFolder(Map)!=nullptr;
    const int32 Hole=bRoundReady?Round.hole():(bFront?1:10);
    TArray<int32> Indices{0,1,2};
    if(IsPebbleNine(Map))Indices={Hole-(bFront?1:10)};
    else if(bFront)Indices={10*Hole,10*Hole+1,10*Hole+2};
    else if(bBackNine)
    {
        if(Hole==10) Indices={9,10,11,0};
        else Indices={10*Hole,10*Hole+1,10*Hole+2,Hole-10};
    }
    for (int32 Index : Indices)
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
    StopFollowCamera(false);
    ++ReferenceView;
    bCharging=false;
    GetCharacterMovement()->StopMovementImmediately();
    if (ReferenceView >= Views.Num())
    {
        ReferenceView = -1;
        PC->SetViewTarget(this);
    }
    else
    {
        ACameraActor* View=Views[ReferenceView];
        ReferenceViewTitle=TEXT("Course overview");
        for(const FName& Tag : View->Tags)
        {
            const FString Text=Tag.ToString();
            if(Text.StartsWith(TEXT("GolfView=")))
            {
                ReferenceViewTitle=Text.Mid(9);
                break;
            }
        }
        PC->SetViewTarget(View);
    }
}

namespace {
constexpr const TCHAR* ClubNames[]={
    TEXT("Driver"),TEXT("3 wood"),TEXT("4 hybrid"),TEXT("4 iron"),TEXT("5 iron"),
    TEXT("6 iron"),TEXT("7 iron"),TEXT("8 iron"),TEXT("9 iron"),TEXT("Pitching wedge"),
    TEXT("Gap wedge"),TEXT("Sand wedge"),TEXT("Lob wedge"),TEXT("Putter")};
static_assert(UE_ARRAY_COUNT(ClubNames)==golf::ClubCount);
constexpr int32 PutterIndex=golf::Putter;
const TCHAR* FlightName(golf::FlightWindow Window){
    switch(Window){
    case golf::FlightWindow::Low:return TEXT("Low");
    case golf::FlightWindow::High:return TEXT("High");
    default:return TEXT("Stock");
    }
}
const TCHAR* ShortName(golf::ShortStyle Style){
    switch(Style){
    case golf::ShortStyle::Chip:return TEXT("Chip");
    case golf::ShortStyle::Pitch:return TEXT("Pitch");
    case golf::ShortStyle::Splash:return TEXT("Bunker splash");
    default:return TEXT("Full swing");
    }
}
const TCHAR* LieName(golf::Surface Lie){
    switch(Lie){
    case golf::Surface::Tee:return TEXT("Tee");
    case golf::Surface::Fairway:return TEXT("Fairway");
    case golf::Surface::Green:return TEXT("Green");
    case golf::Surface::Bunker:return TEXT("Bunker");
    case golf::Surface::Path:return TEXT("Cart path");
    case golf::Surface::Woodland:return TEXT("Pine straw");
    case golf::Surface::Water:return TEXT("Water");
    default:return TEXT("Rough");
    }
}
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
    if(Holes.IsEmpty())PlaceTeeMarkers();
    return true;
}
golf::ShortStyle AGolfWalker::ActiveShortStyle() const {
    if(!bRoundReady || Round.phase!=golf::RoundPhase::Playing || !IsValid(Ball) ||
       Ball->IsMoving() || Ball->NeedsRelief() || Ball->IsHoled())return golf::ShortStyle::Full;
    const double Yards=FVector::Dist2D(CupPoint,Ball->GetActorLocation())/91.44;
    return golf::shortStyle(ShortChoice,Ball->LieSurface(),Yards,ClubIndex==PutterIndex,Round.strokes>0);
}
bool AGolfWalker::UsesClassicSwing() const {
    return bThreeClick && ActiveShortStyle()==golf::ShortStyle::Full;
}
void AGolfWalker::CycleShortChoice(){
    if(!bRoundReady || bCharging || bFollowing || bFlying || ReferenceView>=0 ||
       bHoleSelector || bShowLeaderboard || Round.phase!=golf::RoundPhase::Playing ||
       !IsValid(Ball) || Ball->IsMoving() || Ball->NeedsRelief() || Ball->IsOnGreen() || !IsAtBall())return;
    if(ClubIndex==PutterIndex)ClubIndex=golf::SandWedge;
    if(Ball->LieSurface()==golf::Surface::Bunker){
        ShortChoice=ActiveShortStyle()==golf::ShortStyle::Splash?golf::ShortChoice::Full:golf::ShortChoice::Pitch;
    }else switch(ShortChoice){
        case golf::ShortChoice::Auto:ShortChoice=golf::ShortChoice::Chip;break;
        case golf::ShortChoice::Chip:ShortChoice=golf::ShortChoice::Pitch;break;
        case golf::ShortChoice::Pitch:ShortChoice=golf::ShortChoice::Full;break;
        case golf::ShortChoice::Full:ShortChoice=golf::ShortChoice::Auto;break;
    }
    NextShortPreview=0.;
    GolfMessage(FString::Printf(TEXT("%s%s"),ShortName(ActiveShortStyle()),
                               ShortChoice==golf::ShortChoice::Auto?TEXT(" (auto)"):TEXT("")));
}
void AGolfWalker::CycleFlightWindow(){
    if(bCharging||bFollowing||bFlying||ReferenceView>=0||bShowScorecard||bHoleSelector||
        bShowLeaderboard||IsPutterSelected()||ActiveShortStyle()!=golf::ShortStyle::Full||
        (IsValid(Ball)&&(Ball->IsMoving()||Ball->NeedsRelief()||Ball->IsHoled())))return;
    switch(FlightWindow){
    case golf::FlightWindow::Stock:FlightWindow=golf::FlightWindow::Low;break;
    case golf::FlightWindow::Low:FlightWindow=golf::FlightWindow::High;break;
    default:FlightWindow=golf::FlightWindow::Stock;break;
    }
}
void AGolfWalker::TickShortPreview(){
    const auto Style=ActiveShortStyle();
    if(Style==golf::ShortStyle::Full || !Controller || !IsAtBall() || bFollowing ||
       bFlying || bHoleSelector || bShowScorecard || bShowLeaderboard || ReferenceView>=0){
        PreviewStyle=golf::ShortStyle::Full;
        return;
    }
    const FVector Lie=Ball->GetActorLocation();
    const double Yaw=Controller->GetControlRotation().Yaw;
    const double Now=GetWorld()->GetTimeSeconds();
    const auto Profile=golf::shortProfile(Style,Ball->LieSurface());
    const double Charge=bCharging?ShotPower():golf::suggestedShortCharge(
        Style,Profile,FVector::Dist2D(CupPoint,Lie)/91.44);
    if(Style==PreviewStyle && Lie==ShortPreviewLie &&
       (Now<NextShortPreview || (FMath::Abs(FMath::FindDeltaAngleDegrees(PreviewYaw,Yaw))<.45 &&
                                FMath::Abs(PreviewCharge-Charge)<.018)))return;
    PreviewStyle=Style;
    ShortPreviewLie=Lie;
    PreviewYaw=Yaw;
    PreviewCharge=Charge;
    NextShortPreview=Now+.22;
    Ball->PreviewShortShot(golf::shortLaunch(Profile,Charge,Yaw),ShortPreview);
}
const FGolfShortPreview* AGolfWalker::ShortPreviewHUD() const {
    return PreviewStyle!=golf::ShortStyle::Full && ShortPreview.bContact && IsValid(Ball) &&
           !Ball->IsMoving() && !Ball->NeedsRelief() && !bShowScorecard && !bFollowing
        ? &ShortPreview:nullptr;
}
bool AGolfWalker::ShortCarryMeter(float Charge,double& Yards) const {
    const auto Style=ActiveShortStyle();
    if(Charge<0.f || Style==golf::ShortStyle::Full)return false;
    Yards=golf::shortCarry(golf::shortProfile(Style,Ball->LieSurface()),Charge);
    return true;
}
double AGolfWalker::SwingPowerSeconds() const {
    const auto Style=ActiveShortStyle();
    if(Style!=golf::ShortStyle::Full)return golf::shortProfile(Style,Ball->LieSurface()).chargeSeconds;
    return ClubIndex==PutterIndex && bRoundReady ? 1.6*golf::puttChargeSeconds(PuttRange) : 1.4;
}
float AGolfWalker::ShotPower() const {
    if(UsesClassicSwing()&&bSnapStage&&bCharging)return LockedPower;
    const double Limit=UsesClassicSwing()&&ClubIndex!=PutterIndex?golf::SwingLimit:1.;
    return float(FMath::Clamp((GetWorld()->GetTimeSeconds()-ChargeStart)/SwingPowerSeconds(),0.,Limit));
}
bool AGolfWalker::CanReadGreen() const {
    return !bHoleSelector && !bShowLeaderboard && bRoundReady && Round.phase==golf::RoundPhase::Playing && ReferenceView<0 && !bFlying
        && ClubIndex==PutterIndex && IsValid(Ball) && Ball->IsOnGreen()
        && !Ball->IsMoving() && !Ball->NeedsRelief() && !Ball->IsHoled();
}
void AGolfWalker::TogglePuttView(){
    if(bHoleSelector)return;
    if(!bCharging && (bPuttView||CanReadGreen()))bPuttView=!bPuttView;
}
void AGolfWalker::TogglePuttRange(){
    if(bHoleSelector)return;
    if(!bCharging && bRoundReady && Round.phase==golf::RoundPhase::Playing
        && ReferenceView<0 && ClubIndex==PutterIndex && IsValid(Ball) && !Ball->IsMoving())
        PuttRange=PuttRange==golf::PuttRange::Touch?golf::PuttRange::Lag:golf::PuttRange::Touch;
}
bool AGolfWalker::PuttMeter(float Charge,double& FlatFeet) const{
    if(!bRoundReady||ClubIndex!=PutterIndex||Charge<0.f)return false;
    FlatFeet=golf::flatPuttFeet(Charge,PuttRange);
    return true;
}
bool AGolfWalker::PuttTargetCharge(double& Charge) const {
    if(!CanReadGreen())return false;
    const FVector Lie=Ball->GetActorLocation();
    const double Feet=golf::targetFlatFeet(FVector::Dist2D(CupPoint,Lie)/30.48,(CupPoint.Z-Lie.Z+100*golf::Radius)/30.48);
    if(Feet>golf::maxFlatPuttFeet(PuttRange))return false;
    Charge=golf::chargeForFlatFeet(Feet,PuttRange);
    return true;
}
void AGolfWalker::DrawPuttingRead(){
    if(!bPuttView||!CanReadGreen()||!IsAtBall()||!Controller){
        GreenReadAt=-1.;
        PuttPreview.Reset();NextPuttPreview=0.;return;
    }
    const FVector Lie=Ball->GetActorLocation();
    const double Now=GetWorld()->GetTimeSeconds();
    // Fix the grid to the ball/cup, so aiming is smooth and does not trace
    // the terrain again. Cache shared intersections, not individual lines.
    if(GreenReadAt<0. || Lie!=GreenReadLie){
        GreenReadAt=Now;
        GreenReadLie=Lie;
        GreenGridLines.Reset();
        GreenGridBeads.Reset();
        FVector Forward=(CupPoint-Lie).GetSafeNormal2D();
        if(Forward.IsNearlyZero())Forward=FVector::ForwardVector;
        const FVector Right(-Forward.Y,Forward.X,0.);
        const auto Grid=golf::GreenGrid::forPutt(FVector::Dist2D(CupPoint,Lie));
        struct FPoint { FVector Position=FVector::ZeroVector, Up=FVector::UpVector; bool bGreen=false; };
        TArray<FPoint> Points;
        Points.SetNum(Grid.size());
        for(int I=Grid.Back;I<=Grid.front;++I)for(int J=Grid.Left;J<=Grid.Right;++J){
            FPoint& Sample=Points[Grid.index(I,J)];
            Sample.bGreen=Ball->SampleGreen(Lie+(Forward*I+Right*J)*Grid.SampleCm,Sample.Position,Sample.Up);
            Sample.Position.Z+=.9;
        }
        for(int I=Grid.Back;I<=Grid.front;++I)for(int J=Grid.Left;J<=Grid.Right;++J){
            const FPoint& A=Points[Grid.index(I,J)];
            if(!A.bGreen)continue;
            const auto Connect=[&](int R,int C,bool bCenter){
                const FPoint& B=Points[Grid.index(R,C)];
                if(B.bGreen)GreenGridLines.Add({A.Position,B.Position,bCenter});
            };
            if(J<Grid.Right && Grid.drawsAcross(I))Connect(I,J+1,false);
            if(I<Grid.front && Grid.drawsForward(J))Connect(I+1,J,J==0);
            // Beads at cell centers move downhill. Require all eight adjacent
            // half-step samples to keep the beads off the fringe and bunkers.
            if(I%2==0 || J%2==0 || I==Grid.front)continue;
            bool bInterior=true;
            for(int D=-1;D<=1;++D)for(int E=-1;E<=1;++E)
                bInterior&=Points[Grid.index(I+D,J+E)].bGreen;
            const double Grade=A.Up.Size2D()/A.Up.Z;
            if(bInterior && Grade>.003){
                const FVector Dir=A.Up.GetSafeNormal2D();
                const FVector Downhill(Dir.X,Dir.Y,-A.Up.Size2D()/A.Up.Z);
                GreenGridBeads.Add({A.Position,Downhill,Grade});
            }
        }
    }
    if(bCharging){
        if(Now>=NextPuttPreview){
            Ball->PreviewPutt(golf::puttSpeed(ShotPower(),PuttRange),Controller->GetControlRotation().Yaw,PuttPreview);
            NextPuttPreview=Now+.20;
        }
        for(int32 I=1;I<PuttPreview.Num();++I)
            DrawDebugLine(GetWorld(),PuttPreview[I-1],PuttPreview[I],FColor(255,220,115),false,0.,0,1.5f);
        if(!PuttPreview.IsEmpty())DrawDebugPoint(GetWorld(),PuttPreview.Last(),9.f,FColor::Yellow,false,0.);
    }else{PuttPreview.Reset();NextPuttPreview=0.;}
}
void AGolfWalker::GreenGridHUD(const TArray<FGreenGridLine>*& Lines,
                              const TArray<FGreenGridBead>*& Beads) const {
    Lines=nullptr;
    Beads=nullptr;
    if(GreenReadAt<0. || !bPuttView || !CanReadGreen() || bFollowing)return;
    Lines=&GreenGridLines;
    Beads=&GreenGridBeads;
}
bool AGolfWalker::PuttAimGuide(FVector& From,FVector& To) const {
    if(!CanReadGreen()||!IsAtBall()||!Controller)return false;
    FVector Normal;
    if(!Ball->LieNormal(Normal)||Normal.Z<.8)return false;
    const FVector Aim=FRotator(0,Controller->GetControlRotation().Yaw,0).Vector()*65.;
    From=Ball->GetActorLocation()+FVector(0,0,2.);
    To=From+Aim-FVector(0,0,FVector::DotProduct(Aim,Normal)/Normal.Z);
    return true;
}
bool AGolfWalker::IsPutterSelected() const { return ClubIndex==PutterIndex; }

bool AGolfWalker::IsAtBall() const {
    return IsValid(Ball) && FVector::DistSquared2D(GetActorLocation(),Ball->GetActorLocation())<=450.*450.
        && FMath::Abs(GetActorLocation().Z-Ball->GetActorLocation().Z)<280.;
}
void AGolfWalker::ToggleSwingMode(){
    if(bHoleSelector)return;
    if(bCharging || (IsValid(Ball)&&Ball->IsMoving()))return;
    bThreeClick=!bThreeClick;
    GolfMessage(bThreeClick?TEXT("Classic circular swing"):TEXT("Hold and release swing"));
}
void AGolfWalker::CancelSwing(){
    bHoleSelector=false;
    bCharging=false;
    bSnapStage=false;
    PuttPreview.Reset();
    NextPuttPreview=0.;
}
bool AGolfWalker::CircularSwing(float& Cursor,float& Locked,bool& Active,bool& Returning) const {
    if(bHoleSelector||bShowLeaderboard||!UsesClassicSwing()||bFollowing||ReferenceView>=0||bFlying||!Controller)return false;
    if(!Holes.IsEmpty()&&(!bRoundReady||Round.phase!=golf::RoundPhase::Playing||!IsAtBall()))return false;
    if(IsValid(Ball)&&(Ball->IsMoving()||Ball->NeedsRelief()||Ball->IsHoled()))return false;
    Active=bCharging;
    const double Elapsed=Active?GetWorld()->GetTimeSeconds()-ChargeStart:0.;
    Cursor=float(golf::swingCursor(Elapsed,SwingPowerSeconds()));
    Locked=Active&&bSnapStage?LockedPower:-1.f;
    Returning=Active&&Elapsed>=golf::SwingLimit*SwingPowerSeconds();
    return true;
}
void AGolfWalker::TickSwing(){
    if(!bCharging)return;
    if(!IsValid(Ball)||Ball->IsMoving()||Ball->NeedsRelief()||Ball->IsHoled()||
        ReferenceView>=0||bFlying||!Controller||(!Holes.IsEmpty()&&!IsAtBall())){
        CancelSwing();return;
    }
    if(!UsesClassicSwing())return;
    const double Elapsed=GetWorld()->GetTimeSeconds()-ChargeStart;
    const double Seconds=SwingPowerSeconds();
    // If the button is held beyond the red zone, lock maximum power.
    if(!bSnapStage&&Elapsed>=golf::SwingLimit*Seconds){
        LockedPower=ClubIndex==PutterIndex?1.f:float(golf::SwingLimit);
        bSnapStage=true;
    }
    if(Elapsed>=golf::swingEnd(Seconds)){
        const float Power=LockedPower;
        CancelSwing();
        HitShot(Power,1.);
    }
}
void AGolfWalker::PressShot(){
    if(bHoleSelector||bShowLeaderboard||ReferenceView>=0||bFlying||bFollowing||!Controller||!EnsureBall()||
        Ball->IsMoving()||Ball->NeedsRelief()||Ball->IsHoled())return;
    if(!Holes.IsEmpty()&&(!bRoundReady||Round.phase!=golf::RoundPhase::Playing))return;
    if(!Holes.IsEmpty()&&!IsAtBall()){GolfMessage(TEXT("Press G to return to your ball."));return;}
    if(bCharging){
        if(!UsesClassicSwing()||!bSnapStage)return;
        const double Elapsed=GetWorld()->GetTimeSeconds()-ChargeStart;
        const double Seconds=SwingPowerSeconds();
        if(Elapsed<golf::SwingLimit*Seconds)return; // no snap during backswing
        const float Power=LockedPower;
        const double Error=golf::snapError(golf::swingCursor(Elapsed,Seconds));
        CancelSwing();
        HitShot(Power,Error);
        return;
    }
    GetCharacterMovement()->StopMovementImmediately();
    bSnapStage=false;
    bCharging=true;
    ChargeStart=GetWorld()->GetTimeSeconds();
    LastStrike.Reset();
}
void AGolfWalker::ReleaseShot(){
    if(!bCharging)return;
    if(UsesClassicSwing()){
        if(!bSnapStage){
            LockedPower=ShotPower();
            bSnapStage=true;
        }
        return;
    }
    const float Power=ShotPower();
    CancelSwing();
    HitShot(Power);
}
void AGolfWalker::HitShot(float Power,double Error){
    if(!Controller||ReferenceView>=0||!EnsureBall())return;
    if(!Holes.IsEmpty()&&(!bRoundReady||Round.phase!=golf::RoundPhase::Playing||bFlying||!IsAtBall()))return;
    const auto& Club=golf::ClubBag[ClubIndex];
    const FVector Lie=Ball->GetActorLocation();
    const bool bPutt=ClubIndex==PutterIndex;
    // Overswing makes the same timing miss more costly.
    if(!bPutt&&Power>1.f)Error=FMath::Clamp(Error*(1.+4.*(Power-1.)),-1.,1.);
    const double Aim=Controller->GetControlRotation().Yaw;
    double Yaw=Aim+golf::strikeYaw(Error,bPutt);
    const double PuttSpeed=bPutt?(bRoundReady?golf::puttSpeed(Power,PuttRange)
        : 4.6*FMath::Max(double(Power),.025))*golf::strikeEfficiency(Error,true):0.;
    const auto Short=ActiveShortStyle();
    golf::Launch Shot;
    if(!bPutt){
        if(Short!=golf::ShortStyle::Full)
            Shot=golf::shortLaunch(golf::shortProfile(Short,Ball->LieSurface()),Power,Yaw);
        else
            Shot=golf::clubLaunch(Club,bRoundReady?Ball->LieSurface():golf::Surface::Tee,
                Power,Error,Aim,FlightWindow);
        Yaw=Shot.yawDeg;
    }
    const auto StrikeKind=Short!=golf::ShortStyle::Full || ClubIndex>=golf::PitchingWedge
        ?golf::StrikeKind::Wedge:ClubIndex<=golf::Hybrid4?golf::StrikeKind::Wood:golf::StrikeKind::Iron;
    const bool bHit=bPutt?Ball->Putt(PuttSpeed,Yaw):Ball->Hit(Shot,Error,StrikeKind);
    if(!bHit){GolfMessage(TEXT("Ball not ready. Wait or take relief with T."));return;}
    LastStrike=FMath::Abs(Error)<.12?TEXT("Clean strike"):Error<0.?TEXT("Early strike / left bias"):TEXT("Late strike / right bias");
    if(!bPutt && Short==golf::ShortStyle::Full)
        LastStrike+=FString::Printf(TEXT("  |  Launch %.0f° / %.0f rpm"),Shot.elevation,Shot.rpm);
    FollowDirection=FRotator(0,Yaw,0).Vector();
    bFollowPutt=bPutt;
    bFollowShort=Short!=golf::ShortStyle::Full;
    if(bFollowEnabled || (bPutt && bPuttView))StartFollowCamera(Yaw,bPutt);
    if(bRoundReady){
        ShotStoppedAt=-1.;
        bLastStrokeWasPutt=bPutt;
        Round.strike();
        BroadcastStrike();
        PriorLie=Lie;
        bHasPriorLie=true;
        bWasMoving=true;
    }else if(bPutt)GolfMessage(FString::Printf(TEXT("Putter | %.1f m/s"),PuttSpeed));
    else GolfMessage(FString::Printf(TEXT("%s | %.0f mph | %.0f° | %.0f rpm"),
        ClubNames[ClubIndex],Shot.mph,Shot.elevation,Shot.rpm));
}
void AGolfWalker::ToggleFollowCamera(){
    if(bHoleSelector)return;
    if(bFollowing && bFollowPutt && !bFollowEnabled){StopFollowCamera();return;}
    bFollowEnabled=!bFollowEnabled;
    if(!bFollowEnabled)StopFollowCamera();
    else if(ReferenceView<0&&IsValid(Ball)&&Ball->IsMoving()&&Controller)
        StartFollowCamera(FollowDirection.Rotation().Yaw,bFollowPutt);
    GolfMessage(bFollowEnabled?TEXT("Ball follow camera ON"):TEXT("Ball follow camera OFF"));
}
void AGolfWalker::StartFollowCamera(double Yaw,bool bPutt){
    auto* PC=Cast<APlayerController>(Controller);
    if(!PC||!IsValid(Ball)||ReferenceView>=0)return;
    if(!IsValid(FollowCamera)){
        FActorSpawnParameters Params;
        Params.Owner=this;
        Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        FollowCamera=GetWorld()->SpawnActor<ACameraActor>(ACameraActor::StaticClass(),
            Ball->GetActorLocation(),FRotator::ZeroRotator,Params);
    }
    if(!IsValid(FollowCamera))return;
    bFollowing=true;
    bFollowPutt=bPutt;
    FollowDirection=FRotator(0,Yaw,0).Vector();
    FollowStoppedAt=-1.;
    TickFollowCamera(0.f);
    if(bFollowing)PC->SetViewTarget(FollowCamera);
}
void AGolfWalker::StopFollowCamera(bool bBlend){
    bFollowing=false;
    FollowStoppedAt=-1.;
    auto* PC=Cast<APlayerController>(Controller);
    if(PC&&IsValid(FollowCamera)&&PC->GetViewTarget()==FollowCamera)
        PC->SetViewTargetWithBlend(this,bBlend?.35f:0.f);
}
void AGolfWalker::TickFollowCamera(float DeltaSeconds){
    if(!bFollowing)return;
    if(!IsValid(Ball)||!IsValid(FollowCamera)||!Controller||ReferenceView>=0){
        StopFollowCamera(false);return;
    }
    const double Now=GetWorld()->GetTimeSeconds();
    if(!Ball->IsMoving()){
        if(FollowStoppedAt<0.)FollowStoppedAt=Now;
        if(Now-FollowStoppedAt>1.35){StopFollowCamera();return;}
    }else FollowStoppedAt=-1.;
    const FVector BallAt=Ball->GetActorLocation();
    const FVector Target=BallAt+FVector(0,0,bFollowPutt?3.:20.);
    const double Back=bFollowPutt?92.:bFollowShort?305.:750.;
    const double Height=bFollowPutt?38.:bFollowShort?125.:290.;
    const FVector Desired=Target-FollowDirection*Back+FVector(0,0,Height);
    FCollisionQueryParams Params(SCENE_QUERY_STAT(GolfFollowCamera),true,this);
    Params.AddIgnoredActor(Ball);
    Params.AddIgnoredActor(FollowCamera);
    FHitResult Hit;
    FVector Position=Desired;
    if(GetWorld()->LineTraceSingleByChannel(Hit,Target,Desired,ECC_Visibility,Params))
        Position=Hit.ImpactPoint+(Target-Hit.ImpactPoint).GetSafeNormal()*15.;
    // Follow the ball's translation directly; smooth the look rotation so
    // rapid terrain/collision adjustments do not whip the view.
    const FVector LookAt=Target+FollowDirection*(bFollowPutt?48.:bFollowShort?85.:0.);
    const FRotator Look=(LookAt-Position).Rotation();
    const FRotator Rotation=DeltaSeconds>0.f
        ? FMath::RInterpTo(FollowCamera->GetActorRotation(),Look,DeltaSeconds,15.f):Look;
    FollowCamera->SetActorLocationAndRotation(Position,Rotation);
    FollowCamera->GetCameraComponent()->SetFieldOfView(bFollowPutt?48.f:bFollowShort?55.f:64.f);
}
void AGolfWalker::Tick(float DeltaSeconds){
    Super::Tick(DeltaSeconds);
    TickSwing();
    TickFollowCamera(DeltaSeconds);
    if(Holes.IsEmpty())return;
    const bool bLow=bPuttView && ClubIndex==PutterIndex && !bFlying;
    const float CurrentZ=float(Camera->GetRelativeLocation().Z);
    Camera->SetRelativeLocation(FVector(0,0,FMath::FInterpTo(CurrentZ,bLow?-23.f:76.f,DeltaSeconds,9.f)));
    Camera->SetFieldOfView(FMath::FInterpTo(Camera->FieldOfView,bLow?67.f:75.f,DeltaSeconds,9.f));
    if(!bRoundReady&&Controller){
        if(!SetUpCurrentHole()){
            GolfMessage(TEXT("Could not set up the back nine. Check course terrain and play data."));
            Holes.Reset();
        }else bRoundReady=true;
    }
    if(!bRoundReady||!IsValid(Ball))return;
    TickFullRoundTurn();
    DrawPuttingRead();
    TickShortPreview();
    // Debug marker only when the runtime pin mesh had to use its stock fallback.
    if(!IsValid(PinVisual) && Round.phase==golf::RoundPhase::Playing && !Ball->IsHoled()
       && FVector::DistSquared(GetActorLocation(),CupPoint)<=2500.*2500.){
        const FVector Axis=FVector::CrossProduct(CupNormal,FVector::ForwardVector).GetSafeNormal();
        DrawDebugCircle(GetWorld(),CupPoint+CupNormal*1.5,5.4,32,FColor::Black,false,0.,0,2.f,
            Axis,FVector::CrossProduct(CupNormal,Axis),false);
    }
    if(bWasMoving&&!Ball->IsMoving()){
        CommentOnRestingShot();
        ShotStoppedAt=GetWorld()->GetTimeSeconds();
        if(!Ball->IsOnGreen()||Ball->NeedsRelief())bPuttView=false;
    }
    if(Ball->IsHoled()){
        if(Round.holeOut()){
            bShowScorecard=true;
            const int Delta=Round.strokes-Round.pars[Round.index];
            const TCHAR* Result=
                Round.strokes==1?TEXT("Hole in one"):Delta<=-3?TEXT("Albatross"):
                Delta==-2?TEXT("Eagle"):Delta==-1?TEXT("Birdie"):Delta==0?TEXT("Par"):
                Delta==1?TEXT("Bogey"):Delta==2?TEXT("Double bogey"):TEXT("Holed");
            GolfMessage(FString::Printf(TEXT("%s  |  %d strokes"),Result,Round.strokes));
            PostFullRoundScore();
            PostSeasonHole();
            if(bSeasonMode && Round.phase==golf::RoundPhase::Finished){
                bShowLeaderboard=true;
                bSeasonEventBoard=!Season.complete();
            }
        }
    }else if(bWasMoving&&!Ball->IsMoving()&&!Ball->NeedsRelief()&&Ball->IsOnGreen()){
        ClubIndex=PutterIndex;
        PuttRange=golf::defaultPuttRange(FVector::Dist2D(CupPoint,Ball->GetActorLocation())/30.48);
    }
    bWasMoving=Ball->IsMoving();
    TickBroadcast();
}
void AGolfWalker::NextClub(){
    if(bHoleSelector)return;
    if(bCharging)return;
    ClubIndex=(ClubIndex+1)%golf::ClubCount;
    if(ClubIndex!=PutterIndex)bPuttView=false;
    if(Holes.IsEmpty())ShowShot();
}
void AGolfWalker::PreviousClub(){
    if(bHoleSelector)return;
    if(bCharging)return;
    ClubIndex=(ClubIndex+golf::ClubCount-1)%golf::ClubCount;
    if(ClubIndex!=PutterIndex)bPuttView=false;
    if(Holes.IsEmpty())ShowShot();
}
void AGolfWalker::ResetBall(){
    if(bHoleSelector||bShowLeaderboard)return;
    CancelSwing();
    if(!Holes.IsEmpty()){
        if(!bRoundReady||!bHasPriorLie||Round.phase!=golf::RoundPhase::Playing
            || !IsValid(Ball)||Ball->IsMoving())return;
        if(Ball->PlaceAt(PriorLie)){
            BroadcastFlow.candidate=golf::BroadcastRead::None;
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
    if(bShowLeaderboard){bSeasonEventBoard=!bSeasonEventBoard;return;}
    if(!Holes.IsEmpty()){bShowScorecard=!bShowScorecard;return;}
    GolfMessage(FString::Printf(TEXT("%s | %s"),ClubNames[ClubIndex],IsValid(Ball)?*Ball->Summary():TEXT("Ball not launched")));
}
void AGolfWalker::GoToBall(){
    if(bHoleSelector)return;
    if(bCharging||!IsValid(Ball)||Ball->IsMoving()||Ball->NeedsRelief()||Ball->IsHoled()||ReferenceView>=0)return;
    StopFollowCamera(false);
    FRotator Aim=GetActorRotation();
    const bool bGreen=bRoundReady && Ball->IsOnGreen() && ClubIndex==PutterIndex;
    if(bRoundReady){
        const FVector Toward=CupPoint-Ball->GetActorLocation();
        if(Toward.SizeSquared2D()>1.)Aim=FRotator(0,Toward.Rotation().Yaw,0);
    }
    const FVector Near=Ball->GetActorLocation()-Aim.Vector()*(bGreen?105.:150.)+FVector(0,0,120);
    GetCharacterMovement()->StopMovementImmediately();
    if(TeleportTo(Near,Aim)){
        bFlying=false;
        bPuttView=bGreen;
        if(Controller) Controller->SetControlRotation(FRotator(bGreen?-27.:0.,Aim.Yaw,0));
        GetCharacterMovement()->SetMovementMode(MOVE_Falling);
    }
}
bool AGolfWalker::RoundTarget(FVector& Target) const {
    if(!bRoundReady||bShowLeaderboard||Round.phase!=golf::RoundPhase::Playing||ReferenceView>=0)return false;
    if(IsValid(PinVisual)){
        // Read the actual cup and flag up close; keep the HUD aid for long shots.
        if(FVector::DistSquared2D(GetActorLocation(),CupPoint)<1800.*1800.)return false;
        Target=CupPoint+FVector(0,0,220.);
    }else Target=CupPoint+FVector(0,0,ClubIndex==PutterIndex?18.:150.);
    return true;
}
const TArray<FVector>* AGolfWalker::RoundFlightTrail() const {
    return bRoundReady && !bShowLeaderboard && IsValid(Ball) && ReferenceView<0 ? &Ball->FlightTrail() : nullptr;
}
double AGolfWalker::RoundTrailOpacity() const {
    return ShotStoppedAt<0. ? 1. : FMath::Clamp(1.-(GetWorld()->GetTimeSeconds()-ShotStoppedAt-2.)/3.,0.,1.);
}
bool AGolfWalker::RoundWind(FVector2D& RelativeMph) const {
    if(!bRoundReady||bShowLeaderboard||Round.phase!=golf::RoundPhase::Playing||!Controller||ReferenceView>=0||ClubIndex==PutterIndex)return false;
    const auto Wind=golf::relativeToAim({CourseWind.X,CourseWind.Y,0},Controller->GetControlRotation().Yaw);
    RelativeMph=FVector2D(Wind.right,-Wind.forward)/.44704;
    return true;
}
bool AGolfWalker::WantsScorebug() const {
    return bRoundReady && Holes.IsValidIndex(static_cast<int32>(Round.index)) &&
        !bShowLeaderboard && !bShowScorecard && !bHoleSelector && ReferenceView<0 &&
        Round.phase==golf::RoundPhase::Playing;
}
bool AGolfWalker::ScorebugHUD(FScorebug& Data) const {
    if(!WantsScorebug())return false;
    const auto& Hole=Holes[static_cast<int32>(Round.index)];
    const auto Score=golf::scoreToPar(Round,bFullRound && FullSession?&FullSession->Card:nullptr);
    Data.Player=ScorebugPlayer;
    Data.HoleName=Hole.Name;
    Data.Hole=Round.hole();
    Data.Par=Hole.Par;
    Data.ToPar=Score.relative;
    Data.Through=Score.holes;
    Data.Lie=Data.Distance=Data.Stroke=TEXT("-");
    if(!IsValid(Ball))return true;
    const bool bMoving=Ball->IsMoving(), bRelief=Ball->NeedsRelief();
    Data.Lie=bRelief?(Ball->IsInWater()?TEXT("Water"):TEXT("Out of bounds")):
        bMoving?TEXT("In motion"):Round.strokes==0?TEXT("Tee"):LieName(Ball->LieSurface());
    Data.Stroke=FString::FromInt(Round.strokes+(bMoving||bRelief?0:1));
    if(!bRelief){
        const double Yards=FVector::Dist2D(CupPoint,Ball->GetActorLocation())/91.44;
        Data.Distance=(ClubIndex==PutterIndex || Ball->IsOnGreen())
            ? FString::Printf(TEXT("%.1f ft"),3.*Yards) : FString::Printf(TEXT("%.0f yd"),Yards);
    }
    return true;
}
void AGolfWalker::RoundHUD(TArray<FString>& Lines,float& Power) const {
    Power=bCharging&&!UsesClassicSwing()?ShotPower():-1.f;
    if(Holes.IsEmpty()){
        Lines.Add(FString::Printf(TEXT("%s | %s"),ClubNames[ClubIndex],bThreeClick?TEXT("Classic circular"):TEXT("Hold / release")));
        if(!IsPutterSelected())
            Lines.Add(FString::Printf(TEXT("%.1f° loft | %s | J: flight"),golf::ClubBag[ClubIndex].loft,FlightName(FlightWindow)));
        Lines.Add(bFollowing?TEXT("Ball camera | B: return"):bCharging?(bSnapStage?TEXT("Click at 6 o\u2019clock to strike"):TEXT("Release at desired power")):TEXT("Hold to start | Q/E: club"));
        Lines.Add(FString::Printf(TEXT("M: swing mode | B: follow %s"),bFollowEnabled?TEXT("ON"):TEXT("OFF")));
        if(!LastStrike.IsEmpty()&&!bCharging)Lines.Add(LastStrike);
        return;
    }
    const bool bPebble=IsPebbleNine(GetWorld()->GetMapName());
    if(!bRoundReady){Lines.Add(bPebble?TEXT("Loading Pebble Beach…"):TEXT("Loading Augusta…"));return;}
    if(bShowLeaderboard){
        Power=-1.f;
        AddSeasonLeaderboard(Lines);
        return;
    }
    if(bHoleSelector){
        Power=-1.f;
        Lines.Add(FString::Printf(TEXT("SELECT HOLE  |  %s %s NINE"),
            bPebble?TEXT("PEBBLE BEACH"):TEXT("AUGUSTA"),Round.firstHole==1?TEXT("FRONT"):TEXT("BACK")));
        Lines.Add(TEXT("Left / Right: choose  |  Enter: play  |  H: cancel"));
        for(int32 I=0;I<Holes.Num();++I){
            const int32 Number=Round.firstHole+I;
            const FString Score=Round.scores[I]?FString::Printf(TEXT("  |  %d strokes"),Round.scores[I]):TEXT("");
            Lines.Add(FString::Printf(TEXT("%s %d  |  %s  |  Par %d%s"),
                Number==SelectedHole?TEXT(">>"):TEXT("  "),Number,*Holes[I].Name,Holes[I].Par,*Score));
        }
        Lines.Add(TEXT("Selected hole restarts; other completed scores stay."));
        return;
    }
    const auto& Hole=Holes[static_cast<int32>(Round.index)];
    if(ReferenceView>=0){
        Lines.Add(ReferenceViewTitle);
        Lines.Add(TEXT("V: next view / return to play"));
        return;
    }
    if(bSeasonMode){
        const auto& Event=golf::SeasonEvents[SeasonEvent];
        Lines.Add(FString::Printf(TEXT("EVENT %d / %d  |  %s"),
            int32(SeasonEvent+1),int32(golf::SeasonEvents.size()),UTF8_TO_TCHAR(Event.name)));
        if(Round.phase==golf::RoundPhase::Playing && !bCharging)
            Lines.Add(UTF8_TO_TCHAR(Event.conditions));
    }
    const bool bScorebug=WantsScorebug();
    switch(Round.phase) {
    case golf::RoundPhase::Playing:
        if(!bScorebug)Lines.Add(FString::Printf(TEXT("HOLE %d  |  %s  |  PAR %d  |  %s"),Round.hole(),*Hole.Name,Hole.Par,
            bSundayPin?TEXT("Sunday pins"):TEXT("Practice pins")));
        if(IsValid(Ball)){
            const double Yards=FVector::Dist2D(CupPoint,Ball->GetActorLocation())/91.44;
            const bool bPutting=ClubIndex==PutterIndex;
            const auto Short=ActiveShortStyle();
            const bool bShort=Short!=golf::ShortStyle::Full;
            if(bPutting){
                if(bScorebug)Lines.Add(TEXT("Putter"));
                else Lines.Add(FString::Printf(TEXT("Putter  /  %.1f ft to cup  /  Stroke %d"),3.*Yards,Round.strokes+(Ball->IsMoving()?0:1)));
                if(!Ball->NeedsRelief()&&!Ball->IsMoving()){
                    Lines.Add(FString::Printf(TEXT("%s (%d ft flat)  /  X: pace  /  C: view"),
                        PuttRange==golf::PuttRange::Touch?TEXT("Touch"):TEXT("Lag"),
                        int32(golf::maxFlatPuttFeet(PuttRange))));
                    Lines.Add(FString::Printf(TEXT("Cup elevation: %+.1f in | %s"),(CupPoint.Z-Ball->GetActorLocation().Z+100*golf::Radius)/2.54,bPuttView?TEXT("Dots flow downhill | gold: putt preview"):TEXT("C: grid and putt camera")));
                }
            }else if(bShort){
                const auto Profile=golf::shortProfile(Short,Ball->LieSurface());
                const FString Shot=FString(ShortName(Short))+
                    (ShortChoice==golf::ShortChoice::Auto?TEXT(" (auto)"):TEXT(""));
                Lines.Add(bScorebug?Shot:FString::Printf(TEXT("%s   /   %.1f yd to pin"),*Shot,Yards));
                Lines.Add(FString::Printf(TEXT("Carry %.1f-%.0f yd | Z: shot type"),Profile.minYards,Profile.maxYards));
                if(ShortPreviewHUD())Lines.Add(TEXT("White: first contact | Gold: projected finish"));
            }else {
                Lines.Add(FString::Printf(TEXT("%s  |  %g° loft  |  %s  (J)"),ClubNames[ClubIndex],
                    golf::ClubBag[ClubIndex].loft,FlightName(FlightWindow)));
                if(!bScorebug)Lines.Add(FString::Printf(TEXT("%.1f yd to pin   /   %d strokes"),Yards,Round.strokes));
            }
            if(!Ball->NeedsRelief()&&!Ball->IsMoving()){
                FVector Normal;
                if(ClubIndex==PutterIndex && Controller && Ball->LieNormal(Normal)){
                    const auto Grade=golf::gradePercent({Normal.X,Normal.Y,Normal.Z},Controller->GetControlRotation().Yaw);
                    Lines.Add(FString::Printf(TEXT("Slope: %+.1f%% ahead   %+.1f%% to the right"),Grade.forward,Grade.right));
                    if(!bScorebug)Lines.Add(FString::Printf(TEXT("Lie: %s"),LieName(Ball->LieSurface())));
                }else if(!bScorebug)Lines.Add(FString::Printf(TEXT("Lie: %s"),LieName(Ball->LieSurface())));
            }
            if(Ball->HasShotData()&&!Ball->IsMoving()&&!(bPutting && bPuttView)){
                double Carry, Total;
                const bool bHasCarry=Ball->GetDistances(Carry,Total);
                if(bLastStrokeWasPutt)Lines.Add(FString::Printf(TEXT("Last putt finished %.1f ft from its start"),3.*Total));
                else if(bHasCarry && Carry>.1)
                    Lines.Add(FString::Printf(TEXT("Last shot: %.1f yd carry   /   %.1f yd total"),Carry,Total));
                else Lines.Add(FString::Printf(TEXT("Last shot: %.1f yd total"),Total));
            }
            if(Ball->NeedsRelief())
                Lines.Add(Ball->IsInWater()?TEXT("Water. Press T to rehit (+1 penalty)."):TEXT("Out of bounds. Press T to rehit (+1 penalty)."));
            else if(Ball->IsMoving())Lines.Add(bFollowing?TEXT("Ball camera | B: return"):TEXT("Ball in motion"));
            else if(ReferenceView>=0)Lines.Add(TEXT("V: cycle overview cameras"));
            else if(!IsAtBall())Lines.Add(TEXT("G: walk up to your ball"));
            else if(bShort)Lines.Add(bCharging?TEXT("Release to strike | Right click: cancel"):TEXT("Hold for carry, release to strike | Q/E: club"));
            else if(bCharging)Lines.Add(bThreeClick?(bSnapStage?TEXT("Click at 6 o\u2019clock to strike"):TEXT("Release to lock power")):TEXT("Release to strike"));
            else Lines.Add(bThreeClick?TEXT("Hold to start swing  /  Q/E: club  /  G: ball"):TEXT("Hold click for power  /  Q/E: club  /  G: ball"));
            if(!bShort && !bPutting && Yards<45. && IsAtBall() && !Ball->IsMoving() && !Ball->NeedsRelief())
                Lines.Add(TEXT("Z: short-shot options"));
            if(!bFollowing && !bShort)Lines.Add(FString::Printf(TEXT("M: %s | B: follow %s"),bThreeClick?TEXT("classic circular"):TEXT("hold/release"),
                bFollowEnabled?TEXT("ON"):bPuttView && bLastStrokeWasPutt && Ball->IsMoving()?TEXT("OFF"):
                bPuttView?TEXT("PUTTS"):TEXT("OFF")));
            if(!LastStrike.IsEmpty()&&!bCharging)Lines.Add(LastStrike);
        }
        break;
    case golf::RoundPhase::Holed:
        Lines.Add(FString::Printf(TEXT("HOLE %d  |  %d strokes"),Round.hole(),Round.strokes));
        Lines.Add(TEXT("Enter: next tee"));
        break;
    case golf::RoundPhase::Finished:
        if(bFullRound && Round.firstHole==10)Lines.Add(TEXT("18 HOLES COMPLETE"));
        else Lines.Add(FString::Printf(TEXT("%s NINE COMPLETE  |  %d strokes  |  %+d to par"),Round.firstHole==1?TEXT("FRONT"):TEXT("BACK"),Round.total(),Round.total()-Round.totalPar()));
        if(bFullRound)Lines.Add(FullRoundFinishPrompt());
        else Lines.Add(!bSeasonMode?TEXT("Enter: new round"):
            Season.complete()?TEXT("Enter: start a new season"):TEXT("Enter: next event"));
        break;
    }
    if((bShowScorecard||Round.phase!=golf::RoundPhase::Playing) && bFullRound){
        AddFullRoundCard(Lines);
    }else if(bShowScorecard||Round.phase!=golf::RoundPhase::Playing){
        Lines.Add(TEXT("Hole     Par     Strokes"));
        for(std::size_t idx=0;idx<golf::Round::Count;++idx){
            const FString Value=Round.scores[idx]?FString::FromInt(Round.scores[idx]):TEXT("–");
            Lines.Add(FString::Printf(TEXT(" %2d        %d         %s"),Round.firstHole+int(idx),Round.pars[idx],*Value));
        }
        Lines.Add(FString::Printf(TEXT("Completed: %d strokes / %+d to par"),Round.total(),Round.total()-Round.completedPar()));
    }else Lines.Add(TEXT("Tab: scorecard"));
    if(bSeasonMode){
        if(bSeasonScoreError)Lines.Add(TEXT("Could not post score. Relaunch to resume."));
        else if(bSeasonUnsaved)Lines.Add(TEXT("Not saved. Enter to retry."));
        Lines.Add(TEXT("L: season leaderboard"));
    }else if(!bFullRound)Lines.Add(TEXT("H: select any hole"));
}
