#include "GolfClubhouseUI.h"
#include "GolfRoundSession.h"
#include "Components/InputComponent.h"
#include "Engine/Canvas.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "TimerManager.h"

namespace {
constexpr const TCHAR* EntryAugusta=TEXT("/Game/Maps/AugustaFrontNine");
constexpr const TCHAR* EntryPebble=TEXT("/Game/Maps/PebbleBeachFrontNine");

bool NinePresent(const TCHAR* Map,const TCHAR* DataDir)
{
    const FString Data=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()/TEXT("../data/unreal")/DataDir);
    return FPackageName::DoesPackageExist(Map,nullptr,false)
        && IFileManager::Get().FileSize(*(Data/TEXT("landscape.json")))>0
        && IFileManager::Get().FileSize(*(Data/TEXT("play_surface.bin")))>=29;
}
}

void AGolfClubhouseController::BeginPlay()
{
    Super::BeginPlay();
    if(!IsLocalController())return;
    UseMenuInput();
    RefreshCourses();
}

void AGolfClubhouseController::UseMenuInput()
{
    bShowMouseCursor=true;
    FInputModeGameAndUI Input;
    Input.SetHideCursorDuringCapture(false);
    Input.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    SetInputMode(Input);
}

void AGolfClubhouseController::SetupInputComponent()
{
    Super::SetupInputComponent();
    InputComponent->BindKey(EKeys::Enter,IE_Pressed,this,&AGolfClubhouseController::Accept);
    InputComponent->BindKey(EKeys::Gamepad_FaceButton_Bottom,IE_Pressed,this,&AGolfClubhouseController::Accept);
    InputComponent->BindKey(EKeys::Escape,IE_Pressed,this,&AGolfClubhouseController::Back);
    InputComponent->BindKey(EKeys::Gamepad_FaceButton_Right,IE_Pressed,this,&AGolfClubhouseController::Back);
    for(const FKey& Key : {EKeys::Left,EKeys::Right,EKeys::Up,EKeys::Down,EKeys::Tab,
        EKeys::Gamepad_DPad_Left,EKeys::Gamepad_DPad_Right})
        InputComponent->BindKey(Key,IE_Pressed,this,&AGolfClubhouseController::Move);
    InputComponent->BindKey(EKeys::LeftMouseButton,IE_Released,this,&AGolfClubhouseController::Click);
}

void AGolfClubhouseController::RefreshCourses()
{
    const bool bSmooth=NinePresent(TEXT("/Game/Maps/AugustaBackNineSmooth"),TEXT("back-nine-smooth"));
    bOriginalBack=!bSmooth && NinePresent(TEXT("/Game/Maps/AugustaBackNine"),TEXT("back-nine"));
    bAugustaReady=(bSmooth || bOriginalBack) && NinePresent(EntryAugusta,TEXT("front-nine"));
    bPebbleReady=NinePresent(EntryPebble,TEXT("pebble-front-nine"))
        && NinePresent(TEXT("/Game/Maps/PebbleBeachBackNine"),TEXT("pebble-back-nine"));
}

void AGolfClubhouseController::Accept()
{
    RefreshCourses();
    const auto Action=State.accept(State.selected==golf::ClubhouseCourse::Augusta?bAugustaReady:bPebbleReady);
    if(Action==golf::ClubhouseAction::Augusta || Action==golf::ClubhouseAction::Pebble)
        StartRound(Action==golf::ClubhouseAction::Pebble);
}

void AGolfClubhouseController::Back()
{
    if(State.back()==golf::ClubhouseAction::Exit)
        UKismetSystemLibrary::QuitGame(this,this,EQuitPreference::Quit,false);
}

void AGolfClubhouseController::Move(){State.move();}

void AGolfClubhouseController::Click()
{
    float X,Y;
    int32 W,H;
    GetViewportSize(W,H);
    if(W<=0 || H<=0 || !GetMousePosition(X,Y))return;
    const golf::ClubhouseLayout L(W,H);
    X=(X-L.x)/L.scale; Y=(Y-L.y)/L.scale;
    using namespace golf;
    if(State.page==ClubhousePage::Title){
        if(L.play.contains(X,Y))Accept();
        else if(L.exit.contains(X,Y))Back();
    }else if(State.page==ClubhousePage::Courses){
        if(L.augusta.contains(X,Y))State.pick(ClubhouseCourse::Augusta);
        else if(L.pebble.contains(X,Y))State.pick(ClubhouseCourse::Pebble);
        else if(L.back.contains(X,Y))Back();
        else if(L.tee.contains(X,Y))Accept();
    }
}

