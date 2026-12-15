"""Exercise the actual Home feed entry, old and new, with a private Kodi directory double."""
import copy
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
from urllib.parse import urlencode

here = Path(__file__).resolve().parent
src = Path(sys.argv[1]).resolve()
provider = src / 'assets/addons/plugin.infinity.latestreleases'
sys.path.insert(0,str(provider))
from identity import BASE, FEEDS, decode

class Item:
    def __init__(self, **kwargs):
        self.props = kwargs
    def setProperty(self,k,v):
        self.props[k]=v
    def __getattr__(self,k):
        return lambda *args: self.props.update({k:args})

class API:
    def __init__(self):
        self.calls = []
        self.props = {}
        self.enabled = True
        self.version = '6.test'
        self.section = 'movies'
        self.data = []
        self.resolved = None
        self.fail = False
    def getAddonInfo(self,k):
        return {'version':self.version,'profile':str(self.profile)}[k]
    def executeJSONRPC(self,payload):
        opts = json.loads(payload)
        assert opts['method']=='Files.GetDirectory'
        params=opts['params']
        self.calls.append(params)
        if self.fail:
            return '{"error":{}}'
        return json.dumps({'result':{'files':self.data[:params.get('limits',{}).get('end')],
                            'limits':{'total':len(self.data)}}})
    def setProperty(self,k,v):
        self.props[k]=v
    def addDirectoryItems(self,h,items,n):
        assert n==len(items) and h==5
        self.items=[(path,li.props,folder) for path,li,folder in items]
        return True
    def setResolvedUrl(self,h,success,item):
        assert success and h==5
        self.resolved=item.props['path']
    def endOfDirectory(self,h,cacheToDisc):
        assert h==5 and not cacheToDisc
    def setContent(self,h,c):
        self.content=c
    def addSortMethod(self,h,s):
        assert s==self.SORT_METHOD_NONE
    SORT_METHOD_NONE=0
    LOGINFO=1
    def log(self,s,level):
        self.last=json.loads(s.split('] ')[1])
        assert 'plugin://' not in s and 'Movie ' not in s
    def getCondVisibility(self,condition):
        assert condition=='System.AddonIsEnabled(plugin.video.umbrella)'
        return self.enabled

api=API()
sys.modules.update(xbmc=api,xbmcplugin=api,xbmcgui=SimpleNamespace(ListItem=Item,Window=lambda i:api),
                   xbmcaddon=SimpleNamespace(Addon=lambda name:api),
                   xbmcvfs=SimpleNamespace(translatePath=lambda p:str(api.temp if p=='special://temp/' else api.profile if p=='special://profile/' else p)))
def feed(section,n):
    rows=[]
    for i in range(1,n+1):
        movie=section=='movies'
        a=dict(action='play_Item' if movie else 'seasons',year='2026',tmdb=str(i),imdb='tt'+str(100000+i))
        a['title' if movie else 'tvshowtitle']='Movie '+str(i)
        a['meta' if movie else 'art']=json.dumps({'plot':'test'*285,'poster':'https://image.tmdb.org/t/p/w500/abc.jpg'})
        rows.append(dict(file='plugin://plugin.video.umbrella/?'+urlencode(a),title='Movie '+str(i),
                         uniqueid={'tmdb':str(i)},resume={'position':2,'total':22},art={'poster':'image://a/'},
                         cast=[{'name':'Example'}],filetype='file' if movie else 'directory'))
    return rows

def check(fn,section='movies',preview=True,reload=''):
    sys.argv=[BASE,'5','?action=feed&section='+section+'&reload='+reload+('&infinity_home=20' if preview else '')]
    api.items=None
    fn['run']()
    return api.items

def exercise(temp):
    api.temp=temp
    api.profile=temp/'user1'
    api.profile.mkdir()
    old=runpy.run_path(str(provider/'default.py'))
    new=runpy.run_path(str(here/'latest/default.py'))
    for section,n in [('movies',411),('tvshows',40)]:
        api.data=feed(section,n)
        start=time.perf_counter()
        expected=check(old,section,False)
        oldtime=time.perf_counter()-start
        original=api.calls[-1]
        start=time.perf_counter()
        now=check(new,section)
        elapsed=time.perf_counter()-start
        assert now==expected[:21] and len(expected)==n and not api.last['cache_hit']
        assert api.calls[-1]==dict(original,limits={'start':0,'end':21})
        assert original['directory']==FEEDS[section]+'&reload='
        calls=len(api.calls)
        start=time.perf_counter()
        assert check(new,section)==now and api.last['cache_hit'] and len(api.calls)==calls
        hit=time.perf_counter()-start
        print(section,n,'-> 21 returned, 20 displayed. CPU fixture ms original/cold/hit',
              round(oldtime*1000,1),round(elapsed*1000,1),round(hit*1000,1))
        assert check(new,section,False)==expected and api.calls[-1]==original
        route=decode(now[0][0])['route']
        assert route==api.data[0]['file']
        sys.argv=[BASE,'5','?'+now[0][0].split('?',1)[1]]
        new['run']()
        if section=='movies': assert api.resolved==route
        else: assert api.calls[-1]['directory']==route and 'limits' not in api.calls[-1] and api.content=='seasons'
    api.data=feed('movies',20)
    assert len(check(new,reload='1'))==20 and not api.last['cache_hit']
    cache=next(temp.glob('*-movies.json'))
    for kind in ('expired','future','oversize','corrupt','wrong-id'):
        raw=json.loads(cache.read_bytes())
        if kind=='expired':raw['created']-=601
        if kind=='future':raw['created']+=3600
        if kind=='wrong-id':
            raw['rows'][0]['uniqueid']['tmdb']='777'
            raw['digest']=hashlib.sha256(json.dumps(raw['rows'],sort_keys=True).encode()).hexdigest()
        cache.write_bytes({'oversize':b'0'*(2097153),'corrupt':b'-'}.get(kind,json.dumps(raw).encode()))
        assert len(check(new,reload='1'))==20 and not api.last['cache_hit']
    for mutate in ('version','settings','disabled','different profile'):
        if mutate=='version':api.version='6.other'
        if mutate=='settings': (api.profile/'settings.xml').write_text('<settings/>')
        if mutate=='disabled':api.enabled=False
        if mutate=='different profile':api.enabled=True;api.profile=temp/'user2'
        check(new,reload='1')
        assert not api.last["cache_hit"],mutate
    api.data=feed('movies',2)
    api.data[0]['file']+='&token=must-not-save'
    assert len(check(new,reload='2'))==2
    assert not any(b'must-not-save' in f.read_bytes() for f in temp.glob('*.json'))
    api.data[0]['file']='plugin://plugin.video.umbrella/?action=nextPage'
    assert check(new,reload='3')[0][0]==api.data[0]['file']
    api.data=[]
    assert check(new,reload='4')==[]
    api.fail=True
    try:check(new,reload='5')
    except RuntimeError:pass
    else:raise AssertionError('provider error hidden')
    api.fail=False
    print('Full directory, exact routes, identifiers, resume, overflow, reload, expiry, invalidation, privacy and error cases passed.')

with tempfile.TemporaryDirectory() as t:
    exercise(Path(t))
