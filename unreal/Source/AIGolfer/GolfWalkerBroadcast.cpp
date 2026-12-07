#include "GolfWalker.h"
#include "GolfCoursePaths.h"
#include "GolfBall.h"
#include "Engine/World.h"
#include "Dom/JsonObject.h"
#include "Components/AudioComponent.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Sound/SoundWaveProcedural.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace {
int32 MeasuredFeet(double Feet)
{
    return FMath::IsFinite(Feet) && Feet >= 0. && Feet <= 3000.
        ? FMath::RoundToInt(Feet) : -1;
}

const TCHAR* LocalLine(golf::BroadcastBeat Beat,int Hole,int Stroke)
{
    const bool Alt=(Hole+Stroke)%2==0;
    const bool Feature=(2*Hole+Stroke)%3==0;
    using BeatType=golf::BroadcastBeat;
    switch(Beat){
    case BeatType::Fairway:return Feature?TEXT("In the fairway, and that keeps the options open."):((Alt||Stroke>1)?TEXT("It settles in the short grass."):TEXT("The drive finds the fairway."));
    case BeatType::Green:return Alt?TEXT("Safely onto the green."):TEXT("On the putting surface.");
    case BeatType::Water:return Alt?TEXT("And the ball finds the water."):TEXT("That one finishes in the water.");
    case BeatType::Out:return TEXT("That has crossed out of bounds.");
    case BeatType::Sand:return Feature?TEXT("It catches the sand. A different job from there."):Alt?TEXT("It settles in the sand."):TEXT("That finishes in the bunker.");
    case BeatType::Tight:return Alt?TEXT("A lovely approach. Very little left."):TEXT("That will leave a short putt.");
    case BeatType::LongPutt:return Alt?TEXT("From long range. And it drops."):TEXT("A long putt. All the way in.");
    case BeatType::Ace:return TEXT("A hole in one.");
    case BeatType::Eagle:return TEXT("A fine hole. Well under par.");
    case BeatType::Birdie:return Alt?TEXT("And that is a birdie."):TEXT("Birdie goes on the card.");
    case BeatType::Par:return Alt?TEXT("And that is a par."):TEXT("Par goes on the card.");
    case BeatType::Bogey:return TEXT("That will go down as a bogey.");
    case BeatType::Double:return TEXT("A costly hole on the card.");
    case BeatType::PuttClose:return Alt?TEXT("It stays out, but only a little left."):TEXT("Just a short one left now.");
    case BeatType::PuttLeft:return Feature?TEXT("It stays out. There is too much left to call that a tap in."):Alt?TEXT("That stays out. There is another putt left."):TEXT("And that leaves more work on the green.");
    case BeatType::PuttOffGreen:return TEXT("Not on the putting surface this time.");
    case BeatType::Rough:return Feature?TEXT("In the rough. The lie matters as much as the number now."):Alt?TEXT("It will be played from the rough."):TEXT("That settles in the longer grass.");
    case BeatType::Woodland:return Feature?TEXT("In the trees. Getting back in position is the first question."):TEXT("That finishes among the trees.");
    case BeatType::Path:return TEXT("The ball comes to rest on the path.");
    case BeatType::Settled:return TEXT("The ball comes to rest there.");
    default:return TEXT("");
    }
}

const TCHAR* LocalRead(golf::BroadcastRead Read,int Hole,int Stroke)
{
    const bool Different=(Hole+2*Stroke)%3!=0;
    using T=golf::BroadcastRead;
    switch(Read){
    case T::TeeLong:return TEXT("From the tee, position comes first.");
    case T::TeeParThree:return TEXT("A par three. It all starts with the tee shot.");
    case T::FairwayApproach:return Different?TEXT("Good lie for the approach. Now where do you want that first bounce?"):TEXT("Now an approach from the short grass.");
    case T::FarFairway:return TEXT("A fairway lie, with some distance still to cover.");
    case T::Sand:return Different?TEXT("From the sand. First question is what the lip will let you do."):TEXT("From the bunker now. A different kind of shot.");
    case T::Recovery:return TEXT("A little more to think about from this lie.");
    case T::Chip:return Different?TEXT("This is about the landing spot. The roll can do most of the work."):TEXT("A chip coming up. A little carry, then some run.");
    case T::Pitch:return TEXT("A pitch here. The landing spot will matter.");
    case T::PuttTap:return TEXT("A short putt left. Still has to finish it.");
    case T::PuttLag:return Different?TEXT("From out here, the next putt is part of the read."):TEXT("A good way from the cup now. This is about pace.");
    case T::PuttUphill:return TEXT("The cup is sitting above the ball here.");
    case T::PuttDownhill:return Different?TEXT("The cup is lower. Let the slope do some of the work."):TEXT("The cup sits below the ball. A lighter touch here.");
    case T::PuttMiddle:return TEXT("Taking a moment to read this putt.");
    default:return TEXT("");
    }
}

