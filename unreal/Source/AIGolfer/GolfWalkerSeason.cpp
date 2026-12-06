#include "GolfWalker.h"
#include "GolfCoursePaths.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/PlatformProcess.h"
#include <cstdio>

namespace {
FString SeasonPath(const UWorld* World)
{
    return FPaths::ProjectSavedDir()/TEXT("GolfSeason")/
        (FString(BackNineFolder(World->GetMapName()))+TEXT(".scorecard"));
}

FString ToPar(int Score)
{
    return Score==0 ? FString(TEXT("E")) : FString::Printf(TEXT("%+d"),Score);
}
}

bool AGolfWalker::LoadSeason()
{
    const FString Path=SeasonPath(GetWorld());
    auto& Files=IFileManager::Get();
    if(Files.FileExists(*Path)){
        FString Data;
        if(Files.FileSize(*Path)>1024 || !FFileHelper::LoadFileToString(Data,*Path) ||
           !golf::Season::decode(TCHAR_TO_UTF8(*Data),Season)){
            UE_LOG(LogTemp,Error,TEXT("Season scorecard unreadable; not overwritten: %s"),*Path);
            if(GEngine)GEngine->AddOnScreenDebugMessage(-1,10,FColor::Orange,
                TEXT("Season scorecard unreadable. File kept; opening practice."));
            return false;
        }
    }
    SeasonEvent=Season.resumeEvent();
    return Season.restoreRound(Round,Round.pars,SeasonEvent);
}

bool AGolfWalker::SaveSeason(const golf::Season& Card)
{
    const FString Path=SeasonPath(GetWorld());
    auto& Files=IFileManager::Get();
    if(!Files.MakeDirectory(*FPaths::GetPath(Path),true) && !Files.DirectoryExists(*FPaths::GetPath(Path)))return false;
    const FString Temp=Path+FString::Printf(TEXT(".%u.tmp"),FPlatformProcess::GetCurrentProcessId());
    const auto Text=Card.encode();
    // Write fully before replacing the previous checkpoint.
    if(FFileHelper::SaveStringToFile(UTF8_TO_TCHAR(Text.c_str()),*Temp,
                                      FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)){
#if PLATFORM_MAC || PLATFORM_LINUX
        // Both files live in the same directory: rename replaces the old
        // checkpoint without leaving a window with no readable scorecard.
        if(std::rename(TCHAR_TO_UTF8(*Temp),TCHAR_TO_UTF8(*Path))==0)return true;
#else
        if(Files.Move(*Path,*Temp,true,false,false,true))return true;
#endif
    }
    Files.Delete(*Temp,false,true,true);
    UE_LOG(LogTemp,Error,TEXT("Season scorecard could not be saved: %s"),*Path);
    return false;
}

void AGolfWalker::PostSeasonHole()
{
    if(!bSeasonMode)return;
    if(!Season.recordHole(SeasonEvent,Round)){
        bSeasonScoreError=true;
        UE_LOG(LogTemp,Error,TEXT("Season could not post the current hole."));
        return;
    }
    bSeasonUnsaved=!SaveSeason(Season);
}

void AGolfWalker::ToggleLeaderboard()
{
    if(bRoundReady && bSeasonMode && !bCharging)bShowLeaderboard=!bShowLeaderboard;
}

void AGolfWalker::AddSeasonLeaderboard(TArray<FString>& Lines) const
{
    const int Played=int(Season.played());
    const int EventHoles=int(golf::Round::Count);
    const int Through=bSeasonEventBoard?FMath::Clamp(Played-int(SeasonEvent)*EventHoles,0,EventHoles):Played;
    if(bSeasonEventBoard)Lines.Add(FString::Printf(TEXT("EVENT LEADERBOARD  |  %s"),
        UTF8_TO_TCHAR(golf::SeasonEvents[SeasonEvent].name)));
    else Lines.Add(Season.complete()?TEXT("FINAL STANDINGS  |  AUGUSTA SERIES"):TEXT("SEASON LEADERBOARD  |  AUGUSTA SERIES"));
    Lines.Add(FString::Printf(TEXT("Local play vs simulated field  |  Through %d / %d holes"),
        Through,bSeasonEventBoard?EventHoles:int(golf::Season::Holes)));
    if(Through){
        const auto Board=Season.standings(Round.pars,bSeasonEventBoard?SeasonEvent:golf::SeasonEvents.size());
        int Rank=1;
        for(std::size_t I=0;I<Board.size();++I){
            if(I && Board[I].toPar!=Board[I-1].toPar)Rank=int(I)+1;
            const bool Tie=(I && Board[I].toPar==Board[I-1].toPar)
                || (I+1<Board.size() && Board[I].toPar==Board[I+1].toPar);
            Lines.Add(FString::Printf(TEXT("%s%d   %s    %s"),
                Tie?TEXT("T"):TEXT(""),Rank,UTF8_TO_TCHAR(golf::SeasonField[Board[I].entrant]),*ToPar(Board[I].toPar)));
        }
    }else Lines.Add(TEXT("Hole out to post your first score."));
    if(Season.bestSeason)Lines.Add(FString::Printf(TEXT("Personal best: %d strokes  |  %s"),
        Season.bestSeason,*ToPar(Season.bestSeason-int32(golf::SeasonEvents.size())*Round.totalPar())));
    if(bSeasonScoreError)Lines.Add(TEXT("Score could not be posted. Relaunch to resume from the last saved hole."));
    else if(bSeasonUnsaved)Lines.Add(TEXT("Score not saved. Enter to retry before moving on."));
    if(!bSeasonScoreError && !bSeasonUnsaved){
        if(Round.phase==golf::RoundPhase::Finished)
            Lines.Add(Season.complete()?TEXT("Enter: start a new season"):TEXT("Enter: next event"));
        else if(Round.phase==golf::RoundPhase::Holed)Lines.Add(TEXT("Enter: next tee"));
    }
    Lines.Add(bSeasonEventBoard?TEXT("Tab: season standings  |  L: close"):TEXT("Tab: event standings  |  L: close"));
}
