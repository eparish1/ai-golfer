#include "GolfClubhouse.h"
#include <cassert>
#include <initializer_list>

int main(){
    using namespace golf;
    Clubhouse menu;
    assert(menu.back()==ClubhouseAction::Exit);
    assert(menu.accept(false)==ClubhouseAction::None && menu.page==ClubhousePage::Courses);
    assert(menu.accept(false)==ClubhouseAction::None && menu.unavailable);
    menu.move();
    assert(menu.selected==ClubhouseCourse::Pebble && !menu.unavailable);
    assert(menu.accept(true)==ClubhouseAction::Pebble && menu.page==ClubhousePage::Loading);
    menu.pick(ClubhouseCourse::Augusta);
    assert(menu.back()==ClubhouseAction::None && menu.selected==ClubhouseCourse::Pebble);
    assert(menu.accept(true)==ClubhouseAction::None);
    menu.loadFailed();
    assert(menu.page==ClubhousePage::Courses && menu.unavailable);
    menu.pick(ClubhouseCourse::Augusta);
    assert(!menu.unavailable);
    assert(menu.back()==ClubhouseAction::None && menu.page==ClubhousePage::Title);
    menu.accept(true);
    assert(menu.accept(true)==ClubhouseAction::Augusta);
    for(auto viewport : {ClubhouseLayout(1280,720),ClubhouseLayout(960,540),
                         ClubhouseLayout(1280,800),ClubhouseLayout(1728,720)}){
        for(auto hit : {viewport.play,viewport.exit,viewport.augusta,
                         viewport.pebble,viewport.back,viewport.tee}){
            const auto cx=viewport.x+viewport.scale*(hit.x+hit.w*.5f);
            const auto cy=viewport.y+viewport.scale*(hit.y+hit.h*.5f);
            assert(hit.contains((cx-viewport.x)/viewport.scale,(cy-viewport.y)/viewport.scale));
            assert(!hit.contains(hit.x-1,hit.y+hit.h*.5f));
        }
    }
    assert(!ClubhouseLayout::augusta.contains(680,300));
    assert(!ClubhouseLayout::pebble.contains(90,300));
}