// Grounded in the course layout, never the current shot or today's pin.
const TCHAR* CourseColor(int Hole)
{
    switch (Hole) {
    case 1:return TEXT("At Tea Olive, the right bunker makes the angle worth more than a few yards.");
    case 2:return TEXT("Pink Dogwood gives you a downhill drive, then makes you earn the approach.");
    case 3:return TEXT("Short hole, shallow green. A comfortable wedge yardage can beat another ten yards.");
    case 4:return TEXT("The bunkers make the safe miss as important as the carry.");
    case 5:return TEXT("The uphill tee shot tempts you to bite off more than those bunkers allow.");
    case 6:return TEXT("From up here, finding the right tier matters more than just finding green.");
    case 7:return TEXT("The pines squeeze the drive, and the elevated green asks for a clean lie.");
    case 8:return TEXT("The mounds at Yellow Jasmine can make a short recovery feel like a long one.");
    case 9:return TEXT("Downhill then uphill, with a green that rewards the right tier.");
    case 10:return TEXT("This used to be the opening hole. Today it starts the back nine.");
    case 11:return TEXT("The pond makes the safe side of that green look a little wider.");
    case 12:return TEXT("Clear the creek, then find enough green to stop it. That's Golden Bell.");
    case 13:return TEXT("Azalea offers eagle, but the creek gets a vote on that second shot.");
    case 14:return TEXT("No bunkers here. Chinese Fir lets the contours do the defending.");
    case 15:return TEXT("At Firethorn, the pond makes laying up a decision, not a concession.");
    case 16:return TEXT("At Redbud, the green can send a good landing toward the pond.");
    case 17:return TEXT("The approach climbs uphill, but the back of the green falls away.");
    case 18:return TEXT("Holly finishes uphill, and the left bunkers make position matter right to the end.");
    default:return TEXT("");
    }
}

const TCHAR* ApproachColor(golf::BroadcastRead Read)
{
    using T=golf::BroadcastRead;
    switch(Read){
    case T::Sand:return TEXT("Pick the landing spot first. The lip gets the final word on launch.");
    case T::Recovery:return TEXT("Back in position may be the best way to buy the next shot.");
    case T::Chip:case T::Pitch:return TEXT("Pick the first bounce. The rest of the shot happens on the ground.");
    default:return TEXT("A number to the pin is useful. A number to the trouble is better.");
    }
}

constexpr int32 MaxSpokenChars=1200;

bool SafeLine(const FString& Line)
{
    if(Line.IsEmpty() || Line.Len()>MaxSpokenChars || !FChar::IsAlnum(Line[0]))return false;
    for(TCHAR C:Line){
        if((C>='a'&&C<='z')||(C>='A'&&C<='Z')||(C>='0'&&C<='9')||C==' '||C=='.'||C==','||C=='\''||C=='?'||C=='-')continue;
        return false;
    }
    return true;
}
FString LocalAddress(const FString& Line)
{
    FString Name=FPlatformMisc::GetEnvironmentVariable(TEXT("AIGOLFER_PLAYER_NAME")).TrimStartAndEnd();
    if(Name.Len()<1 || Name.Len()>24 || Name.Equals(TEXT("Player"),ESearchCase::IgnoreCase))return Line;
    const auto Letter=[](TCHAR Ch){return (Ch>='a' && Ch<='z') || (Ch>='A' && Ch<='Z');};
    if(!Letter(Name[0]))return Line;
    for(TCHAR Ch:Name)if(!Letter(Ch) && Ch!=' ' && Ch!='-' && Ch!='\'')return Line;
    if(Line.Len()+Name.Len()+2>MaxSpokenChars)return Line;
    return Name+TEXT(", ")+Line.Left(1).ToLower()+Line.Mid(1);
}

}

