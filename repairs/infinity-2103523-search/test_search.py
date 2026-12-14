"""Run with the staged Search inputs and pinned provider source directories. No device."""
import ast
import json
from pathlib import Path
import shutil
import sys
import tempfile
import types
from types import SimpleNamespace as NS
import urllib.parse as url
import zipfile

from stage import REGISTRY, ROOT, SEARCH, digest, stage

OTAKU, TOONS, ABS = ids = ['plugin.video.'+s for s in ('otaku','watchnixtoons2','absolution')]
CURRENT = dict(zip(ids, ('5.3.6','0.14.25','4.4.2')))
QUERY = 'QA + 100% & café / 2? = #1'


def sources(apk, fixtures, work):
    diff = stage(apk, work)
    assert set(diff) == {ROOT+REGISTRY, ROOT+SEARCH}
    with zipfile.ZipFile(apk) as z:
        before = json.loads(z.read(ROOT+REGISTRY))
        for name in ('provider_inventory.py','provider_capabilities.py','saved_navigation.py',
                     'native_search_compatibility.py','structural_search.py',
                     'MODE-CLASS-SEARCH-POLICY.json','SEARCH-STRUCTURES.json'):
            (work/name).write_bytes(z.read(ROOT+name))
    data = json.loads((work/REGISTRY).read_bytes())
    assert {**data, **{k:data[k][:-3] for k in ('contracts','provenance')}} == before
    assert len(data['contracts']) == 10
    for i in (4,5,7,8,9):
        spec, origin = (data[k][i] for k in ('contracts','provenance'))
        root = fixtures/origin['version']
        assert spec['operations'] == ['search']
        assert set(spec['sources']) == set(spec['exact_sources'])
        assert {n: digest((root/n).read_bytes()) for n in origin['raw_sha256']} == origin['raw_sha256']
        for name, pin in spec['exact_sources'].items():
            assert origin['raw_sha256'][name] == pin
    print(json.dumps(diff, sort_keys=True))
    return data


class Host:
    def __init__(self, work, fixtures):
        self.work = work
        self.roots = {aid:fixtures/v for aid,v in CURRENT.items()}
        self.profile = work.parent/'test-profile'
        self.disabled = set()
        self.props = {'Infinity.Search.Protocol':'1'}
        self.events, self.items = [], []
        self.progress_cancel = False
        self.callback = None
        for name in ('xbmc','xbmcgui','xbmcaddon','xbmcplugin','xbmcvfs','resume_hub','common','title_metadata'):
            sys.modules[name] = types.ModuleType(name)
        import xbmc, xbmcgui, xbmcaddon, xbmcplugin, xbmcvfs, common, title_metadata
        common.persistence_scope = None
        title_metadata.trailer_route = lambda _: None
        xbmc.Monitor = type('Monitor',(),{'abortRequested':lambda _:False})
        xbmc.executeJSONRPC = self.rpc
        xbmc.getCondVisibility = lambda test: any(test=='System.AddonIsEnabled('+a+')'
                                                 for a in self.roots if a not in self.disabled)
        xbmcvfs.translatePath = lambda s: str(self.profile) if s=='special://profile' else s
        xbmcgui.Window = lambda _: self
        xbmcgui.DialogProgress = lambda: NS(create=noop,close=noop,update=noop,iscanceled=lambda:self.progress_cancel)
        xbmcgui.ListItem = lambda label, **kw: NS(label=label, setProperty=noop, setInfo=noop, setUniqueIDs=noop,
                                                  setArt=noop, addContextMenuItems=noop)
        xbmcplugin.setPluginCategory = xbmcplugin.setContent = noop
        xbmcplugin.addDirectoryItem = lambda handle,path,item,**kw:self.items.append((path,item.label))
        xbmcaddon.Addon = lambda aid:NS(getAddonInfo=lambda key: {
            'path':str(self.roots.get(aid,work)), 'profile':str(self.profile/aid), 'version':'0.3.5.87'
        }.get(key,''))
        sys.path.insert(0,str(work))

    def getProperty(self,key):
        return self.props.get(key,'')

    def setProperty(self,key,value):
        self.props[key] = value

    def clearProperty(self,key):
        self.props.pop(key,None)

    def rpc(self, body):
        request = json.loads(body)
        if request['method']=='Addons.GetAddons':
            return json.dumps(dict(result={'addons':[dict(addonid=a,name=a,enabled=a not in self.disabled,
                                                           version=p.name) for a,p in self.roots.items()]}))
        assert request['method']=='Files.GetDirectory'
        p = request['params']
        path, token = p['directory'].split('|infinity_search=')
        assert self.props['Infinity.Search.Request.'+token] == digest(path.encode())
        self.events.append(path)
        self.props['Infinity.Search.Result.'+token]='completed'
        if self.callback:
            self.callback(path)
        if p['limits']['end']==1:
            assert not p['properties'] and url.urlsplit(path).netloc==ABS
            row={'file':path+'new','label':'menu placeholder'}
        else:
            assert p['limits']['end']==40 and 'uniqueid' in p['properties']
            aid=url.urlsplit(path).netloc
            row={'file':'plugin://'+aid+'/fixture','label':'row '+aid,'filetype':'directory'}
        return json.dumps({'result':{'files':[row]}})


def noop(*args,**kwargs):
    pass


