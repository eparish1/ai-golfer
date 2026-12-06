#include "GolfRoundHUD.h"
#include "GolfWalker.h"
#include "GolfGreenGrid.h"
#include "Engine/World.h"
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
    const TArray<AGolfWalker::FGreenGridLine>* GridLines=nullptr;
    const TArray<AGolfWalker::FGreenGridBead>* GridBeads=nullptr;
    Walker->GreenGridHUD(GridLines,GridBeads);
    if(GridLines && GridBeads){
        const auto Project=[&](const FVector& P,FVector2D& At){
            return PlayerOwner->ProjectWorldLocationToScreen(P,At)
                && At.X>=-ScreenW && At.X<=2.f*ScreenW
                && At.Y>=-ScreenH && At.Y<=2.f*ScreenH;
        };
        // Constant screen-space widths make the lines legible close up and
        // at the far end of the green without the old oversized arrows.
        for(const auto& Line:*GridLines){
            FVector2D A,B;
            if(!Project(Line.A,A) || !Project(Line.B,B))continue;
            DrawLine(A.X,A.Y,B.X,B.Y,FLinearColor(.035f,.095f,.04f,.72f),2.4f*Scale);
            const FLinearColor Ink=Line.bCenter?FLinearColor(.95f,.89f,.53f,.75f):FLinearColor(.89f,1.f,.83f,.65f);
            DrawLine(A.X,A.Y,B.X,B.Y,Ink,1.05f*Scale);
        }
        const double Now=GetWorld()->GetTimeSeconds();
        for(const auto& Bead:*GridBeads){
            FVector2D B;
            if(!Project(Bead.Point+Bead.Downhill*golf::greenBeadOffset(Now,Bead.Grade),B))continue;
            const FLinearColor Dot=Bead.Grade>.045?FLinearColor(1.f,.73f,.23f):FLinearColor(.88f,1.f,.86f);
            DrawRect(FLinearColor(.035f,.085f,.035f,.88f),B.X-3.f*Scale,B.Y-3.f*Scale,6.f*Scale,6.f*Scale);
            DrawRect(Dot,B.X-2.f*Scale,B.Y-2.f*Scale,4.f*Scale,4.f*Scale);
        }
    }
    if(const auto* Guide=Walker->ShortPreviewHUD()){
        const FLinearColor Carry(1.f,.98f,.91f,.84f), Run(1.f,.80f,.29f,.91f), Water(1.f,.42f,.22f,.93f);
        const auto Project=[&](const FVector& P,FVector2D& At){
            return PlayerOwner->ProjectWorldLocationToScreen(P,At)
                && At.X>=-ScreenW && At.X<=2.f*ScreenW
                && At.Y>=-ScreenH && At.Y<=2.f*ScreenH;
        };
        const auto DrawGuide=[&](const TArray<FVector>& Points,FLinearColor Color,bool bDotted){
            for(int32 I=1;I<Points.Num();++I){
                FVector2D A,B;
                if(!Project(Points[I-1],A) || !Project(Points[I],B))continue;
                if(bDotted)B=A+(B-A)*.65;
                DrawLine(A.X,A.Y,B.X,B.Y,Color,1.6f*Scale);
            }
        };
        const auto Diamond=[&](FVector World,FLinearColor Color,float Radius,const TCHAR* Label){
            FVector2D P;
            if(!Project(World,P)||P.X<18.f||P.X>ScreenW-40.f||P.Y<24.f||P.Y>ScreenH-15.f)return;
            const FVector2D V[]={P+FVector2D(0,-Radius),P+FVector2D(Radius,0),
                                 P+FVector2D(0,Radius),P+FVector2D(-Radius,0)};
            for(int I=0;I<4;++I)
                DrawLine(V[I].X,V[I].Y,V[(I+1)%4].X,V[(I+1)%4].Y,Color,2.f*Scale);
            DrawText(Label,Color,P.X+Radius+5.f*Scale,P.Y-9.f*Scale,nullptr,.78f*Scale);
        };
        DrawGuide(Guide->Flight,Carry,true);
        DrawGuide(Guide->Run,Guide->bWater?Water:Run,true);
        if(Guide->bFinish && (Guide->bWater || FVector::Dist2D(Guide->Finish,Guide->Contact)>45.)){
            Diamond(Guide->Contact,Carry,6.f*Scale,TEXT("LAND"));
            Diamond(Guide->Finish,Guide->bWater?Water:Run,6.f*Scale,
                    Guide->bWater?TEXT("WATER"):Guide->bCup?TEXT("CUP"):TEXT("STOP"));
        }else Diamond(Guide->Contact,Carry,6.f*Scale,TEXT("LAND"));
    }
    const float Meter=Power>=0.f?Row*1.3f:0.f;
    const float W=FMath::Min(580.f*Scale,float(Canvas->SizeX)-2.f*X);
    DrawRect(FLinearColor(.017f,.034f,.022f,.87f),X,Y,W,Row*(Lines.Num()+.5f)+Meter);
    DrawRect(FLinearColor(.85f,.71f,.36f,.94f),X,Y,W,2.f*Scale);
    for(int32 I=0;I<Lines.Num();++I)
        DrawText(Lines[I],I==0?FLinearColor(.93f,.86f,.55f):FLinearColor::White,
            X+10.f*Scale,Y+Row*(I+.12f),nullptr,Scale);
    if(Power>=0.f){
        const float BarY=Y+Row*(Lines.Num()+.20f);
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
        double FlatFeet,CarryYards;
        const FString Caption=Walker->PuttMeter(Power,FlatFeet)
            ? FString::Printf(TEXT("PACE  %.1f ft on a level green"),FlatFeet)
            : Walker->ShortCarryMeter(Power,CarryYards)
              ? FString::Printf(TEXT("CARRY  %.1f yd on level ground"),CarryYards)
              : FString::Printf(TEXT("POWER  %d%%"),FMath::RoundToInt(Power*100.f));
        DrawText(Caption,FLinearColor::White,X+10.f*Scale,BarY+9.f*Scale,nullptr,.85f*Scale);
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
    float Cursor,Locked;
    bool Active,Returning;
    if(Walker->CircularSwing(Cursor,Locked,Active,Returning)){
        const float R=76.f*Scale;
        const FVector2D Center(ScreenW-X-R-18.f*Scale,ScreenH-82.f*Scale-R);
        const FLinearColor Ink(.025f,.045f,.035f,.94f), Rim(.27f,.36f,.29f,1.f);
        const FLinearColor Gold(1.f,.82f,.22f,1.f), Green(.36f,.9f,.39f,1.f);
        // Six o'clock is zero, twelve is full power. Same arc both directions.
        const auto Pos=[&](double U,double Radius){
            const double A=golf::Pi*U;
            return Center+FVector2D(-FMath::Sin(A),FMath::Cos(A))*Radius;
        };
        const auto Segment=[&](FVector2D A,FVector2D B,FLinearColor Color,float Width){
            DrawLine(A.X,A.Y,B.X,B.Y,Color,Width);
        };
        const auto Disk=[&](float Radius,FLinearColor Color){
            const float Step=FMath::Max(1.f,Scale*1.5f);
            for(float DY=-Radius;DY<=Radius;DY+=Step){
                const float DX=FMath::Sqrt(FMath::Max(0.f,Radius*Radius-DY*DY));
                Segment(Center+FVector2D(-DX,DY),Center+FVector2D(DX,DY),Color,Step+1.f);
            }
        };
        const auto Arc=[&](double Start,double End,double Radius,FLinearColor Color,float Width){
            if(End<=Start)return;
            const int N=FMath::Max(1,FMath::CeilToInt((End-Start)*64.));
            for(int I=0;I<N;++I)
                Segment(Pos(Start+(End-Start)*I/N,Radius),Pos(Start+(End-Start)*(I+1)/N,Radius),Color,Width);
        };
        Disk(R+10.f*Scale,Ink);
        Arc(0.,2.,R+6.f*Scale,Rim,1.5f*Scale);
        Arc(-golf::FollowLimit,0.,R,FLinearColor(.62f,.22f,.16f,1.f),11.f*Scale);
        Arc(0.,1.,R,FLinearColor(.27f,.45f,.29f,1.f),11.f*Scale);
        Arc(1.,golf::SwingLimit,R,FLinearColor(.73f,.19f,.13f,1.f),11.f*Scale);
        if(Active)Arc(0.,FMath::Max(0.f,Cursor),R,Gold,5.f*Scale);
        for(int I=0;I<=8;++I){
            const double U=I/8.;
            Segment(Pos(U,R-8.f*Scale),Pos(U,R+7.f*Scale),I==0||I==8?Green:FLinearColor(.77f,.82f,.71f,1.f),I==0||I==8?3.f*Scale:1.f*Scale);
        }
        double TargetCharge;
        if(Walker->PuttTargetCharge(TargetCharge))
            Segment(Pos(TargetCharge,R+9.f*Scale),Pos(TargetCharge,R+15.f*Scale),Green,2.f*Scale);
        if(Locked>=0.f)
            Segment(Pos(Locked,R-14.f*Scale),Pos(Locked,R+12.f*Scale),FLinearColor(1.f,.62f,.14f,1.f),2.5f*Scale);
        // Original golf-ball face, drawn in Canvas without external assets.
        Disk(43.f*Scale,FLinearColor(.79f,.82f,.77f,1.f));
        const float D=39.f*Scale;
        for(int J=-3;J<=3;++J)for(int I=-3;I<=3;++I){
            const FVector2D Offset((I*10.f+(J%2)*5.f)*Scale,J*9.f*Scale);
            if(Offset.SizeSquared()>D*D)continue;
            const FVector2D P=Center+Offset;
            Segment(P-FVector2D(2.f*Scale,0),P+FVector2D(2.f*Scale,0),FLinearColor(.57f,.62f,.57f,.85f),2.5f*Scale);
            Segment(P+FVector2D(-1.f*Scale,1.5f*Scale),P+FVector2D(1.f*Scale,1.5f*Scale),FLinearColor(.96f,.98f,.93f,1.f),1.f*Scale);
        }
        Segment(Pos(Cursor,R-19.f*Scale),Pos(Cursor,R+9.f*Scale),Active?Gold:Green,3.5f*Scale);
        const auto Label=[&](const FString& T,float PX,float PY,FLinearColor Color,float Size){
            float TW=0.f,TH=0.f;
            GetTextSize(T,TW,TH,nullptr,Size);
            DrawText(T,Color,PX-TW*.5f,PY,nullptr,Size);
        };
        Label(TEXT("100%"),Center.X,Center.Y-R-25.f*Scale,Green,.86f*Scale);
        Label(TEXT("SNAP"),Center.X,Center.Y+R+9.f*Scale,Green,.86f*Scale);
        const float Pace=Locked>=0.f?Locked:FMath::Max(0.f,Cursor);
        double FlatFeet;
        const FString Value=Walker->PuttMeter(Pace,FlatFeet)
            ? FString::Printf(TEXT("%.1f ft"),FlatFeet):FString::Printf(TEXT("%d%%"),FMath::RoundToInt(100.f*Pace));
        Label(Value,Center.X,Center.Y-9.f*Scale,Ink,1.05f*Scale);
        Label(!Active?TEXT("HOLD TO SWING"):Locked<0.f?TEXT("RELEASE FOR POWER"):Returning?TEXT("CLICK AT SNAP"):TEXT("POWER LOCKED"),
            Center.X,Center.Y+R+26.f*Scale,FLinearColor::White,.85f*Scale);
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
    TArray<FString> Captions;
    Walker->AddBroadcastCaption(Captions);
    if(!Captions.IsEmpty()){
        // The scorecard can extend off screen on a MacBook Air. Keep captions
        // in their own bottom-center panel rather than beneath its last row.
        const float CaptionRow=20.f*Scale, Pad=10.f*Scale;
        float Width=0.f;
        for(const FString& Line:Captions){
            float TW=0.f,TH=0.f;
            GetTextSize(Line,TW,TH,nullptr,Scale);
            Width=FMath::Max(Width,TW);
        }
        Width+=2.f*Pad;
        const float Height=CaptionRow*Captions.Num()+Pad;
        const float Left=(ScreenW-Width)*.5f, Top=ScreenH-Height-20.f*Scale;
        DrawRect(FLinearColor(.017f,.034f,.022f,.94f),Left,Top,Width,Height);
        for(int32 I=0; I<Captions.Num(); ++I)
            DrawText(Captions[I],I==0?FLinearColor(.93f,.86f,.55f):FLinearColor::White,
                Left+Pad,Top+Pad*.5f+I*CaptionRow,nullptr,Scale);
    }
}