void AGolfWalker::SetupBroadcast()
{
    // Existing voice lines and prompt cards describe Augusta.
    bBroadcastMuted=IsPebbleNine(GetWorld()->GetMapName()) ||
        FParse::Param(FCommandLine::Get(),TEXT("NoGolfCommentary"));
    bBroadcastSpoken=!bBroadcastMuted && !IsRunningDedicatedServer() &&
                     !FParse::Param(FCommandLine::Get(),TEXT("nosound")) &&
                     !FParse::Param(FCommandLine::Get(),TEXT("NoGolfCommentaryAudio"));
#if PLATFORM_MAC
    BroadcastVoicePath=FPlatformMisc::GetEnvironmentVariable(TEXT("AIGOLFER_NARRATOR_PATH"));
    bBroadcastDeferSystemVoice=FPlatformMisc::GetEnvironmentVariable(TEXT("AIGOLFER_NARRATOR_DEFER"))==TEXT("1");
#endif
    // Only a per-launch loopback secret reaches the game, never the API key.
    const FString Port=FPlatformMisc::GetEnvironmentVariable(TEXT("AIGOLFER_COMMENTARY_PORT"));
    FString Token=FPlatformMisc::GetEnvironmentVariable(TEXT("AIGOLFER_COMMENTARY_TOKEN"));
    if(!bBroadcastMuted && FParse::Param(FCommandLine::Get(),TEXT("GolfCommentaryAI")) &&
       Port.Len()<=5 && Port.IsNumeric() && FCString::Atoi(*Port)>0 &&
       FCString::Atoi(*Port)<=65535 && Token.Len()==48){
        for(TCHAR C:Port)if(C<'0'||C>'9')return;
        for(TCHAR C:Token)if(!((C>='0'&&C<='9')||(C>='a'&&C<='f')))return;
        BroadcastURL=TEXT("http://127.0.0.1:")+Port;
        BroadcastToken=MoveTemp(Token);
        bBroadcastPlanSelected=FPlatformMisc::GetEnvironmentVariable(TEXT("AIGOLFER_COMMENTARY_SOURCE"))==TEXT("chatgpt");
        bBroadcastAll=FPlatformMisc::GetEnvironmentVariable(TEXT("AIGOLFER_COMMENTARY_DENSITY"))==TEXT("all");
    }
}

void AGolfWalker::WelcomeBroadcast()
{
    if(bBroadcastMuted || bBroadcastWelcomed)return;
    bBroadcastWelcomed=true;
    const bool Turn=bFullRound && Round.hole()==10;
    PlayBroadcastCue(Turn?"turn":"welcome",Round.hole(),Turn
        ? TEXT("The front nine is in the books. On to the tenth.")
        : TEXT("Welcome to Augusta. We are just about ready on the tee."),bBroadcastAll);
}

void AGolfWalker::ClearBroadcast()
{
    ++BroadcastSerial;
    BroadcastRemoteResult.reset();
    if(BroadcastPending){
        BroadcastPending->OnProcessRequestComplete().Unbind();
        BroadcastPending->CancelRequest();
        BroadcastPending.Reset();
    }
    BroadcastCaption.Reset();
    bBroadcastAddressCue=false;
    BroadcastSpeechUntil=0.;
    if(IsValid(BroadcastAudio))BroadcastAudio->Stop();
    BroadcastAudio=nullptr;
#if PLATFORM_MAC
    if(BroadcastVoice.IsValid()){
        if(FPlatformProcess::IsProcRunning(BroadcastVoice))FPlatformProcess::TerminateProc(BroadcastVoice);
        FPlatformProcess::CloseProc(BroadcastVoice);
        BroadcastVoice=FProcHandle();
    }
#endif
}

