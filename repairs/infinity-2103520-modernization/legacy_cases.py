"""Controlled, in-memory route decisions using the exact signed 520 code."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import time
from types import SimpleNamespace as NS, ModuleType
from urllib.parse import urlencode
import zipfile

APK = '6fde8ec9abe3bd4cf0b6a669fb39f91378d1f3bd9ae56075b97268757df3a3b6'
PREFIX = 'assets/addons/script.infinity.commandcenter/'
KEY = 'a'*64


def module(name, **entries):
    mod = ModuleType(name)
    mod.__dict__.update(entries)
    sys.modules[name] = mod
    return mod


def excerpt(mod, code, functions=None):
    tree = ast.parse(code)
    if functions:
        tree.body = [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in functions]
        assert {n.name for n in tree.body} == set(functions)
    exec(compile(tree,mod.__name__,'exec'),mod.__dict__)
    return mod


def run(package, root):
    if hashlib.sha256(package.read_bytes()).hexdigest()!=APK:
        raise ValueError('520 required')
    def forbidden(*args,**kw):
        raise AssertionError('Attempt to write progress')
    calls, decisions = [], []
    def dispatch(target,item):
        if broken:
            raise RuntimeError('controlled dispatch exception')
        calls.append((target,item['ResumeTime'],item['StartOffset']))
    def record(line, level):
        row=json.loads(line.split(' ',1)[1])
        if row['stage']=='continue_navigation':
            decisions.append((row['boundary'],row['outcome']))
    xbmc=module('xbmc',getSkinDir=lambda:'skin.infinity.diggz',getCondVisibility=lambda q:True, Player=lambda:NS(play=dispatch),
                Monitor=lambda:NS(abortRequested=lambda:False),LOGINFO=1,log=record)
    module('xbmcaddon',Addon=lambda ident:NS(getAddonInfo=lambda field:str(root/ident)))
    module('xbmcvfs',translatePath=str)
    module('xbmcplugin')
    module('infinity_search')
    module('common',atomic_json=forbidden,read_json=forbidden,persistence_scope=forbidden)
    gui=module('xbmcgui',Dialog=lambda:NS(select=lambda reason,options:-1))
    with zipfile.ZipFile(package) as z:
        mod=lambda name: z.read(PREFIX+name+'.py')
        bridge='script.infinity.watchedbridge/PROVIDER-CONTRACTS.json'
        (root/bridge).parent.mkdir()
        (root/bridge).write_bytes(z.read('assets/addons/'+bridge))
        hub=excerpt(module('resume_hub'),mod('resume_hub'))
        policy=excerpt(module('experience'),mod('experience'))
        nav=excerpt(module('saved_navigation'),mod('saved_navigation'))
        ctl=excerpt(module('controller',hub=hub,xbmc=xbmc,re=re,PROFILE=None,
                      number=policy.number,verified_source=policy.verified_source,
                      setting_bool=lambda k,d:d,stable_route=policy.stable_route,
                      time=time,urlencode=urlencode),
                    mod('plugin'),['_has_addon','_has_tmdb_helper','_render_verified_source',
                    '_target','_local_next_proof','_continue_original_target','navigation_target','recover_entry'])
        module('fixture.controller_access',load=lambda:ctl)
        ui=excerpt(module('fixture.ui',__package__='fixture',xbmc=xbmc,xbmcgui=gui,
                          choose=lambda *args:choice),mod('infinity_modules/uirepair/runtime'),
                   ['_continue_choice_clock','home_continue_choice'])
    def item(*args):
        class Item(dict):
            def setProperty(self,k,v):
                self[k]=v
        return None,Item()
    ctl._list_item=item
    hub.load_view=lambda profile:copy.deepcopy(data)
    gui.Window=lambda _: NS(getProperty=lambda key:'2' if key.endswith('.Protocol') else '')
    # Stop at the existing chooser. No route is tried or written to any user store.
    nav.available=lambda _:([dict(id='plugin.fixture',name='Test')],None)
    entry=dict(media='movie',key=KEY,identity=hub.media_identity('movie',{'tmdb':'12345'}),
               position=87.125,duration=3600,updated=1)
    legacy='plugin://plugin.video.umbrella/?action=play&tmdb=12345'
    provider=root/'plugin.video.umbrella'
    provider.mkdir()
    (provider/'addon.xml').write_text('<addon id="plugin.video.umbrella" version="6.8.01"/>')
    helper='plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=12345'
    remembered=dict(identity=entry['identity'],route=legacy,route_sha256=nav._hash(legacy),
                    success_verified=True,provider=dict(id='plugin.video.umbrella',contract=dict(pins={'addon.xml':'0'*64})))
    def memory(**kw):
        return {'navigation_recovery':{hub.identity_key(entry['identity']):{**remembered,**kw}}}
    scenarios=[
        ('typed-only', {}, {}, 'original_route_accepted'),
        ('flat',dict(tmdb='12345'),{},'original_route_accepted'),
        ('unapproved producer',dict(source=legacy),{},'provider_version_not_approved'),
        ('prior verified failure',{},memory(failed=True),'remembered_route_previously_failed'),
        ('fingerprint drift',{},memory(route_sha256='f'*64),'remembered_route_fingerprint_mismatch'),
        ('changed producer pin',{},memory(),'source_pin_mismatch_or_unreadable'),
        ('failed Helper',{},memory(success_verified=False,failed_routes=[{'sha256':nav._hash(helper)}]),'original_route_previously_failed'),
        ('failure threshold',{},dict(sources={KEY:dict(route=helper,failures=2)}),'preferred_route_failure_threshold'),
        ('dispatch exception',{}, {},'dispatch_failed'),
    ]
    for label,fields,extra,expected in scenarios:
        broken = label=='dispatch exception'
        for choice in ['resume','begin']:
            calls.clear()
            decisions.clear()
            data=copy.deepcopy(dict(items={KEY:{**entry,**fields}},**extra))
            before=copy.deepcopy(data)
            try:
                ui.home_continue_choice(KEY,'movie')
            except RuntimeError as exc:
                if not broken or str(exc)!='controlled dispatch exception':
                    raise
            assert before==data
            codes=[x[1] for x in decisions]
            assert expected in codes and choice in codes, (label,codes)
            if 'unavailable_without_native_attempt' in codes:
                assert not calls and codes[-1]=='cancelled_or_changed'
                assert 'alternatives_available' in codes
                assert 'native_failure_ticket_received' not in codes
            elif broken:
                assert not calls and codes[-1]=='dispatch_failed'
            else:
                offset='87.125' if choice=='resume' else '0'
                assert calls==[(helper,offset,offset)] and codes[-1]=='dispatch_returned'
            print(label,choice,' '.join(codes))


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as root:
        run(Path(sys.argv[1]),Path(root))
