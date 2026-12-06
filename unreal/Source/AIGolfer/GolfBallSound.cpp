#include "GolfBall.h"
#include "Components/AudioComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWaveProcedural.h"

void AGolfBall::PrepareShotSound()
{
    if(IsRunningDedicatedServer() || FParse::Param(FCommandLine::Get(),TEXT("NoGolfSFX")) ||
       FParse::Param(FCommandLine::Get(),TEXT("nosound")))return;
    // Generate the shared mono PCM up front; no packages, I/O, or DSP per tick.
    (void)golf::shotPCM(golf::ShotCue::Clean);
    ShotAttenuation=NewObject<USoundAttenuation>(this);
    auto& Settings=ShotAttenuation->Attenuation;
    Settings.bAttenuate=true;
    Settings.bSpatialize=true;
    Settings.AttenuationShapeExtents=FVector(375.,0.,0.);
    Settings.FalloffDistance=2600.f;
}

void AGolfBall::PlayShotCue(golf::ShotCue Cue,const FVector& Point,double Volume,double Pitch)
{
    if(!ShotAttenuation || Cue==golf::ShotCue::None)return;
    const auto& PCM=golf::shotPCM(Cue);
    if(PCM.empty())return;
    auto* Wave=NewObject<USoundWaveProcedural>(this);
    Wave->SetSampleRate(golf::ShotSampleRate);
    Wave->NumChannels=1;
    Wave->Duration=float(PCM.size())/golf::ShotSampleRate;
    Wave->bLooping=false;
    Wave->QueueAudio(reinterpret_cast<const uint8*>(PCM.data()),int32(PCM.size()*sizeof(PCM[0])));
    const float PlaybackPitch=float(FMath::Clamp(Pitch,.75,1.25));
    if(auto* Audio=UGameplayStatics::SpawnSoundAtLocation(this,Wave,Point,FRotator::ZeroRotator,
        float(FMath::Clamp(Volume,0.,1.)),PlaybackPitch,0.f,ShotAttenuation.Get(),nullptr,true)){
        // Procedural FIFO underflow can otherwise leave a silent source alive.
        Audio->StopDelayed(Wave->Duration/PlaybackPitch+.12f);
    }
}