bool AGolfWalker::PlayRecordedBroadcast(const FString& Text)
{
    const uint32 Key=golf::recordingKey(TCHAR_TO_UTF8(*Text));
    const FString Path=FPaths::ProjectContentDir()/TEXT("GolfAnnouncer")/FString::Printf(TEXT("%08x.pcm"),Key);
    constexpr int32 MaxBytes=192000;
    const int64 Size=IFileManager::Get().FileSize(*Path);
    TArray<uint8> PCM;
    if(Size<8000 || Size>MaxBytes || Size%2!=0 ||
       !FFileHelper::LoadFileToArray(PCM,*Path) || PCM.Num()!=Size)return false;
    return PlayBroadcastPCM(PCM);
}

bool AGolfWalker::PlayBroadcastPCM(const TArray<uint8>& PCM)
{
    constexpr int32 Rate=16000, MaxBytes=Rate*2*30;
    const int32 Size=PCM.Num();
    if(!bBroadcastSpoken || Size<8000 || Size>MaxBytes || Size%2!=0)return false;
    auto* Wave=NewObject<USoundWaveProcedural>(this);
    Wave->SetSampleRate(Rate);
    Wave->NumChannels=1;
    Wave->Duration=float(Size)/(Rate*2);
    Wave->bLooping=false;
    Wave->QueueAudio(PCM.GetData(),PCM.Num());
    BroadcastAudio=UGameplayStatics::SpawnSound2D(this,Wave,.68f);
    if(!IsValid(BroadcastAudio))return false;
    BroadcastAudio->StopDelayed(Wave->Duration+.15f);
    const double Now=FPlatformTime::Seconds();
    BroadcastSpeechUntil=Now+Wave->Duration+.32;
    BroadcastUntil=Now+FMath::Max(5.f,Wave->Duration+.25f);
    return true;
}

bool AGolfWalker::TrySpeakBroadcast(const FString& Line)
{
#if PLATFORM_MAC
    if(!bBroadcastSpoken || !SafeLine(Line) || BroadcastVoicePath.IsEmpty() || BroadcastVoice.IsValid())
        return false;
    const FString Args=TEXT("speak \"")+Line+TEXT("\"");
    BroadcastVoice=FPlatformProcess::CreateProc(*BroadcastVoicePath,*Args,
        false,true,true,nullptr,0,nullptr,nullptr);
    if(BroadcastVoice.IsValid()){
        // A neural GET may finish near caption expiry. Give fallback speech
        // a full display interval from when it actually starts.
        BroadcastUntil=FMath::Max(BroadcastUntil,FPlatformTime::Seconds()+5.);
        return true;
    }
#else
    (void)Line;
#endif
    return false;
}

golf::BroadcastVoiceRoute AGolfWalker::ShowBroadcast(FString Line,bool FromPlan,bool Generated,bool AddressPlayer)
{
    using Route=golf::BroadcastVoiceRoute;
    if(!SafeLine(Line))return Route::Silent;
    FString Caption=AddressPlayer?LocalAddress(Line):Line;
    bool LiveStarted=false;
#if PLATFORM_MAC
    if((Generated && !bBroadcastDeferSystemVoice) || (!Generated && Caption!=Line))
        LiveStarted=TrySpeakBroadcast(Caption);
#endif
    const auto RouteTaken=golf::broadcastVoiceRoute(bBroadcastSpoken,Generated,LiveStarted);
    // The personalized caption is valid for live speech or captions-only.
    // A stock recording is keyed to the original, unpersonalized line.
    BroadcastCaption=RouteTaken==Route::LocalRecording?Line:MoveTemp(Caption);
    bBroadcastCaptionFromPlan=FromPlan;
    const double Now=FPlatformTime::Seconds();
    BroadcastUntil=Now+FMath::Max(5.,double(BroadcastCaption.Len())/12.);
    BroadcastSpeechUntil=Now+(Generated?FMath::Clamp(double(BroadcastCaption.Len())/24.,1.65,7.):1.65);
    if(RouteTaken==Route::LocalRecording)PlayRecordedBroadcast(BroadcastCaption);
    return RouteTaken;
}

