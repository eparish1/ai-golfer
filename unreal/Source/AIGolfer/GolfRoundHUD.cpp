#include "GolfRoundHUD.h"
#include "GolfWalker.h"
#include "Engine/Canvas.h"
#include "GameFramework/PlayerController.h"

void AGolfRoundHUD::DrawHUD()
{
    Super::DrawHUD();
    if(!Canvas||!PlayerOwner)return;
    const auto* Walker=Cast<AGolfWalker>(PlayerOwner->GetPawn());
    if(!Walker)return;
    TArray<FString> Lines;
    float Power=-1.f;
    Walker->RoundHUD(Lines,Power);
    if(Lines.IsEmpty())return;
    const float ScreenW=Canvas->SizeX, ScreenH=Canvas->SizeY;
    if(const auto* Trail=Walker->RoundFlightTrail(); Trail && Trail->Num()>1){
        const double Opacity=Walker->RoundTrailOpacity();
        if(Opacity>0.){
            FVector2D Prior=FVector2D::ZeroVector;
            bool bPrior=false;
            // Skip off-screen segments rather than drawing through the view plane.
            for(int32 I=0; I<Trail->Num();++I){
                FVector2D Pixel;
                const bool bVisible=PlayerOwner->ProjectWorldLocationToScreen((*Trail)[I],Pixel)
                    && Pixel.X>=0.&&Pixel.X<=ScreenW&&Pixel.Y>=0.&&Pixel.Y<=ScreenH;
                if(bPrior && bVisible && FVector2D::DistSquared(Prior,Pixel)<.35*(ScreenW*ScreenW+ScreenH*ScreenH)){
                    const float Fade=float(Opacity)*FMath::Lerp(.23f,.91f,float(I)/(Trail->Num()-1));
                    DrawLine(Prior.X,Prior.Y,Pixel.X,Pixel.Y,FLinearColor(.05f,.05f,.035f,Fade),4.f);
                    DrawLine(Prior.X,Prior.Y,Pixel.X,Pixel.Y,FLinearColor(1.f,.83f,.37f,Fade),1.7f);
                }
                if(bVisible)Prior=Pixel;
                bPrior=bVisible;
            }
        }
    }
    const float Scale=FMath::Clamp(float(Canvas->SizeX)/1280.f,.68f,1.25f);
    const float X=24.f*Scale, Y=24.f*Scale, Row=24.f*Scale;
    const float Meter=Power>=0.f?Row*1.3f:0.f;
    const float W=FMath::Min(580.f*Scale,float(Canvas->SizeX)-2.f*X);
    DrawRect(FLinearColor(.017f,.034f,.022f,.87f),X,Y,W,Row*(Lines.Num()+.5f)+Meter);
    DrawRect(FLinearColor(.85f,.71f,.36f,.94f),X,Y,W,2.f*Scale);
    for(int32 I=0;I<Lines.Num();++I)
        DrawText(Lines[I],I==0?FLinearColor(.93f,.86f,.55f):FLinearColor::White,
            X+10.f*Scale,Y+Row*(I+.12f),nullptr,Scale);
    if(Power>=0.f){
        const float BarY=Y+Row*(Lines.Num()+.20f);
        float Cursor,Locked;
        if(Walker->SwingSnap(Cursor,Locked)){
            const float Left=X+10.f*Scale, Width=W-20.f*Scale;
            DrawRect(FLinearColor(.23f,.12f,.09f,1.f),Left,BarY,Width,8.f*Scale);
            // The needle sweeps right to left; the center is the exact snap.
            const float Half=float(golf::SnapWindow/(2.*golf::SnapSeconds));
            DrawRect(FLinearColor(.38f,.31f,.13f,1.f),Left+Width*(.5f-Half),BarY,2.f*Half*Width,8.f*Scale);
            DrawRect(FLinearColor(.25f,.70f,.40f,1.f),Left+Width*.485f,BarY,Width*.03f,8.f*Scale);
            DrawLine(Left+Width*.5f,BarY-3.f*Scale,Left+Width*.5f,BarY+11.f*Scale,FLinearColor(.85f,1.f,.75f),1.5f);
            DrawLine(Left+Width*Cursor,BarY-4.f*Scale,Left+Width*Cursor,BarY+12.f*Scale,FLinearColor::White,2.5f);
            double FlatFeet;
            const FString Caption=Walker->PuttMeter(Locked,FlatFeet)
                ? FString::Printf(TEXT("SNAP  |  %.1f ft locked  |  click at center"),FlatFeet)
                : FString::Printf(TEXT("SNAP  |  %d%% power locked  |  click at center"),FMath::RoundToInt(Locked*100.f));
            DrawText(Caption,FLinearColor::White,Left,BarY+9.f*Scale,nullptr,.85f*Scale);
        }else{
        DrawRect(FLinearColor(.15f,.23f,.17f,1.f),X+10.f*Scale,BarY,W-20.f*Scale,8.f*Scale);
        DrawRect(FLinearColor(.67f,.86f,.46f,1.f),X+10.f*Scale,BarY,(W-20.f*Scale)*Power,8.f*Scale);
        for(int32 Tick=1; Tick<4; ++Tick){
            const float Mark=X+10.f*Scale+(W-20.f*Scale)*Tick*.25f;
            DrawLine(Mark,BarY,Mark,BarY+8.f*Scale,FLinearColor(.02f,.06f,.035f,.9f),1.f);
        }
        double TargetCharge;
        if(Walker->PuttTargetCharge(TargetCharge)){
            const float Mark=X+10.f*Scale+(W-20.f*Scale)*float(TargetCharge);
            DrawLine(Mark,BarY-3.f*Scale,Mark,BarY+11.f*Scale,FLinearColor(1.f,.82f,.35f),2.f);
        }
        double FlatFeet;
        const FString Caption=Walker->PuttMeter(Power,FlatFeet)
            ? FString::Printf(TEXT("PACE  %.1f ft on a level green"),FlatFeet)
            : FString::Printf(TEXT("POWER  %d%%"),FMath::RoundToInt(Power*100.f));
        DrawText(Caption,FLinearColor::White,X+10.f*Scale,BarY+9.f*Scale,nullptr,.85f*Scale);
        }
    }
    FVector2D Wind;
    if(ScreenW>W+145.f*Scale && Walker->RoundWind(Wind)){
        const float Panel=112.f*Scale, WX=ScreenW-X-Panel, CX=WX+Panel*.5f, CY=Y+38.f*Scale;
        const FVector2D Direction=Wind.GetSafeNormal();
        const FVector2D Side(-Direction.Y,Direction.X);
        const FVector2D Tip=FVector2D(CX,CY)+Direction*(13.*Scale);
        const FVector2D Tail=FVector2D(CX,CY)-Direction*(13.*Scale);
        DrawRect(FLinearColor(.017f,.034f,.022f,.87f),WX,Y,Panel,73.f*Scale);
        DrawText(TEXT("WIND"),FLinearColor(.93f,.86f,.55f),WX+10.f*Scale,Y+4.f*Scale,nullptr,.85f*Scale);
        if(Wind.SizeSquared()>.01){
            const FLinearColor Gold(1.f,.86f,.47f,1.f);
            DrawLine(Tail.X,Tail.Y,Tip.X,Tip.Y,Gold,2.f);
            for(const double Sign : {-1.,1.}){
                const FVector2D Barb=Tip-Direction*(7.*Scale)+Side*(Sign*4.*Scale);
                DrawLine(Barb.X,Barb.Y,Tip.X,Tip.Y,Gold,2.f);
            }
        }
        DrawText(FString::Printf(TEXT("%.0f mph"),Wind.Size()),FLinearColor::White,
            WX+10.f*Scale,Y+54.f*Scale,nullptr,.86f*Scale);
    }
    const float MidX=.5f*Canvas->SizeX,MidY=.5f*Canvas->SizeY;
    FVector From,To;
    if(Walker->PuttAimGuide(From,To)){
        FVector2D Start,End;
        if(PlayerOwner->ProjectWorldLocationToScreen(From,Start)
            && PlayerOwner->ProjectWorldLocationToScreen(To,End)
            && Start.X>=0.&&Start.X<=ScreenW&&Start.Y>=0.&&Start.Y<=ScreenH
            && End.X>=0.&&End.X<=ScreenW&&End.Y>=0.&&End.Y<=ScreenH){
            // Short straight aim cue only. No predicted break or speed correction.
            const auto Offset=End-Start;
            const FVector2D First=Start+Offset*.20;
            DrawLine(First.X,First.Y,End.X,End.Y,FLinearColor(.10f,.14f,.08f,.75f),3.4f);
            DrawLine(First.X,First.Y,End.X,End.Y,FLinearColor(1.f,.91f,.65f,.92f),1.5f);
        }
    }else if(!Walker->IsFollowingBall()){
        DrawLine(MidX-4,MidY,MidX+4,MidY,FLinearColor::White,1.f);
        DrawLine(MidX,MidY-4,MidX,MidY+4,FLinearColor::White,1.f);
    }
    FVector Target;
    FVector2D Screen;
    if(Walker->RoundTarget(Target)&&PlayerOwner->ProjectWorldLocationToScreen(Target,Screen)
        && Screen.X>24.&&Screen.Y>30.&&Screen.X<Canvas->SizeX-24.&&Screen.Y<Canvas->SizeY-10.){
        DrawLine(Screen.X-5,Screen.Y,Screen.X,Screen.Y+5,FLinearColor::Yellow,1.5f);
        DrawLine(Screen.X+5,Screen.Y,Screen.X,Screen.Y+5,FLinearColor::Yellow,1.5f);
        DrawText(TEXT("PIN"),FLinearColor::Yellow,Screen.X-9,Screen.Y-15,nullptr,.8f*Scale);
    }
}
