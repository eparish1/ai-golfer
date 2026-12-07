#include "GolfClubhouseUI.h"
#include "GolfRoundSession.h"
#include "Components/InputComponent.h"
#include "Engine/Canvas.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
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

void AGolfClubhouseHUD::BeginPlay()
{
    Super::BeginPlay();
    if(IsRunningDedicatedServer())return;
    const FString Folder=FPaths::ProjectContentDir()/TEXT("Clubhouse");
    const auto Load=[&Folder](const TCHAR* Name)->UTexture2D*{
        const FString Path=Folder/Name;
        return IFileManager::Get().FileExists(*Path)?FImageUtils::ImportFileAsTexture2D(Path):nullptr;
    };
    TitleArt=Load(TEXT("first-light.jpg"));
    AugustaArt=Load(TEXT("augusta-card.jpg"));
    PebbleArt=Load(TEXT("pebble-card.jpg"));
}

void AGolfClubhouseHUD::DrawHUD()
{
    Super::DrawHUD();
    const auto* Controller=Cast<AGolfClubhouseController>(PlayerOwner);
    if(!Controller || !Canvas || Canvas->SizeX<=0 || Canvas->SizeY<=0)return;
    using namespace golf;
    const ClubhouseLayout L(Canvas->SizeX,Canvas->SizeY);
    const auto& M=Controller->Menu();
    const FLinearColor Gold(.81f,.59f,.30f), Ivory(.92f,.89f,.80f), Soft(.44f,.54f,.48f);
    const FLinearColor Ink(.009f,.022f,.018f), Panel(.018f,.037f,.030f), Hover(.035f,.065f,.053f);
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
    const auto Art=[&](UTexture2D* Image,MenuRect R){
        if(Image)DrawTexture(Image,L.x+R.x*L.scale,L.y+R.y*L.scale,R.w*L.scale,R.h*L.scale,
            0,0,1,1,FLinearColor::White,BLEND_Opaque,1.f,false,0.f,FVector2D::ZeroVector);
    };
    const auto Button=[&](MenuRect R,const TCHAR* S,bool bPrimary,bool bEnabled=true){
        const bool bOver=R.contains(MouseX,MouseY);
        const bool bGold=bPrimary && bEnabled;
        Box(R,bGold?(bOver?Ivory:Gold):(bOver?Hover:Panel));
        if(!bGold)Box({R.x,R.y,2,R.h},bOver?Gold:Soft);
        Label(S,R.x+18,R.y+R.h*.5f-11,1.27f,bGold?Ink:Ivory);
    };
    DrawRect(Ink,0,0,Canvas->SizeX,Canvas->SizeY);
    if(M.page==ClubhousePage::Title)Art(TitleArt.Get(),{0,0,1280,720});
    Line(72,89,1208,89,FLinearColor(.26f,.24f,.15f));
    Line(72,643,1208,643,FLinearColor(.26f,.24f,.15f));
    Box({72,55,25,2},Gold);
    Label(TEXT("A I   G O L F E R    /    C L U B H O U S E"),110,45,1.0f,Gold);
    Label(TEXT("01  /  PLAY"),1116,45,1.0f,Ivory);

    if(M.page==ClubhousePage::Title){
        if(!TitleArt){
            Label(TEXT("AI GOLFER"),67,196,5.4f,Ivory);
            Line(935,435,935,226,Gold,2.f);
            Line(935,226,1025,252,Gold,2.f);
            Line(1025,252,935,280,Gold,2.f);
        }
        Label(TEXT("THE CLUBHOUSE"),74,167,1.12f,Gold);
        Label(TEXT("Two courses. The first tee is yours."),74,350,1.46f,Ivory);
        Button(L.play,TEXT("Stroke Play     >"),true);
        Button(L.exit,TEXT("Quit"),false);
        Label(TEXT("ENTER   Stroke Play     /     ESC   Quit"),74,667,1.02f,Ivory);
        Label(TEXT("THE FIRST TEE"),1060,667,1.02f,Ivory);
        return;
    }

    Label(TEXT("Choose your course"),69,108,3.46f,Ivory);
    Label(TEXT("STROKE PLAY    /    SOLO ROUND    /    18 HOLES"),74,170,1.02f,Gold);
    const auto Card=[&](MenuRect R,bool bPebble,bool bReady){
        const bool bSelected=(M.selected==ClubhouseCourse::Pebble)==bPebble;
        const bool bOver=R.contains(MouseX,MouseY);
        const FLinearColor Edge=bSelected?Gold:bOver?Soft:Panel;
        Box(R,bSelected?Hover:Panel);
        const MenuRect Banner{R.x+2,R.y+2,R.w-4,176};
        Box(Banner,bPebble?FLinearColor(.027f,.11f,.12f):FLinearColor(.048f,.12f,.065f));
        Art(bPebble?PebbleArt.Get():AugustaArt.Get(),Banner);
        Box({R.x,R.y,R.w,bSelected?3.f:1.f},Edge);
        Box({R.x,R.y+R.h-1,R.w,1},Edge);
        Box({R.x,R.y,1,R.h},Edge);
        Box({R.x+R.w-1,R.y,1,R.h},Edge);
        Box({R.x+18,R.y+15,49,26},Ink);
        Label(bPebble?TEXT("02"):TEXT("01"),R.x+32,R.y+19,1.f,Gold);
        Label(bPebble?TEXT("CALIFORNIA   /   PACIFIC COAST"):TEXT("GEORGIA   /   PINE COUNTRY"),
            R.x+20,R.y+188,1.f,Gold);
        Label(bPebble?TEXT("Pebble Beach"):TEXT("Augusta National"),R.x+19,R.y+214,2.1f,Ivory);
        Label(bPebble?TEXT("Clifftop tees and ocean-side approaches."):TEXT("Pine-lined fairways and Sunday pins."),
            R.x+20,R.y+257,1.09f,Soft);
        Label(bReady?TEXT("READY TO PLAY"):TEXT("COURSE NOT INSTALLED"),R.x+20,R.y+284,.90f,bReady?Gold:Soft);
    };
    Card(L.augusta,false,Controller->bAugustaReady);
    Card(L.pebble,true,Controller->bPebbleReady);
    if(M.page==ClubhousePage::Loading){
        Label(TEXT("Loading the first tee..."),74,554,1.7f,Gold);
    }else{
        const bool bReady=M.selected==ClubhouseCourse::Pebble?Controller->bPebbleReady:Controller->bAugustaReady;
        Button(L.back,TEXT("<   Back"),false);
        Button(L.tee,bReady?TEXT("Tee Off     >"):TEXT("Course unavailable"),true,bReady);
        if(!bReady)
            Label(M.selected==ClubhouseCourse::Pebble
                ?TEXT("Install: bash scripts/play-golf.sh --install pebble")
                :TEXT("Install: bash scripts/play-golf.sh --install augusta"),74,614,1.06f,Gold);
        else if(M.unavailable)
            Label(TEXT("Couldn't load the course. Try Tee Off again."),74,614,1.06f,Gold);
    }
    Label(TEXT("ARROWS   Choose     /     ENTER   Confirm     /     ESC   Back"),74,666,1.f,Soft);
}