void AGolfWalker::FetchBroadcastVoice(const FString& VoiceId,uint64 Serial)
{
    if(VoiceId.Len()!=32){TrySpeakBroadcast(BroadcastCaption);return;}
    for(TCHAR C:VoiceId)if(!((C>='0'&&C<='9')||(C>='a'&&C<='f'))){
        TrySpeakBroadcast(BroadcastCaption);return;
    }
    auto Request=FHttpModule::Get().CreateRequest();
    BroadcastPending=Request;
    Request->SetURL(BroadcastURL+TEXT("/voice/")+VoiceId);
    Request->SetVerb(TEXT("GET"));
    Request->SetHeader(TEXT("Authorization"),TEXT("Bearer ")+BroadcastToken);
    Request->SetTimeout(3.2f);
    const TWeakObjectPtr<AGolfWalker> Weak(this);
    Request->OnProcessRequestComplete().BindLambda(
        [Weak,Serial](FHttpRequestPtr,FHttpResponsePtr Response,bool Success){
            auto* Self=Weak.Get();
            if(!Self || Self->BroadcastSerial!=Serial)return;
            Self->BroadcastPending.Reset();
            // If neural speech missed its window, use macOS to read the
            // current caption verbatim. Never substitute a stock recording.
            if(!(Success && Response.IsValid() && Response->GetResponseCode()==200 &&
                 Self->PlayBroadcastPCM(Response->GetContent())))
                Self->TrySpeakBroadcast(Self->BroadcastCaption);
        });
    if(!Request->ProcessRequest() && BroadcastPending){
        Request->OnProcessRequestComplete().Unbind();
        BroadcastPending.Reset();
        TrySpeakBroadcast(BroadcastCaption);
    }
}

void AGolfWalker::AddBroadcastCaption(TArray<FString>& Lines) const
{
    if(BroadcastCaption.IsEmpty() || FPlatformTime::Seconds()>=BroadcastUntil)return;
    TArray<FString> Words;
    BroadcastCaption.ParseIntoArrayWS(Words);
    Lines.Add(bBroadcastCaptionFromPlan?TEXT("ON THE COURSE  |  CHATGPT"):TEXT("ON THE COURSE"));
    FString Row;
    for(const auto& Word:Words){
        if(Row.Len()+1+Word.Len()>58){
            Lines.Add(MoveTemp(Row));
            Row=Word;
        }else if(Row.IsEmpty()) Row=Word;
        else Row+=TEXT(" ")+Word;
    }
    if(!Row.IsEmpty())Lines.Add(MoveTemp(Row));
}

void AGolfWalker::BroadcastStrike()
{
    if(bBroadcastMuted)return;
    // A reply for the last shot should not arrive halfway through the next.
    // Keep its factual, local call at the front of the result queue instead.
    if(BroadcastPending){
        if(BroadcastRemoteResult)BroadcastFlow.results.push_front(*BroadcastRemoteResult);
        ClearBroadcast();
    }else if(bBroadcastAddressCue){
        // Longer advice at address should not keep playing over the swing.
        ClearBroadcast();
    }
    BroadcastFlow.strike();
}

void AGolfWalker::CommentOnRestingShot()
{
    if(bBroadcastMuted||!bRoundReady||!IsValid(Ball))return;
    double Carry=0.,Total=0.;
    Ball->GetDistances(Carry,Total);
    const auto Lie=Ball->LieSurface();
    const golf::BroadcastShot Shot{
        Ball->IsHoled(),bLastStrokeWasPutt,Ball->IsInWater(),Ball->IsOutOfBounds(),
        Lie==golf::Surface::Bunker,Lie==golf::Surface::Green,
        FVector::Dist2D(PriorLie,CupPoint)/30.48,
        FVector::Dist2D(Ball->GetActorLocation(),CupPoint)/30.48,Carry,
        Round.strokes,Round.pars[Round.index],Lie==golf::Surface::Fairway,
        Lie==golf::Surface::Rough,Lie==golf::Surface::Woodland,Lie==golf::Surface::Path};
    // A hazard penalty or a holed shot does not have a playable next lie yet.
    const int32 FeetToCup=Ball->IsHoled() || Ball->IsInWater() || Ball->IsOutOfBounds()
        ? -1 : MeasuredFeet(FVector::Dist2D(Ball->GetActorLocation(),CupPoint)/30.48);
    BroadcastFlow.settle({golf::classifyBeat(Shot),Round.hole(),Round.strokes,FeetToCup});
}

