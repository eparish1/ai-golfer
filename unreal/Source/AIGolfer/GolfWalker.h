#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GolfRound.h"
#include "GolfBroadcast.h"
#include "HAL/PlatformProcess.h"
#include "GolfPutting.h"
#include "GolfSwing.h"
#include "GolfClubs.h"
#include "GolfShortGame.h"
#include "GolfBall.h"
#include "GolfSeason.h"
#include <optional>
#include "GolfWalker.generated.h"

class UCameraComponent;
class UAudioComponent;
class IHttpRequest;

class AStaticMeshActor;
class AGolfPinVisual;
class AGolfTeeMarkers;
class ACameraActor;
class UGolfRoundSession;

UCLASS()
class AIGOLFER_API AGolfWalker : public ACharacter
{
    GENERATED_BODY()
public:
    AGolfWalker();
    virtual void Tick(float DeltaSeconds) override;
    struct FScorebug {
        FString Player, HoleName, Lie, Distance, Stroke;
        int32 Hole=0, Par=0, ToPar=0, Through=0;
    };
    bool ScorebugHUD(FScorebug& Data) const;
    void RoundHUD(TArray<FString>& Lines, float& Power) const;
    void AddBroadcastCaption(TArray<FString>& Lines) const;
    struct FGreenGridLine { FVector A, B; bool bCenter; };
    struct FGreenGridBead { FVector Point, Downhill; double Grade; };
    void GreenGridHUD(const TArray<FGreenGridLine>*& Lines,const TArray<FGreenGridBead>*& Beads) const;
    bool RoundTarget(FVector& Target) const;
    const TArray<FVector>* RoundFlightTrail() const;
    double RoundTrailOpacity() const;
    bool RoundWind(FVector2D& RelativeMph) const;
    bool PuttAimGuide(FVector& From,FVector& To) const;
    bool ShortCarryMeter(float Charge,double& Yards) const;
    const FGolfShortPreview* ShortPreviewHUD() const;
    bool PuttMeter(float Charge,double& FlatFeet) const;
    bool PuttTargetCharge(double& Charge) const;
    bool CircularSwing(float& Cursor,float& Locked,bool& Active,bool& Returning) const;
    bool IsFollowingBall() const { return bFollowing; }
    virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UCameraComponent> Camera;
    void Forward(float Value);
    void Right(float Value);
    void LookYaw(float Value);
    void LookPitch(float Value);
    void Sprint();
    void StopSprint();
    void ToggleFly();
    void Vertical(float Value);
    void ResetToTee();
    void CaptureScreenshot();
    void CycleReferenceView();
    void PressShot();
    void ReleaseShot();
    void HitShot(float Power,double Error=0.);
    void ToggleSwingMode();
    void CancelSwing();
    void TickSwing();
    void CycleShortChoice();
    void TickShortPreview();
    golf::ShortStyle ActiveShortStyle() const;
    bool UsesClassicSwing() const;
    golf::ShortChoice ShortChoice=golf::ShortChoice::Auto;
    // Plain endpoint/cache fields stay independent of the reflected actor.
    FGolfShortPreview ShortPreview;
    FVector ShortPreviewLie=FVector::ZeroVector;
    golf::ShortStyle PreviewStyle=golf::ShortStyle::Full;
    double PreviewYaw=0., PreviewCharge=0., NextShortPreview=0.;
    bool bThreeClick=true;
    bool bSnapStage=false;
    float LockedPower=0.f;
    double SwingPowerSeconds() const;
    FString LastStrike;
    void ToggleFollowCamera();
    void StartFollowCamera(double Yaw,bool bPutt);
    void StopFollowCamera(bool bBlend=true);
    void TickFollowCamera(float DeltaSeconds);
    bool bFollowEnabled=false;
    bool bFollowing=false;
    bool bFollowPutt=false;
    bool bFollowShort=false;
    FVector FollowDirection=FVector::ForwardVector;
    double FollowStoppedAt=-1.;
    UPROPERTY()
    TObjectPtr<ACameraActor> FollowCamera;
    void TogglePuttView();
    void TogglePuttRange();
    bool CanReadGreen() const;
    void DrawPuttingRead();
    TArray<FGreenGridLine> GreenGridLines;
    TArray<FGreenGridBead> GreenGridBeads;
    FVector GreenReadLie=FVector::ZeroVector;
    double GreenReadAt=-1.;
    TArray<FVector> PuttPreview;
    double NextPuttPreview=0.;
    bool bPuttView=false;
    bool bLastStrokeWasPutt=false;
    golf::PuttRange PuttRange=golf::PuttRange::Touch;
    void SetupBroadcast();
    void ClearBroadcast();
    void CommentOnRestingShot();
    void TickBroadcast();
    void BroadcastStrike();
    void PlayBroadcastResult(golf::BroadcastResult Result);
    void PlayBroadcastCue(const char* Event,int Hole,FString Fallback,bool RemoteAllowed,
                          std::optional<golf::BroadcastResult> Result=std::nullopt,int32 FeetToCup=-1);
    golf::BroadcastFlow BroadcastFlow;
    std::optional<golf::BroadcastResult> BroadcastRemoteResult;
    void WelcomeBroadcast();
    golf::BroadcastVoiceRoute ShowBroadcast(FString Line,bool FromPlan=false,bool Generated=false,
                                           bool AddressPlayer=false);
    bool TrySpeakBroadcast(const FString& Line);
    bool PlayRecordedBroadcast(const FString& Text);
    bool PlayBroadcastPCM(const TArray<uint8>& PCM);
    void FetchBroadcastVoice(const FString& VoiceId,uint64 Serial);
    UPROPERTY(Transient)
    TObjectPtr<UAudioComponent> BroadcastAudio;
    FString BroadcastCaption, BroadcastURL, BroadcastToken;
    double LastRemoteBroadcastAt=-1000., BroadcastUntil=0., BroadcastSpeechUntil=0.;
    uint64 BroadcastSerial=0;
    bool bBroadcastMuted=false, bBroadcastSpoken=false, bBroadcastWelcomed=false;
    bool bBroadcastAddressCue=false;
    bool bBroadcastPlanSelected=false, bBroadcastCaptionFromPlan=false, bBroadcastAll=false;
    TSharedPtr<IHttpRequest,ESPMode::ThreadSafe> BroadcastPending;
#if PLATFORM_MAC
    FProcHandle BroadcastVoice;
    FString BroadcastVoicePath;
    bool bBroadcastDeferSystemVoice=false;
#endif
    bool LoadSeason();
    bool SaveSeason(const golf::Season& Card);
    void PostSeasonHole();
    void ToggleLeaderboard();
    void AddSeasonLeaderboard(TArray<FString>& Lines) const;
    golf::Season Season;
    std::size_t SeasonEvent=0;
    bool bSeasonEventBoard=false;
    bool bSeasonMode=false, bShowLeaderboard=false, bSeasonUnsaved=false, bSeasonScoreError=false;
    UPROPERTY(Transient)
    TObjectPtr<UGolfRoundSession> FullSession;
    bool bFullRound=false, bFullRoundScoreError=false;
    double AutoTurnAt=-1.,TravelStartedAt=-1.;
    bool LoadFullRoundNine(const std::array<int,golf::Round::Count>& Pars,int First);
    void PostFullRoundScore();
    void TickFullRoundTurn();
    void TravelFullRound();
    void AddFullRoundCard(TArray<FString>& Lines) const;
    FString FullRoundFinishPrompt() const;
    void AdvanceRound();
    void ToggleHoleSelector();
    void PreviousHoleChoice();
    void NextHoleChoice();
    bool bHoleSelector=false;
    int32 SelectedHole=10;
    bool LoadNine();
    bool SetUpCurrentHole();
    float ShotPower() const;
    bool IsAtBall() const;
    bool IsPutterSelected() const;
    FVector CourseWind=FVector(2.8,-1.5,0);
    double ShotStoppedAt=-1.;
    struct FHole {
        FString Name;
        int32 Par=0;
        FVector Tee, Green, SundayOffset=FVector::ZeroVector;
        double Yaw=0;
    };
    TArray<FHole> Holes;
    golf::Round Round;
    FVector CupPoint=FVector::ZeroVector, PriorLie=FVector::ZeroVector;
    FVector CupNormal=FVector::UpVector;
    FString ScorebugPlayer=TEXT("Player");
    bool WantsScorebug() const;
    bool bSundayPin=false;
    bool bHasPriorLie=false, bRoundReady=false, bShowScorecard=false, bCharging=false;
    bool bWasMoving=false;
    double ChargeStart=0;
    UPROPERTY()
    TObjectPtr<AStaticMeshActor> FlagPole;
    UPROPERTY()
    TObjectPtr<AStaticMeshActor> PinFlag;
    UPROPERTY()
    TObjectPtr<AGolfPinVisual> PinVisual;
    void PlaceFlag();
    UPROPERTY()
    TObjectPtr<AGolfTeeMarkers> TeeMarkers;
    void PlaceTeeMarkers();
    void NextClub();
    void PreviousClub();
    void ResetBall();
    void ShowShot();
    void GoToBall();
    int32 ClubIndex=golf::Iron7;
    golf::FlightWindow FlightWindow=golf::FlightWindow::Stock;
    void CycleFlightWindow();
    UPROPERTY()
    TObjectPtr<AGolfBall> Ball;
    bool EnsureBall();
    int32 ReferenceView = -1;
    FString ReferenceViewTitle;
    FVector TeeLocation;
    FRotator TeeRotation;
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    bool bFlying = false;
};
