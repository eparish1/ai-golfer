#include "GolfWalker.h"
#include "GolfBall.h"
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
const TCHAR* LocalLine(golf::BroadcastBeat Beat,int Hole)
{
    const bool Alt=Hole%2==0;
    using BeatType=golf::BroadcastBeat;
    switch(Beat){
    case BeatType::Fairway:return Alt?TEXT("It settles in the short grass."):TEXT("The drive finds the fairway.");
    case BeatType::Green:return Alt?TEXT("Safely onto the green."):TEXT("On the putting surface.");
    case BeatType::Water:return Alt?TEXT("And the ball finds the water."):TEXT("That one finishes in the water.");
    case BeatType::Out:return TEXT("That has crossed out of bounds.");
    case BeatType::Sand:return Alt?TEXT("It settles in the sand."):TEXT("That finishes in the bunker.");
    case BeatType::Tight:return Alt?TEXT("A lovely approach. Very little left."):TEXT("That will leave a short putt.");
    case BeatType::LongPutt:return Alt?TEXT("From long range. And it drops."):TEXT("A long putt. All the way in.");
    case BeatType::Ace:return TEXT("A hole in one.");
    case BeatType::Eagle:return TEXT("A fine hole. Well under par.");
    case BeatType::Birdie:return Alt?TEXT("And that is a birdie."):TEXT("Birdie goes on the card.");
    case BeatType::Par:return Alt?TEXT("And that is a par."):TEXT("Par goes on the card.");
    case BeatType::Bogey:return TEXT("That will go down as a bogey.");
    case BeatType::Double:return TEXT("A costly hole on the card.");
    default:return TEXT("");
    }
}

bool SafeLine(const FString& Line)
{
    if(Line.IsEmpty() || Line.Len()>125 || !FChar::IsAlpha(Line[0]))return false;
    for(TCHAR C:Line){
        if((C>='a'&&C<='z')||(C>='A'&&C<='Z')||C==' '||C=='.'||C==','||C=='\''||C=='?'||C=='-')continue;
        return false;
    }
    return true;
}
}

void AGolfWalker::SetupBroadcast()
{
    bBroadcastMuted=FParse::Param(FCommandLine::Get(),TEXT("NoGolfCommentary"));
    bBroadcastSpoken=!bBroadcastMuted && !IsRunningDedicatedServer() &&
                     !FParse::Param(FCommandLine::Get(),TEXT("nosound")) &&
                     !FParse::Param(FCommandLine::Get(),TEXT("NoGolfCommentaryAudio"));
#if PLATFORM_MAC
    BroadcastVoicePath=FPlatformMisc::GetEnvironmentVariable(TEXT("AIGOLFER_NARRATOR_PATH"));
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
    }
}

void AGolfWalker::WelcomeBroadcast()
{
    if(bBroadcastMuted || bBroadcastWelcomed)return;
    bBroadcastWelcomed=true;
    ShowBroadcast(bFullRound && Round.hole()==10
        ? TEXT("The front nine is in the books. On to the tenth.")
        : TEXT("Welcome to Augusta. We are just about ready on the tee."));
}