void AGolfWalker::TickBroadcast()
{
    if(bBroadcastMuted || !bRoundReady || !IsValid(Ball))return;
    const double Now=FPlatformTime::Seconds();
    bool ChannelReady=!BroadcastPending && !bCharging && Now>=BroadcastSpeechUntil;
#if PLATFORM_MAC
    // macOS queries a non-const process handle. Keep that lifecycle in
    // the game update; the const HUD just reads the caption expiration.
    if(BroadcastVoice.IsValid()){
        if(FPlatformProcess::IsProcRunning(BroadcastVoice)){
            ChannelReady=false;
            BroadcastUntil=FMath::Max(BroadcastUntil,Now+.25);
        }else{
            FPlatformProcess::CloseProc(BroadcastVoice);
            BroadcastVoice=FProcHandle();
        }
    }
#endif
    golf::BroadcastResult Next{};
    if(BroadcastFlow.popResult(ChannelReady,Next)){
        PlayBroadcastResult(Next);
        return;
    }
    using Read=golf::BroadcastRead;
    Read Context=Read::None;
    if(Round.phase==golf::RoundPhase::Playing && !bCharging && !bFlying && !bFollowing &&
       !bHoleSelector && !bShowLeaderboard && !bShowScorecard && ReferenceView<0 && Controller &&
       !Ball->IsMoving() && !Ball->IsHoled() && !Ball->NeedsRelief() && IsAtBall() &&
       GetVelocity().SizeSquared2D()<=45.*45.){
        const auto Style=ActiveShortStyle();
        const auto Lie=Ball->LieSurface();
        const FVector BallPoint=Ball->GetActorLocation();
        Context=golf::classifyRead({
            Round.strokes==0 && !bHasPriorLie,IsPutterSelected(),Lie==golf::Surface::Bunker,
            Lie==golf::Surface::Fairway,Style==golf::ShortStyle::Chip,Style==golf::ShortStyle::Pitch,
            FVector::Dist2D(BallPoint,CupPoint)/30.48,
            // Compare the surface under the ball to the cup, not its center.
            (CupPoint.Z-BallPoint.Z+100.*golf::Radius)/2.54,Round.pars[Round.index]});
    }
    if(BroadcastFlow.mayColor(Context,Now,ChannelReady)){
        PlayBroadcastCue("follow_color",Round.hole(),ApproachColor(Context),bBroadcastAll,
                         std::nullopt,MeasuredFeet(FVector::Dist2D(Ball->GetActorLocation(),CupPoint)/30.48));
        return;
    }
    if(BroadcastFlow.mayRead(Context,Now,ChannelReady)){
        const TCHAR* Color=Round.strokes==0?CourseColor(Round.hole()):TEXT("");
        PlayBroadcastCue(*Color?"color":golf::readKey(Context),Round.hole(),
                         *Color?Color:LocalRead(Context,Round.hole(),Round.strokes),bBroadcastAll,std::nullopt,
                         MeasuredFeet(FVector::Dist2D(Ball->GetActorLocation(),CupPoint)/30.48));
    }
}

void AGolfWalker::PlayBroadcastResult(golf::BroadcastResult Result)
{
    // Results from rapid consecutive swings remain local if the player is
    // already onto a later shot. Never let a request hold up shot input.
    const bool Eligible=(bBroadcastAll || golf::isAICandidate(Result.beat))
        && Round.strokes==Result.stroke && BroadcastFlow.results.empty();
    PlayBroadcastCue(golf::beatKey(Result.beat),Result.hole,
                     LocalLine(Result.beat,Result.hole,Result.stroke),Eligible,Result);
}

