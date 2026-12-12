"""Focused executable excerpts. Does not build the app, replace libraries or start Kodi."""
import re
from pathlib import Path
import subprocess
import sys
import tempfile
from stage import stage, PINS


def texture(root, changed):
    header = (root/'guilib/TextureManager.h').read_text()
    body = (root/'guilib/TextureManager.cpp').read_text()
    expression = re.search(r'\(maxMemoryUsage / 11\) \* 12, (pMap->[^,]+),',body)[1]
    classes=header[header.index('class CTexture;'):header.index('class CGUITextureManager')]
    constructors=body[body.index('CTextureArray::CTextureArray('):body.index('void CTextureArray::Add')]
    methods=body[body.index('CTextureMap::CTextureMap('):body.index('void CTextureMap::Dump')]
    return '''
#include <cstdint>
#include <type_traits>
#include <string>
#include <vector>
#include <memory>
#include <cassert>
''' + classes + constructors + methods + '''
void CTextureMap::FreeTexture(){ m_texture.Reset(); } // no GPU in this test
struct Probe: CTextureMap {
  void seed(){ m_texture.m_textures.resize(12); }
  unsigned refs() const {return m_referenceCount;}
};
int main() {
  for(bool exceeded : {false,true}) {
    Probe map;
    map.seed();
    auto* pMap=&map;
    if (exceeded) {
      auto logged = ''' +expression+ ''';
      static_assert(std::is_same_v<decltype(logged), unsigned int>);
      assert(logged==12);
    }
    const auto& returned = pMap->GetTexture();
    assert(returned.size()==12);
    bool leak = exceeded && ''' + ('false' if changed else 'true') + ''';
    assert(map.refs()==(leak?2:1));
    bool released=pMap->Release();
    assert(released==!leak);
    assert(map.refs()==(leak?1:0));
  }
}
'''


def startup(root):
    code=(root/'application/Application.cpp').read_text()
    submissions=re.findall(r'\[(?:&databaseManager, event|&guiFontManager, event|event, &incompatibleAddons)\]\(\) \{.*?event->Set\(\);\s*\}',code,re.S)
    if len(submissions)!=3 or 'SubmitForCheckpoint("native_databases", "database-initialization"' not in code:
        raise ValueError('The three signed startup jobs must retain the event')
    declaration = re.search(r'auto event = std::make_shared<CEvent>\(true\);',code)[0]
    # Keep the real 520 CEvent::Set and stop immediately after notify. Check
    # lifetime after the initialization thread has released its last reference.
    body=(root/'threads/Event.cpp').read_text()
    assert body.count('actualCv.notifyAll();')==1
    body=body.replace('actualCv.notifyAll();','actualCv.notifyAll(); reached.set_value(); go.get_future().wait();')
    return '''
#include <future>
#include <cassert>
#include <thread>
#include <functional>
std::promise<void> reached, go;
'''+body+'''
struct Init { void Initialize(){} };
struct Services {
  static Services GetRepositoryUpdater(){return {};}
  static Services GetAddonMgr(){return {};}
  bool CheckForUpdates(){return false;}
  void Await(){}
  int MigrateAddons(){return 7;}
};
using CServiceBroker = Services;
int main(){
  Init databaseManager, guiFontManager;
  int incompatibleAddons=0;
  '''+declaration+'''
  std::weak_ptr<CEvent> alive=event;
  for(int i=0;i<3;i++){
    reached=std::promise<void>(); go=std::promise<void>();
    if(i) event->Reset();
    assert(!event->Signaled());
    std::function<void()> job;
    '''+'\n'.join('if(i==%d) job='%i+s+';' for i,s in enumerate(submissions))+'''
    std::thread worker(std::move(job));
    reached.get_future().wait();
    assert(event->Wait(std::chrono::milliseconds(20)));
    if(i==2) event.reset();
    assert(!alive.expired());
    go.set_value();
    worker.join();
  }
  assert(alive.expired() && incompatibleAddons==7);
}
'''


def run(source, manifest):
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        staged = root/'staged'
        stage(source,manifest,staged)
        try:
            stage(staged,manifest,root/'second')
        except ValueError as exc:
            assert 'modified' in str(exc)
        else:
            raise AssertionError('Stale input was accepted')
        for name, text in [('before',texture(source/'xbmc',False)),
                           ('after',texture(staged/'xbmc',True)), ('startup',startup(staged/'xbmc'))]:
            file = root/(name+'.cpp')
            file.write_text(text)
            args=['g++','-std=c++17','-DTARGET_POSIX','-pthread','-O1','-I'+str(staged/'xbmc'),
                  '-I'+str(staged/'xbmc/threads'),str(file),'-o',str(root/name)]
            if name=='startup':
                args.append(str(staged/'xbmc/platform/posix/threads/RecursiveMutex.cpp'))
            subprocess.run(args,check=True)
            subprocess.run([str(root/name)],timeout=10,check=True)
            print('PASS',name)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
