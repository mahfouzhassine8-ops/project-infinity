"""Exercise the selected Android predicates and 541 hit logic with the signed Home geometry."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
tree, old, new, data = map(Path, sys.argv[1:])
gui = 'xbmc/guilib/GUIBaseContainer.cpp'
pair = json.loads((here/'inputs.json').read_bytes())['native'][gui]
for src, k in [(old, 'before'), (new, 'after')]:
    assert hashlib.sha256((src/gui).read_bytes()).hexdigest() == pair[k]
home = ET.parse(data/'assets/addons/skin.infinity.diggz/unified/Home.xml')
control, = home.findall('.//control[@type="wraplist"][@id="9000"]')
assert control.findtext('focusposition') == '1' and control.findtext('orientation') == 'horizontal'
assert control.find('itemlayout').attrib == control.find('focusedlayout').attrib
tabs = control.findall('content/item')
assert [x.findtext("property[@name='section']") for x in tabs[:2]] == ['movies','tvshows']
for i, menu in enumerate(('movieNavigator', 'tvNavigator')):
    assert sum('action='+menu in (n.text or '') for n in tabs[i].findall('onclick')) == 1
width = 2520 * float(control.findtext('height').strip('%')) / 100 * float(control.find('itemlayout').get('aspectratio'))
assert 304 < width < 307
s = (new/gui).read_text()
click = s[s.index('    // A wraplist'):].split('#endif')[0]
cold = s[s.index('      // An empty wraplist'):].split('#endif')[0]
wrap = (tree/'xbmc/guilib/GUIWrappingListContainer.cpp').read_text()
legacy = wrap.split('bool CGUIWrappingListContainer::SelectItemFromPoint(const CPoint &point)\n{')[1].split('\n}')[0]
fixture = r'''
#include <cassert>
#include <cmath>
#include <string>
#include <algorithm>
using namespace std;
struct CPoint {
 float x,y;
 CPoint(float a=0,float b=0):x(a),y(b){}
 CPoint operator-(CPoint b)const{return {x-b.x,y-b.y};}
};
enum {WINDOW_HOME=10000,ACTION_MOUSE_LEFT_CLICK=1,HORIZONTAL=1,VERTICAL=2,GUICONTAINER_WRAPLIST=3,EVENT_RESULT_HANDLED=4};
struct Item {
 string section;
 Item GetProperty(string)const{return *this;}
 string asString()const{return section;}
} one{"movies"}, two{"tvshows"};
struct Layout {float width=WIDTH;float Size(int o)const{return o==1?width:189;}} layout;
struct View {
 Item *items[2]{&one,&two};
 size_t size()const{return 2;}
 Item* operator[](int i){return items[i];}
} m_items;
struct Scroller {float value=0;float GetValue()const{return value;}};
struct Harness {
 int parent=WINDOW_HOME,id=9000,ControlType=3,m_orientation=1,offset=0,clicked=-1,calls=0;
 int GetID(){return id;} int GetParentID(){return parent;}
 int GetOffset(){return offset;} int GetCursor(){return 1;}
 float m_width=1080,m_height=189,m_posX=0,m_posY=957.6,m_analogScrollCount=0;
 bool m_gestureActive=false;
 Layout *m_layout=&layout,*m_focusedLayout=&layout;
 CPoint m_renderOffset;
 Scroller m_scroller;
 bool InsideLayout(Layout* l,CPoint p){return p.y<=l->Size(VERTICAL);}
 void ScrollToOffset(int n){offset=n;}
 void Scroll(int n){offset+=n;}
 void SelectItem(int i){offset=i-1;m_scroller.value=offset*layout.width;}
 int selection(){return ((offset+1)%10+10)%10;}
 void OnClick(int){clicked=selection();calls++;}
 bool hover(CPoint point){LEGACY}
 void initial(bool current=false){COLD}
 int tap(CPoint point,int action=1){struct Event{int m_id;} event{action};CLICK
 return 0;}
};
int main(){
 Harness old;
 assert(old.selection()==1);
 old.SelectItem(0);
 for(int x: {787,829}){
   assert(old.hover({float(x),106}));old.OnClick(1);assert(old.clicked==0);
   Harness h;h.initial();assert(h.selection()==0);
   assert(h.tap({float(x),1065})==4 && h.calls==1 && h.clicked==1);
 }
 Harness t;t.initial(true);assert(t.selection()==1);
 t.tap({164,1065});assert(t.clicked==0);
 for (int offset=-10;offset<=10;++offset)
  for(float portion: {0.f,0.25f,0.5f,0.75f}){
   for(int x=1;x<1080;x+=17){
    Harness h;h.offset=offset;h.m_scroller.value=(offset+portion)*layout.width;
    int expected=int(floor((x+h.m_scroller.value)/layout.width));
    h.tap({float(x),1065});assert(h.calls==1 && h.clicked==((expected%10)+10)%10);
   }
  }
 Harness q;q.id=8101;q.initial();assert(q.selection()==1 && !q.tap({802,1065}));
 q.id=9000;q.parent=10025;assert(!q.tap({802,1065}));
 q.parent=10000;assert(!q.tap({802,1065},2));
 q.m_gestureActive=true;q.tap({802,1065});q.m_gestureActive=false;
 q.tap({-1,1065});q.tap({1080,1065});q.tap({790,954});q.m_layout=nullptr;q.tap({802,1065});
 assert(q.calls==0);
}
'''.replace('WIDTH',str(width)+'f').replace('LEGACY',legacy).replace('COLD',cold).replace('CLICK\n return',click+'\n return')
with tempfile.TemporaryDirectory() as t:
    exe=Path(t)/'tabs'
    subprocess.run(['g++','-std=c++17','-x','c++','-','-o',exe],input=fixture.encode(),check=True)
    subprocess.run([exe],check=True)
print('Reproduced both 541 taps opening Movies. Corrected taps select TV once. Cold focus, restore, 5376 rendered slot cases, inactive controls, invalid hits and gestures passed.')