void AGolfWalker::PlayBroadcastCue(const char* Event,int Hole,FString Fallback,bool RemoteAllowed,
                                  std::optional<golf::BroadcastResult> Result,int32 FeetToCup)
{
    const double Now=FPlatformTime::Seconds();
    ClearBroadcast();
    const std::string_view Key=Event?Event:"";
    bBroadcastAddressCue=Key.rfind("read_",0)==0 || Key=="color" || Key=="follow_color";
    const bool NameIt=Key=="welcome" || Key=="turn" || Key=="ace" || Key=="eagle"
        || (Key=="birdie" && (Hole==9 || Hole==18));
    const double Cooldown=bBroadcastAll?0.1:45.;
    if(!RemoteAllowed || !Event || !*Event || BroadcastURL.IsEmpty() || Now-LastRemoteBroadcastAt<Cooldown){
        ShowBroadcast(MoveTemp(Fallback),false,false,NameIt);
        return;
    }
    LastRemoteBroadcastAt=Now;
    BroadcastRemoteResult=Result;
    auto Request=FHttpModule::Get().CreateRequest();
    BroadcastPending=Request;
    Request->SetURL(BroadcastURL+TEXT("/comment"));
    Request->SetVerb(TEXT("POST"));
    Request->SetHeader(TEXT("Content-Type"),TEXT("application/json"));
    Request->SetHeader(TEXT("Authorization"),TEXT("Bearer ")+BroadcastToken);
    // The signed-in model gets six seconds; leave room for starting its
    // local helper and checking credentials. Swing input can still cancel.
    Request->SetTimeout(bBroadcastPlanSelected?8.f:5.f);
    FString Body=FString::Printf(TEXT("{\"hole\":%d,\"event\":\"%s\""),Hole,UTF8_TO_TCHAR(Event));
    const int32 Stroke=Result ? Result->stroke : Round.strokes;
    const int32 Feet=Result ? Result->feetToCup : FeetToCup;
    if(Stroke>=0 && Stroke<=40)Body+=FString::Printf(TEXT(",\"stroke\":%d"),Stroke);
    if(Feet>=0 && Feet<=3000)Body+=FString::Printf(TEXT(",\"feet\":%d"),Feet);
    Body+=TEXT("}");
    Request->SetContentAsString(Body);
    const TWeakObjectPtr<AGolfWalker> Weak(this);
    const uint64 Serial=BroadcastSerial;
    Request->OnProcessRequestComplete().BindLambda(
        [Weak,Serial,Fallback,NameIt](FHttpRequestPtr,FHttpResponsePtr Response,bool Success){
            auto* Self=Weak.Get();
            if(!Self || Self->BroadcastSerial!=Serial)return;
            Self->BroadcastPending.Reset();
            FString Line;
            TSharedPtr<FJsonObject> Payload;
            if(Success && Response.IsValid() && Response->GetResponseCode()==200 &&
               Response->GetContent().Num()<=4096 &&
               FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Response->GetContentAsString()),Payload) &&
               Payload.IsValid() && Payload->TryGetStringField(TEXT("line"),Line) && SafeLine(Line)){
                // The result has been delivered. If the optional voice gets
                // canceled by the next swing, don't queue a different local
                // call for the same result a second time.
                Self->BroadcastRemoteResult.reset();
                const auto Route=Self->ShowBroadcast(MoveTemp(Line),Self->bBroadcastPlanSelected,true);
                FString VoiceId;
                if(Route==golf::BroadcastVoiceRoute::GeneratedVoice){
                    if(Payload->TryGetStringField(TEXT("voice_id"),VoiceId))
                        Self->FetchBroadcastVoice(VoiceId,Serial);
                    else Self->TrySpeakBroadcast(Self->BroadcastCaption);
                }
            }else Self->ShowBroadcast(Fallback,false,false,NameIt);
        });
    if(!Request->ProcessRequest() && BroadcastPending){
        Request->OnProcessRequestComplete().Unbind();
        BroadcastPending.Reset();
        ShowBroadcast(Fallback,false,false,NameIt);
    }
}