def check_contracts(host, fixtures, data):
    import provider_inventory as inv, infinity_search as search, saved_navigation as nav
    for spec, origin in zip(data['contracts'][7:],data['provenance'][7:]):
        aid = origin['addon']
        if sys.version_info[:2]==(3,11):
            for name, shape in spec['sources'].items():
                assert nav.fingerprint((host.roots[aid]/name).read_bytes(),aid) == shape
        for media in ('movie','tv','anime','cartoon'):
            ready,_ = search.providers(media,force=True,provider_id=aid)
            assert len(ready)==int(media in spec['search'])
            for op in ('identity_lookup','title_navigation'):
                assert not inv.eligible(media,op,True,aid)[0]
        provider, = search.providers('tv',True,aid)[0]
        host.disabled.add(aid)
        assert search.providers('tv',True,aid)[1][0]['reason']=='disabled'
        denied(search,provider)
        host.disabled.clear()
        original=host.roots.pop(aid)
        assert not any(search.providers('tv',True,aid))
        target=host.work.parent/aid
        for name in provider['contract']['pins']:
            (target/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(original/name,target/name)
        host.roots[aid]=target
        saved, = search.providers('movie',True,aid)[0]
        with (target/spec['entrypoint']).open('ab') as out:
            out.write(b'\nchanged_dispatch = True\n')
        denied(search,saved)
        assert not search.providers('movie',True,aid)[0]
        host.roots[aid]=original
    for aid, old in ((OTAKU,'5.3.4'),(TOONS,'0.14.24')):
        for media in ('movie','tv'):
            original=host.roots[aid]
            current, = search.providers(media,True,aid)[0]
            host.roots[aid]=fixtures/old
            previous, = search.providers(media,True,aid)[0]
            assert search.route(current,QUERY)==search.route(previous,QUERY)
            host.roots[aid]=original
    assert not host.events
    print('PASS inventory, old and new releases, disabled, absent, changed, Search-only')


def denied(search,provider):
    try:
        search.route(provider,QUERY)
    except RuntimeError:
        return
    raise AssertionError('invalid dispatch accepted')


def check_search(host):
    import infinity_search as search
    for media in ('movie','tv'):
        host.events.clear()
        host.items.clear()
        search.search_all(123,media,QUERY)
        assert len(host.events)==4 and len(host.items)==6, (host.events,host.items)
        assert [v for k,v in host.items if v.startswith('row ')] == ['row '+a for a in sorted(ids)]
        assert all('menu placeholder' not in v for v in host.props.values())
        prep,term,otaku,toons=map(url.urlsplit,host.events)
        assert prep.netloc==term.netloc==ABS and prep.query=='action='+media+'Search'
        assert url.parse_qs(term.query)==dict(action=[media+'Searchterm'],name=[QUERY])
        assert otaku.netloc==OTAKU and url.unquote(otaku.path)=='/search_'+('movie' if media=='movie' else 'tv_show')+'/'+QUERY
        assert toons.netloc==TOONS and url.parse_qs(toons.query)==dict(
            action=['actionSearchMenu'],path=['/search'],query=[QUERY],searchType=['movies' if media=='movie' else 'series'])
        for aid in ids:
            host.items.clear()
            host.events.clear()
            search.search_provider(123,media,QUERY+'x',aid)
            assert len(host.events)==1 and url.urlsplit(host.events[0]).netloc==aid
            assert len(host.items)==2 and host.items[1]==('plugin://'+aid+'/fixture','row '+aid)
        assert not any(k.startswith(('Infinity.Search.Request.','Infinity.Search.Result.','Infinity.Search.Cancel.')) for k in host.props)
    print('PASS both categories, single provider and Search All, escaped routes, no setup results')


def check_interruption(host):
    import infinity_search as search
    host.profile = host.work.parent/'second-profile'
    provider, = search.providers('movie',True,ABS)[0]
    for reason in ('cancel','disable','change_profile','busy','fail'):
        host.events.clear()
        original=search._leased_directory
        def act(path):
            if reason=='cancel':
                host.progress_cancel=True
            if reason=='disable':
                host.disabled.add(ABS)
            if reason=='change_profile':
                host.profile=host.work.parent/'changed'
        host.callback=act
        if reason in ('busy','fail'):
            search._leased_directory=lambda *a,**kw: ('busy' if reason=='busy' else 'completed',{'error':{}})
        try:
            result=search._provider_result(provider,'test',host,search._Cancellation(),search.xbmcgui.DialogProgress())
            assert result[1]==dict(cancel='cancelled',disable='unavailable',change_profile='state_changed',
                                   busy='busy',fail='unavailable')[reason]
            assert not result[2] and not result[3]
            assert all(url.urlsplit(p).query=='action=movieSearch' for p in host.events)
            assert len(host.events)==int(reason not in ('busy','fail'))
        finally:
            host.callback=None
            host.progress_cancel=False
            host.disabled.clear()
            search._leased_directory=original
    assert not any(k.startswith(('Infinity.Search.Request.','Infinity.Search.Result.','Infinity.Search.Cancel.')) for k in host.props)
    print('PASS setup cancellation, disabled during setup, profile switch, busy, error, cleanup')


if __name__=='__main__':
    assert __debug__
    with tempfile.TemporaryDirectory() as folder:
        work=Path(folder)/'cc'
        fixtures=Path(sys.argv[2]).resolve()
        data=sources(Path(sys.argv[1]),fixtures,work)
        host=Host(work,fixtures)
        check_contracts(host,fixtures,data)
        check_search(host)
        check_interruption(host)