void AGolfClubhouseController::StartRound(bool bPebble)
{
    auto* Instance=GetWorld()->GetGameInstance();
    auto* Session=Instance?Instance->GetSubsystem<UGolfRoundSession>():nullptr;
    if(!Session){RecoverTravel();return;}
    Session->Card={};
    Session->bPebble=bPebble;
    Session->bResetAtFrontTee=false;
    Session->bFromClubhouse=true;
    Session->bUseOriginalBack=!bPebble && bOriginalBack;
    bShowMouseCursor=false;
    SetInputMode(FInputModeGameOnly());
    GetWorldTimerManager().SetTimer(TravelTimeout,this,&AGolfClubhouseController::RecoverTravel,8.f,false);
    UGameplayStatics::OpenLevel(this,FName(bPebble?EntryPebble:EntryAugusta),true);
}

void AGolfClubhouseController::RecoverTravel()
{
    if(auto* Instance=GetWorld()->GetGameInstance())
        if(auto* Session=Instance->GetSubsystem<UGolfRoundSession>())
            Session->bFromClubhouse=false;
    State.loadFailed();
    UseMenuInput();
}

void AGolfClubhouseHUD::DrawHUD()
{
    Super::DrawHUD();
    const auto* Controller=Cast<AGolfClubhouseController>(PlayerOwner);
    if(!Controller || !Canvas || Canvas->SizeX<=0 || Canvas->SizeY<=0)return;
    using namespace golf;
    const ClubhouseLayout L(Canvas->SizeX,Canvas->SizeY);
    const auto& M=Controller->Menu();
    const FLinearColor Gold(.91f,.73f,.42f), Ivory(.96f,.93f,.85f), Soft(.65f,.76f,.68f);
    const FLinearColor Ink(.035f,.10f,.078f), Selected(.13f,.23f,.18f);
    float MouseX=-1, MouseY=-1;
    Controller->GetMousePosition(MouseX,MouseY);
    MouseX=(MouseX-L.x)/L.scale; MouseY=(MouseY-L.y)/L.scale;
    const auto Box=[&](MenuRect R,FLinearColor C){
        DrawRect(C,L.x+R.x*L.scale,L.y+R.y*L.scale,R.w*L.scale,R.h*L.scale);
    };
    const auto Line=[&](float X,float Y,float U,float V,FLinearColor C,float Thickness=1.f){
        DrawLine(L.x+X*L.scale,L.y+Y*L.scale,L.x+U*L.scale,L.y+V*L.scale,C,Thickness*L.scale);
    };
    const auto Label=[&](const TCHAR* S,float X,float Y,float Size,FLinearColor C){
        DrawText(S,C,L.x+X*L.scale,L.y+Y*L.scale,nullptr,Size*L.scale);
    };
    const auto Button=[&](MenuRect R,const TCHAR* S,bool bPrimary,bool bEnabled=true){
        const bool bOver=R.contains(MouseX,MouseY);
        Box(R,bPrimary && bEnabled?(bOver?Ivory:Gold):(bOver?Selected:Ink));
        if(!bPrimary || !bEnabled)Box({R.x,R.y,R.w,1},bOver?Gold:Soft);
        Label(S,R.x+19,R.y+R.h*.5f-12,1.32f,bPrimary && bEnabled?Ink:Ivory);
    };
    // Flat canvas graphics only: no course meshes, render targets, or scene captures.
    DrawRect(Ink,0,0,Canvas->SizeX,Canvas->SizeY);
    for(int I=0;I<30;++I)
        Box({0,I*24.f,1280,24},FLinearColor::LerpUsingHSV(FLinearColor(.075f,.17f,.124f),Ink,I/29.f));
    Box({88,57,33,2},Gold);
    Label(TEXT("AI GOLFER   /   THE CLUBHOUSE"),133,46,1.24f,Gold);
    Line(88,91,1192,91,Soft);
    Line(88,649,1192,649,Soft);

    const auto Contours=[&](float X,float Y,float Stretch,FLinearColor Tint,bool bCoast){
        for(int Ring=1;Ring<=9;++Ring){
            float Px=0,Py=0;
            for(int I=0;I<=48;++I){
                const float A=I*(2.f*PI/48.f);
                const float R=Ring*(1.f+.13f*FMath::Sin(A*3.f+Ring*.18f)
                    +.09f*FMath::Cos(A*2.f-Ring*.22f));
                const float U=X+FMath::Cos(A)*R*Stretch,
                            V=Y+FMath::Sin(A)*R*Stretch*(bCoast?.39f:.53f);
                if(I>0)Line(Px,Py,U,V,Tint);
                Px=U; Py=V;
            }
        }
    };
    if(M.page==ClubhousePage::Title){
        Contours(903,360,24,FLinearColor(.24f,.40f,.29f),false);
        Contours(961,309,14,FLinearColor(.33f,.46f,.32f),true);
        Line(931,412,931,252,Ivory,2.f);
        Line(931,252,1006,275,Gold,2.5f);
        Line(1006,275,931,301,Gold,2.5f);
        Line(908,417,954,417,Gold);
        Label(TEXT("THE ROUND BEGINS HERE"),88,162,1.28f,Gold);
        Label(TEXT("AI Golfer"),84,198,5.75f,Ivory);
        Label(TEXT("From pine corridors to the Pacific coast."),88,338,1.55f,Soft);
        Button(L.play,TEXT("Stroke Play   >"),true);
        Button(L.exit,TEXT("Quit"),false);
        Label(TEXT("ENTER   Stroke Play       ESC   Quit"),88,669,1.f,Soft);
        return;
    }

    Label(TEXT("Choose your course"),86,119,3.55f,Ivory);
    Label(TEXT("Stroke Play   /   Solo round   /   18 holes"),90,190,1.35f,Soft);
    const auto Card=[&](MenuRect R,bool bPebble,bool bReady){
        const bool bSelected=(M.selected==ClubhouseCourse::Pebble)==bPebble;
        const FLinearColor Tint=bPebble?FLinearColor(.31f,.61f,.60f):FLinearColor(.43f,.61f,.38f);
        Box(R,bSelected?Selected:Ink);
        Box({R.x,R.y,R.w,bSelected?3.f:1.f},bSelected?Gold:Tint);
        Box({R.x+1,R.y+4,R.w-2,111},bPebble?FLinearColor(.06f,.22f,.235f):FLinearColor(.096f,.24f,.15f));
        Contours(R.x+R.w-188,R.y+62,11,Tint,bPebble);
        Label(bPebble?TEXT("CALIFORNIA  /  PACIFIC COAST"):TEXT("GEORGIA  /  PINE COUNTRY"),R.x+22,R.y+20,1.f,Ivory);
        Label(bPebble?TEXT("Pebble Beach"):TEXT("Augusta National"),R.x+22,R.y+130,2.18f,Ivory);
        Label(bPebble?TEXT("Clifftop tees and ocean-side approaches."):TEXT("Pine-lined fairways and Sunday pins."),
            R.x+22,R.y+183,1.14f,Soft);
        Label(bReady?TEXT("18 HOLES    /    READY"):TEXT("COURSE NOT INSTALLED"),R.x+22,R.y+223,1.f,bReady?Gold:Soft);
    };
    Card(L.augusta,false,Controller->bAugustaReady);
    Card(L.pebble,true,Controller->bPebbleReady);
    if(M.page==ClubhousePage::Loading){
        Label(TEXT("Loading the first tee..."),90,552,1.7f,Gold);
    }else{
        const bool bReady=M.selected==ClubhouseCourse::Pebble?Controller->bPebbleReady:Controller->bAugustaReady;
        Button(L.back,TEXT("<   Back"),false);
        Button(L.tee,bReady?TEXT("Tee Off   >"):TEXT("Course unavailable"),true,bReady);
        if(!bReady)
            Label(M.selected==ClubhouseCourse::Pebble
                ?TEXT("Install: bash scripts/play-golf.sh --install pebble")
                :TEXT("Install: bash scripts/play-golf.sh --install augusta"),90,613,1.16f,Gold);
        else if(M.unavailable)
            Label(TEXT("Couldn't load the course. Try Tee Off again."),90,613,1.16f,Gold);
    }
    Label(TEXT("ARROWS   Choose       ENTER   Confirm       ESC   Back"),88,669,1.f,Soft);
}
