"""Build a read-only host probe with exact signed functions. Never import provider code."""
import ast
import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
source = (here/'library_navigation.py').read_text()
approved, = [n for n in ast.parse(source).body if isinstance(n,ast.Assign)
             and n.targets[0].id == '_UMBRELLA_6804_MENU']
pins = ast.literal_eval(approved.value)
with ZipFile(sys.argv[1]) as apk:
    def get_source(name):
        return apk.read('assets/addons/script.infinity.commandcenter/'+name).decode()
    def select(script,*names):
        code=get_source(script)
        return '\n'.join(ast.get_source_segment(code,node) for node in ast.parse(code).body
                         if isinstance(node,ast.FunctionDef) and node.name in names)
    old=get_source('library_navigation.py')
    reviewed, = [s for s in json.loads(get_source('NAVIGATION-CONTRACTS.json'))['contracts']
                  if s['family']=='action-list-v1']
    assert set(reviewed['sources']) < set(pins)
    assert old.split("        elif action == 'sports':")[1] == source.split("        elif action == 'sports':")[1]
    for name in ['activate','_umbrella_menu','_provider_tools','run']:
        assert select('library_navigation.py',name) in source
    script = '''
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode, quote
import tempfile, sys, os, hashlib, ast, json
from copy import deepcopy
API_VERSION = 1
MAX_SOURCE = 512 * 1024
MEDIA = ('movie','tv','anime','cartoon')
''' + select('saved_navigation.py','_source','fingerprint') + '\n' + select('infinity_search.py','route') + '\n' + select('provider_capabilities.py','verify_dependencies') + '\n' + select('provider_inventory.py','eligible') + '\n' + source + '\n'
    script += 'spec='+repr(reviewed)+'\n'
    script += 'exec('+repr(select('library_navigation.py','direct'))+', globals(), previous := {})\n'
script += '''
status = dict(enabled=True, op={}, version='6.8.04')
aid = 'plugin.video.umbrella'
calls, warnings = [], []
def snapshot(force,provider_id):
    assert force and provider_id==aid
    return dict(entries=[dict(id=aid, enabled=status['enabled'], operations=status['op'],name='Umbrella',icon='')])
def dispatch(payload):
    request = json.loads(payload)
    assert request['method']=='GUI.ActivateWindow'
    calls.append(request['params'])
    return '{"result":"OK"}'
xbmc=SimpleNamespace(getCondVisibility=lambda s: s=='System.AddonIsEnabled('+aid+')' and status['enabled'],executeJSONRPC=dispatch)
gui=SimpleNamespace(Dialog=lambda:SimpleNamespace(ok=lambda *a:warnings.append(a)))
sys.modules.update(saved_navigation=SimpleNamespace(_source=_source),
 provider_inventory=SimpleNamespace(eligible=eligible,_resolve_search_dependency=None),
 provider_capabilities=SimpleNamespace(verify_dependencies=verify_dependencies),
 infinity_search=SimpleNamespace(route=route),xbmcvfs=SimpleNamespace(translatePath=lambda s:s))
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp).resolve()
    def addon(a):
        return SimpleNamespace(getAddonInfo=lambda k:{'path':str(root),'id':a,'version':status['version']}[k])
    sys.modules.update(xbmcaddon=SimpleNamespace(Addon=addon))
    for name,digest in _UMBRELLA_6804_MENU.items():
        raw = read_provider(name)
        assert hashlib.sha256(raw).hexdigest()==digest, name
        path=root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw)
    wrong = [n for n,h in spec['sources'].items() if fingerprint(_source(root,n),aid)!=h and
             hashlib.sha256(_source(root,n)).hexdigest()!=spec['exact_sources'].get(n)]
    assert wrong, 'Old contract matches unexpectedly'
    print('541 mismatch',len(wrong),wrong)
    for name,menu,folder in [('movies','movieNavigator','Movies'),('tv','tvNavigator','TV+Shows')]:
        assert not previous['direct'](name,xbmc,gui) and not calls and warnings.pop()
        assert run(name,xbmc,gui)
        assert calls.pop()==dict(window='videos',parameters=['plugin://plugin.video.umbrella/?action='+menu+'&folderName=Discover+'+folder,'return'])
        assert not status['op'] and not warnings
        status.update(enabled=False)
        assert not run(name,xbmc,gui) and warnings.pop()
        status.update(enabled=True,version='6.8.05')
        assert not run(name,xbmc,gui) and warnings.pop()
        status.update(version='6.8.04')
        for source_name in _UMBRELLA_6804_MENU:
            path=root/source_name
            data=path.read_bytes()
            path.write_bytes(data+b' ')
            assert not run(name,xbmc,gui) and warnings.pop()
            path.write_bytes(data)
        def raced(op):
            path=root/'umbrella.py'
            data=path.read_bytes()
            path.write_bytes(data+b' ')
            try:return route(op)
            finally:path.write_bytes(data)
        sys.modules['infinity_search'].route=raced
        assert not run(name,xbmc,gui) and warnings.pop() and not calls
        sys.modules['infinity_search'].route=route
        media='movie' if name=='movies' else 'tv'
        status['op']={(media,'title_navigation'):dict(id=aid,root=str(root),family='action-list-v1',contract={'pins':_UMBRELLA_6804_MENU})}
        assert run(name,xbmc,gui) and calls.pop()['parameters']==['plugin://plugin.video.umbrella/?action='+menu,'return']
        status['op']={}
    for action in ('library-movies','library-tv'):
        assert run(action,xbmc,gui) and calls.pop()['parameters'][-1]=='infinity-library-direct'
    assert not run('unknown',xbmc,gui) and not calls
    print('Both verified Fold menus dispatched through signed route and simulated GUI. Old verified paths preserved. Disabled, changed version, all 20 file mutations and two dispatch races refused.')
'''
print(script)
