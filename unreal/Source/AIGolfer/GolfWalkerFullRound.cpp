#include "GolfWalker.h"
#include "GolfCoursePaths.h"
#include "GolfRoundSession.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"

namespace {
void RoundNotice(const FString& Text)
{
    if(GEngine)GEngine->AddOnScreenDebugMessage(-1,8.f,FColor::Orange,Text);
}
}

bool AGolfWalker::LoadFullRoundNine(const std::array<int,golf::Round::Count>& Pars,int First)
{
    auto* Instance=GetWorld()->GetGameInstance();
    FullSession=Instance?Instance->GetSubsystem<UGolfRoundSession>():nullptr;
    if(!FullSession)return false;

    auto Card=FullSession->Card;
    const bool Pebble=IsPebbleNine(GetWorld()->GetMapName());
    const bool SwitchingCourse=FullSession->bPebble!=Pebble;
    if(SwitchingCourse && First!=1)return false;
    const bool NewRound=SwitchingCourse || (First==1 && FullSession->bResetAtFrontTee && Card.complete());
    if(NewRound)Card={};
    if(!Card.enterNine(Round,Pars,First)){
        RoundNotice(Pebble
            ? TEXT("Start at the correct Pebble tee using scripts/play-pebble-beach.sh.")
            : TEXT("Start at the correct Augusta tee using scripts/play-full-course.sh."));
        return false;
    }
    FullSession->Card=Card;
    FullSession->bPebble=Pebble;
    if(NewRound)FullSession->bResetAtFrontTee=false;
    return true;
}

void AGolfWalker::PostFullRoundScore()
{
    if(!bFullRound || !FullSession)return;
    if(!FullSession->Card.post(Round)){
        bFullRoundScoreError=true;
        RoundNotice(TEXT("Couldn't post this hole to the full scorecard. Course change cancelled."));
        return;
    }
    if(FullSession->Card.atTurn())AutoTurnAt=FPlatformTime::Seconds()+6.;
}

void AGolfWalker::TickFullRoundTurn()
{
    if(!bFullRound || !FullSession)return;
    const double Now=FPlatformTime::Seconds();
    if(TravelStartedAt>=0. && Now-TravelStartedAt>6.){
        TravelStartedAt=-1.;
        RoundNotice(TEXT("The course didn't load. Enter to retry."));
    }
    if(AutoTurnAt>=0. && Now>=AutoTurnAt && FullSession->Card.atTurn())
        TravelFullRound();
}

void AGolfWalker::TravelFullRound()
{
    AutoTurnAt=-1.;
    if(!FullSession || bFullRoundScoreError || TravelStartedAt>=0.)return;
    const auto& Card=FullSession->Card;
    const bool AtTurn=Round.firstHole==1 && Card.atTurn();
    const bool Finished=Round.firstHole==10 && Card.complete();
    if(!AtTurn && !Finished)return;
    const bool bOriginalBack=FullSession->bFromClubhouse
        ? FullSession->bUseOriginalBack : FParse::Param(FCommandLine::Get(),TEXT("GolfBackOriginal"));
    const FString Target=UTF8_TO_TCHAR(golf::fullRoundDestination(FullSession->bPebble,Finished,bOriginalBack));
    if(!FPackageName::DoesPackageExist(Target,nullptr,false)){
        RoundNotice(TEXT("Next map is missing. The scorecard is still here."));
        return;
    }
    FullSession->bResetAtFrontTee=Finished;
    TravelStartedAt=FPlatformTime::Seconds();
    StopFollowCamera(false);
    ClearBroadcast();
    UGameplayStatics::OpenLevel(this,FName(*Target),true);
}

void AGolfWalker::AddFullRoundCard(TArray<FString>& Lines) const
{
    if(!FullSession)return;
    const auto& Card=FullSession->Card;
    Lines.Add(TEXT("FRONT NINE     |     BACK NINE"));
    const auto label=[](int Value){return Value?FString::FromInt(Value):FString(TEXT("-"));};
    for(int I=0;I<golf::FullRound::Turn;++I){
        const int J=I+golf::FullRound::Turn;
        Lines.Add(FString::Printf(TEXT("%02d   P%s   %s       |     %02d   P%s   %s"),
            I+1,*label(Card.pars[I]),*label(Card.scores[I]),
            J+1,*label(Card.pars[J]),*label(Card.scores[J])));
    }
    const int Total=Card.strokes();
    Lines.Add(FString::Printf(TEXT("%d strokes   |   %+d to par   |   %d / 18 complete"),
        Total,Total-Card.completedPar(),Card.posted));
}

FString AGolfWalker::FullRoundFinishPrompt() const
{
    if(bFullRoundScoreError)return TEXT("Scorecard error. Course change cancelled.");
    if(TravelStartedAt>=0.)return TEXT("Loading next tee...");
    if(Round.firstHole==10)return TEXT("Enter: start a fresh 18");
    if(AutoTurnAt>=0.){
        const int Left=FMath::Max(1,FMath::CeilToInt(AutoTurnAt-FPlatformTime::Seconds()));
        return FString::Printf(TEXT("No. 10 in %d s   |   Enter: go now"),Left);
    }
    return TEXT("Enter: continue to No. 10");
}
