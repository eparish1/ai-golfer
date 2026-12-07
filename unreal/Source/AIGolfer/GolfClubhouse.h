#pragma once

namespace golf {
enum class ClubhousePage { Title, Courses, Loading };
enum class ClubhouseAction { None, Exit, Augusta, Pebble };
enum class ClubhouseCourse { Augusta, Pebble };

struct Clubhouse {
    ClubhousePage page=ClubhousePage::Title;
    ClubhouseCourse selected=ClubhouseCourse::Augusta;
    bool unavailable=false;

    void move(){
        if(page!=ClubhousePage::Courses)return;
        selected=selected==ClubhouseCourse::Augusta?ClubhouseCourse::Pebble:ClubhouseCourse::Augusta;
        unavailable=false;
    }
    void pick(ClubhouseCourse course){
        if(page!=ClubhousePage::Courses)return;
        selected=course;
        unavailable=false;
    }
    ClubhouseAction accept(bool ready){
        if(page==ClubhousePage::Title){
            page=ClubhousePage::Courses;
        }else if(page==ClubhousePage::Courses){
            unavailable=!ready;
            if(ready){
                page=ClubhousePage::Loading;
                return selected==ClubhouseCourse::Augusta?ClubhouseAction::Augusta:ClubhouseAction::Pebble;
            }
        }
        return ClubhouseAction::None;
    }
    ClubhouseAction back(){
        if(page==ClubhousePage::Courses){page=ClubhousePage::Title; unavailable=false;}
        else if(page==ClubhousePage::Title)return ClubhouseAction::Exit;
        return ClubhouseAction::None;
    }
    void loadFailed(){page=ClubhousePage::Courses; unavailable=true;}
};

struct MenuRect {
    float x,y,w,h;
    bool contains(float px,float py) const {return px>=x && px<x+w && py>=y && py<y+h;}
};

// One logical 1280x720 canvas for both the drawing and the pointer hit targets.
struct ClubhouseLayout {
    float scale,x,y;
    ClubhouseLayout(float w,float h)
        : scale(w/1280.f<h/720.f?w/1280.f:h/720.f),
          x((w-1280.f*scale)*.5f),y((h-720.f*scale)*.5f){}
    static constexpr MenuRect play{88,476,323,68}, exit{88,563,174,44};
    static constexpr MenuRect augusta{88,238,530,258}, pebble{662,238,530,258};
    static constexpr MenuRect back{88,540,170,60}, tee{890,540,302,60};
};
}