void AGolfWalker::ClearBroadcast()
{
    ++BroadcastSerial;
    if(BroadcastPending){
        BroadcastPending->OnProcessRequestComplete().Unbind();
        BroadcastPending->CancelRequest();
        BroadcastPending.Reset();
    }
    BroadcastCaption.Reset();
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

bool AGolfWalker::PlayRecordedBroadcast()
{
    const uint32 Key=golf::recordingKey(TCHAR_TO_UTF8(*BroadcastCaption));
    const FString Path=FPaths::ProjectContentDir()/TEXT("GolfAnnouncer")/FString::Printf(TEXT("%08x.pcm"),Key);
    constexpr int32 MaxBytes=176000;
    const int64 Size=IFileManager::Get().FileSize(*Path);
    TArray<uint8> PCM;
    if(Size<8000 || Size>MaxBytes || Size%2!=0 ||
       !FFileHelper::LoadFileToArray(PCM,*Path) || PCM.Num()!=Size)return false;
    return PlayBroadcastPCM(PCM);
}

bool AGolfWalker::PlayBroadcastPCM(const TArray<uint8>& PCM)
{
    constexpr int32 Rate=16000, MaxBytes=176000;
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
    BroadcastUntil=FPlatformTime::Seconds()+FMath::Max(5.f,Wave->Duration+.25f);
    return true;
}

void AGolfWalker::ShowBroadcast(FString Line,bool FromPlan,bool Generated)
{
    if(!SafeLine(Line))return;
    BroadcastCaption=MoveTemp(Line);
    bBroadcastCaptionFromPlan=FromPlan;
    BroadcastUntil=FPlatformTime::Seconds()+5.;
    if(!bBroadcastSpoken)return;
    if(!Generated && PlayRecordedBroadcast())return;
#if PLATFORM_MAC
    if(Generated && !BroadcastVoicePath.IsEmpty()){
        const FString Args=TEXT("speak \"")+BroadcastCaption+TEXT("\"");
        BroadcastVoice=FPlatformProcess::CreateProc(*BroadcastVoicePath,*Args,
            false,true,true,nullptr,0,nullptr,nullptr);
    }
#endif
}

void AGolfWalker::FetchBroadcastVoice(const FString& VoiceId,uint64 Serial)
{
    if(!bBroadcastSpoken || BroadcastURL.IsEmpty() || VoiceId.Len()!=32)return;
    for(TCHAR C:VoiceId)if(!((C>='0'&&C<='9')||(C>='a'&&C<='f')))return;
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
            if(Success && Response.IsValid() && Response->GetResponseCode()==200 &&
               FPlatformTime::Seconds()<Self->BroadcastUntil)
                Self->PlayBroadcastPCM(Response->GetContent());
        });
    if(!Request->ProcessRequest() && BroadcastPending){
        Request->OnProcessRequestComplete().Unbind();
        BroadcastPending.Reset();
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

void AGolfWalker::CommentOnRestingShot()
{
    if(bBroadcastMuted||!bRoundReady||!IsValid(Ball))return;
    const double Now=FPlatformTime::Seconds();
    double Carry=0.,Total=0.;
    Ball->GetDistances(Carry,Total);
    const auto Lie=Ball->LieSurface();
    const golf::BroadcastShot Shot{
        Ball->IsHoled(),bLastStrokeWasPutt,Ball->IsInWater(),Ball->IsOutOfBounds(),
        Lie==golf::Surface::Bunker,Lie==golf::Surface::Green,
        FVector::Dist2D(PriorLie,CupPoint)/30.48,
        FVector::Dist2D(Ball->GetActorLocation(),CupPoint)/30.48,Carry,
        Round.strokes,Round.pars[Round.index],Lie==golf::Surface::Fairway};
    const auto Beat=golf::classifyBeat(Shot);
    if(Beat==golf::BroadcastBeat::Quiet || (!Shot.holed && Now-LastBroadcastAt<7.))return;
    ClearBroadcast();
    LastBroadcastAt=Now;
    const FString Fallback=LocalLine(Beat,Round.hole());
    if(BroadcastURL.IsEmpty() || !golf::isAICandidate(Beat) || Now-LastRemoteBroadcastAt<45.){
        ShowBroadcast(Fallback);
        return;
    }
    LastRemoteBroadcastAt=Now;
    auto Request=FHttpModule::Get().CreateRequest();
    BroadcastPending=Request;
    Request->SetURL(BroadcastURL+TEXT("/comment"));
    Request->SetVerb(TEXT("POST"));
    Request->SetHeader(TEXT("Content-Type"),TEXT("application/json"));
    Request->SetHeader(TEXT("Authorization"),TEXT("Bearer ")+BroadcastToken);
    Request->SetTimeout(3.5f);
    Request->SetContentAsString(FString::Printf(TEXT("{\"hole\":%d,\"event\":\"%s\"}"),
        Round.hole(),UTF8_TO_TCHAR(golf::beatKey(Beat))));
    const TWeakObjectPtr<AGolfWalker> Weak(this);
    const uint64 Serial=BroadcastSerial;
    Request->OnProcessRequestComplete().BindLambda(
        [Weak,Serial,Fallback](FHttpRequestPtr,FHttpResponsePtr Response,bool Success){
            auto* Self=Weak.Get();
            if(!Self || Self->BroadcastSerial!=Serial)return;
            Self->BroadcastPending.Reset();
            FString Line;
            TSharedPtr<FJsonObject> Payload;
            if(Success && Response.IsValid() && Response->GetResponseCode()==200 &&
               Response->GetContent().Num()<=512 &&
               FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Response->GetContentAsString()),Payload) &&
               Payload.IsValid() && Payload->TryGetStringField(TEXT("line"),Line) && SafeLine(Line)){
                Self->ShowBroadcast(MoveTemp(Line),Self->bBroadcastPlanSelected,true);
                FString VoiceId;
                if(Payload->TryGetStringField(TEXT("voice_id"),VoiceId))
                    Self->FetchBroadcastVoice(VoiceId,Serial);
            }else Self->ShowBroadcast(Fallback);
        });
    if(!Request->ProcessRequest() && BroadcastPending){
        Request->OnProcessRequestComplete().Unbind();
        BroadcastPending.Reset();
        ShowBroadcast(Fallback);
    }
}
