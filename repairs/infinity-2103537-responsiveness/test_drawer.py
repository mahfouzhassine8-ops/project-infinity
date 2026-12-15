"""Compile both exact mouse handlers against a small control fixture."""
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path
here = Path(__file__).resolve().parent
name = 'xbmc/guilib/GUIControlGroupList.cpp'
pins = json.loads((here/'inputs.json').read_bytes())['native'][name]
fixture=r'''
#include <cassert>
#include <string>
#include <algorithm>
#include <vector>
enum {HORIZONTAL=0,ACTION_MOUSE_WHEEL_UP=1,ACTION_MOUSE_WHEEL_DOWN,ACTION_GESTURE_NOTIFY,ACTION_GESTURE_BEGIN,ACTION_GESTURE_PAN,ACTION_GESTURE_END,ACTION_GESTURE_ABORT,GUI_MSG_EXCLUSIVE_MOUSE,VERTICAL,WINDOW_HOME=10000};
enum EVENT_RESULT {EVENT_RESULT_UNHANDLED,EVENT_RESULT_HANDLED,EVENT_RESULT_PAN_VERTICAL};
struct CPoint{};
namespace MOUSE {struct CMouseEvent {int m_id;float m_offsetX=0,m_offsetY=0;};}
struct CGUIMessage{int sender;CGUIMessage(int,int s,int):sender(s){}};
struct CGUIControl{bool IsVisible(){return true;}};
struct Value{std::string s;std::string asString()const{return s;}};
struct Window{
 std::string open="true",motion="true"; bool loaded=true;
 Value GetProperty(std::string k){return {k=="Infinity.DrawerOpen"?open:motion};}
 Window& GetWindowManager(){return *this;}
 Window* GetWindow(int id){assert(id==WINDOW_HOME);return loaded?this:nullptr;}
} window;
struct CServiceBroker{static Window* GetGUI(){return &window;}};
#define CLAMP(x,a,b) std::clamp<float>(x,a,b)
struct CGUIControlGroupList{
 struct {float pos=0;float GetValue(){return pos;} void SetValue(float x){pos=x;}} m_scroller;
 CGUIControl row; std::vector<CGUIControl*> m_children{&row,&row,&row,&row};
 using ciControls=decltype(m_children)::const_iterator;
 int id=1198899,parent=11198,m_orientation=VERTICAL,exclusive=0;
 float m_totalSize=400,m_itemGap=0;
 int GetID(){return id;} int GetParentID(){return parent;}
 void SendWindowMessage(CGUIMessage& msg){exclusive=msg.sender;}
 float Size(CGUIControl* c=nullptr){return c?100:200;}
 void ScrollTo(float x){m_scroller.pos=x;} void SetInvalid(){}
 EVENT_RESULT OnMouseEvent(const CPoint&,const MOUSE::CMouseEvent&);
};
'''
main=r'''
int main(){
 CGUIControlGroupList c;
 auto run=[&](int op,float y=0){return c.OnMouseEvent({}, {op,0,y});};
 assert(run(ACTION_GESTURE_NOTIFY)==EXPECTED);
 c.id++; assert(!run(ACTION_GESTURE_NOTIFY)); c.id--;
 c.parent--;assert(!run(ACTION_GESTURE_NOTIFY));c.parent++;
 c.m_orientation=0;assert(!run(ACTION_GESTURE_NOTIFY));c.m_orientation=VERTICAL;
 c.m_totalSize=200;assert(!run(ACTION_GESTURE_NOTIFY));c.m_totalSize=400;
 window.loaded=false;assert(!run(ACTION_GESTURE_NOTIFY));window.loaded=true;
 window.open="";assert(!run(ACTION_GESTURE_NOTIFY));window.open="true";
 window.motion="false";assert(!run(ACTION_GESTURE_NOTIFY));window.motion="true";
 for (auto end : {ACTION_GESTURE_END,ACTION_GESTURE_ABORT}){
  assert(run(ACTION_GESTURE_BEGIN)&&c.exclusive==c.id);
  assert(run(ACTION_GESTURE_PAN,-125)&&c.m_scroller.pos==125);
  assert(run(ACTION_GESTURE_PAN,-200)&&c.m_scroller.pos==200);
  assert(run(ACTION_GESTURE_PAN,220)&&c.m_scroller.pos==0);
  assert(run(end)&&!c.exclusive);
 }
 assert(run(ACTION_MOUSE_WHEEL_DOWN)&&c.m_scroller.pos==100);
 assert(run(ACTION_MOUSE_WHEEL_UP)&&c.m_scroller.pos==0);
}
'''
with tempfile.TemporaryDirectory() as folder:
    f=Path(folder)/name
    f.parent.mkdir(parents=True)
    f.write_bytes((Path(sys.argv[1])/name).read_bytes())
    for stage in ('before','after'):
        if stage=='after':
            subprocess.run(['patch','-p1','--fuzz=0','--batch'], input=(here/'native.patch').read_bytes().split(b'--- a/xbmc/addons/')[0],cwd=folder,check=True)
        assert hashlib.sha256(f.read_bytes()).hexdigest()==pins[stage]
        text=f.read_text()
        body=text[text.index('EVENT_RESULT CGUIControlGroupList::OnMouseEvent'):].split('\n}',1)[0]+'\n}'
        for android in (True,False):
            exe=Path(folder)/'handler'
            expected='EVENT_RESULT_PAN_VERTICAL' if android and stage=='after' else 'EVENT_RESULT_UNHANDLED'
            subprocess.run(['g++','-std=c++17','-x','c++','-','-o',exe],input=(('#define TARGET_ANDROID 1\n' if android else '')+fixture+body+main.replace('EXPECTED',expected)).encode(),check=True)
            subprocess.run([exe],check=True)
            print(stage, 'Android' if android else 'other', expected,'and unchanged drag, bounds, wheel and release')
