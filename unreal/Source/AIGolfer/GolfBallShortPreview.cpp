#include "GolfBall.h"
#include "Engine/World.h"

namespace {
FVector InCm(golf::Vec V){return FVector(100.*V.x,100.*V.y,100.*V.z);}
golf::Vec InM(FVector V){return {V.X*.01,V.Y*.01,V.Z*.01};}
golf::Vec Normal(FVector V){return {V.X,V.Y,V.Z};}
}

void AGolfBall::PreviewShortShot(const golf::Launch& Shot,FGolfShortPreview& Out) const
{
    Out.Flight.Reset(); Out.Run.Reset();
    Out.bContact=Out.bFinish=Out.bWater=Out.bCup=false;
    if(!ReadyToStrike())return;
    auto StateCopy=golf::launch(State.pos,Shot);
    auto AirCopy=Air;
    AirCopy.windReferenceZ=State.pos.z;
    constexpr double FlightDt=1./45., RollDt=1./28.;
    const FVector Lift(0,0,2.);
    FCollisionQueryParams Params(SCENE_QUERY_STAT(GolfShortPreview),true,this);
    if(GetOwner())Params.AddIgnoredActor(GetOwner());
    const auto Collision=FCollisionShape::MakeSphere(golf::Radius*100.);
    Out.Flight.Add(InCm(StateCopy.pos)+Lift);
    // Bound scene queries and sample at a lower frequency than the real
    // ball. This is a terrain-/wind-aware guide, not a promised outcome.
    for(int I=0; I<225; ++I) {
        const auto Previous=StateCopy;
        if(StateCopy.phase==golf::Phase::Flight) {
            golf::flight(StateCopy,AirCopy,FlightDt*.5);
            golf::flight(StateCopy,AirCopy,FlightDt*.5);
            FHitResult Hit;
            if(GetWorld()->SweepSingleByChannel(Hit,InCm(Previous.pos),InCm(StateCopy.pos),
                                                FQuat::Identity,ECC_Visibility,Collision,Params)) {
                StateCopy=Previous;
                golf::flight(StateCopy,AirCopy,FlightDt*FMath::Clamp(double(Hit.Time),0.,1.));
                StateCopy.pos=InM(Hit.Location+Hit.ImpactNormal*.1);
                const auto Surface=SurfaceAt(Hit.ImpactPoint);
                if(!Out.bContact) {
                    Out.bContact=true;
                    Out.Contact=Hit.ImpactPoint+Lift;
                    Out.Flight.Add(Out.Contact);
                    Out.Run.Add(Out.Contact);
                }
                golf::impact(StateCopy,Normal(Hit.ImpactNormal),Surface);
            }
            auto& Trace=Out.bContact?Out.Run:Out.Flight;
            if(I%4==0)Trace.Add(InCm(StateCopy.pos)+Lift);
        }else if(StateCopy.phase==golf::Phase::Roll){
            FHitResult Hit;
            if(!GroundAt(InCm(StateCopy.pos),Hit))return;
            const double Speed=golf::norm(StateCopy.vel);
            golf::roll(StateCopy,Normal(Hit.ImpactNormal),SurfaceAt(Hit.ImpactPoint),RollDt);
            FHitResult Next;
            if(!GroundAt(InCm(StateCopy.pos),Next))return;
            const FVector Floor=Next.ImpactPoint+FVector(0,0,(100.*golf::Radius+.1)/FMath::Max(Next.ImpactNormal.Z,.25));
            if(InCm(StateCopy.pos).Z-Floor.Z>15. && StateCopy.phase!=golf::Phase::Water)
                StateCopy.phase=golf::Phase::Flight;
            else StateCopy.pos=InM(Floor);
            if(StateCopy.phase!=golf::Phase::Flight && StateCopy.phase!=golf::Phase::Water && bHasCup &&
               golf::capturesCup(Previous.pos,StateCopy.pos,InM(Cup),Speed)){
                Out.bCup=true; Out.bFinish=true; Out.Finish=Cup+Lift;
                Out.Run.Add(Out.Finish);
                return;
            }
            if(I%4==0)Out.Run.Add(InCm(StateCopy.pos)+Lift);
        }
        if(bHasCup && !InCourse(InCm(StateCopy.pos)))return;
        if(StateCopy.phase==golf::Phase::Rest || StateCopy.phase==golf::Phase::Water) {
            Out.bWater=StateCopy.phase==golf::Phase::Water;
            Out.bFinish=Out.bContact;
            Out.Finish=InCm(StateCopy.pos)+Lift;
            if(Out.bContact)Out.Run.Add(Out.Finish);
            return;
        }
    }
}
