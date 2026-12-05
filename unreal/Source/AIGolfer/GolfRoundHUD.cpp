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
    const float Scale=FMath::Clamp(float(Canvas->SizeX)/1280.f,.68f,1.25f);
    const float X=24.f*Scale, Y=24.f*Scale, Row=24.f*Scale;
    const float Meter=Power>=0.f?Row:0.f;
    const float W=FMath::Min(580.f*Scale,float(Canvas->SizeX)-2.f*X);
    DrawRect(FLinearColor(.017f,.034f,.022f,.87f),X,Y,W,Row*(Lines.Num()+.5f)+Meter);
    for(int32 I=0;I<Lines.Num();++I)
        DrawText(Lines[I],I==0?FLinearColor(.93f,.86f,.55f):FLinearColor::White,
            X+10.f*Scale,Y+Row*(I+.12f),nullptr,Scale);
    if(Power>=0.f){
        const float BarY=Y+Row*(Lines.Num()+.20f);
        DrawRect(FLinearColor(.15f,.23f,.17f,1.f),X+10.f*Scale,BarY,W-20.f*Scale,8.f*Scale);
        DrawRect(FLinearColor(.67f,.86f,.46f,1.f),X+10.f*Scale,BarY,(W-20.f*Scale)*Power,8.f*Scale);
    }
    const float MidX=.5f*Canvas->SizeX,MidY=.5f*Canvas->SizeY;
    DrawLine(MidX-4,MidY,MidX+4,MidY,FLinearColor::White,1.f);
    DrawLine(MidX,MidY-4,MidX,MidY+4,FLinearColor::White,1.f);
    FVector Target;
    FVector2D Screen;
    if(Walker->RoundTarget(Target)&&PlayerOwner->ProjectWorldLocationToScreen(Target,Screen)
        && Screen.X>24.&&Screen.Y>30.&&Screen.X<Canvas->SizeX-24.&&Screen.Y<Canvas->SizeY-10.){
        DrawLine(Screen.X-5,Screen.Y,Screen.X,Screen.Y+5,FLinearColor::Yellow,1.5f);
        DrawLine(Screen.X+5,Screen.Y,Screen.X,Screen.Y+5,FLinearColor::Yellow,1.5f);
        DrawText(TEXT("PIN"),FLinearColor::Yellow,Screen.X-9,Screen.Y-15,nullptr,.8f*Scale);
    }
}
