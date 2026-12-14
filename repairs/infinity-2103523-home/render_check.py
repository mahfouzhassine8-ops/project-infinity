"""Offline display-only comparison. No real profile, provider, or playback."""
import argparse
import ast
import copy
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
import time
import types
import zipfile

APK_SHA = '1d2b8aa11c98ccbfacdac57d62e3c22569b6739c19d4df92f61ffb283f686023'
ROOT = 'assets/addons/script.infinity.commandcenter/'


def forbidden(*args, **kw):
    raise AssertionError('Unexpected I/O in Home render')


def noop(*args, **kw):
    pass


class Card(dict):
    def __init__(self, **kwargs):
        super().__init__(kwargs)
        self['props'] = {}

    def setInfo(self, kind, info):
        self[kind] = info

    def setProperty(self, key, value):
        self['props'][key] = value

    def setArt(self, art):
        self['art'] = art

    def setUniqueIDs(self, ids):
        self['ids'] = ids

    def addContextMenuItems(self, menu):
        self['menu'] = menu


def prepare(apk):
    with apk.open('rb') as source:
        import hashlib
        assert hashlib.file_digest(source,'sha256').hexdigest() == APK_SHA
        source.seek(0)
        with zipfile.ZipFile(source) as z:
            modules = {name:z.read(ROOT+name+'.py') for name in (
                'resume_hub','selection_contract','experience','title_metadata','infinity_search',
                'saved_navigation','plugin')}
    for name in ('xbmc','xbmcgui','xbmcplugin','xbmcaddon','xbmcvfs','common'):
        sys.modules[name] = types.ModuleType(name)
    import xbmc, xbmcgui, xbmcplugin, common
    common.atomic_json = common.read_json = common.persistence_scope = forbidden
    xbmc.getCondVisibility = lambda test: test=='System.AddonIsEnabled(plugin.video.themoviedb.helper)'
    xbmc.Monitor = object
    xbmcgui.ListItem = Card
    xbmcgui.Window = lambda _:types.SimpleNamespace(getProperty=lambda _: '',setProperty=noop)
    xbmcplugin.setPluginCategory = xbmcplugin.setContent = xbmcplugin.endOfDirectory = noop
    for name,raw in modules.items():
        if name=='plugin':
            continue
        module = types.ModuleType(name)
        sys.modules[name] = module
        exec(compile(raw, name+'.py', 'exec'), vars(module))
    return modules['plugin']


def renderer(raw):
    # Extract definitions only for the host. Do not replace the package entry point.
    import xbmc, xbmcgui, xbmcplugin, experience, resume_hub, re
    from urllib.parse import urlencode
    tree = ast.parse(raw)
    body = [node for node in tree.body if isinstance(node,ast.FunctionDef)]
    env = dict(locals(), hub=resume_hub, HANDLE=1, PROFILE=None, PARAMS={},
               number=experience.number, artwork=experience.artwork, stable_route=experience.stable_route,
               verified_source=experience.verified_source, setting_bool=lambda k,d:d, time=time)
    exec(compile(ast.Module(body, []),'plugin.py','exec'),env)
    return env


def snapshot(media, n, watched):
    import resume_hub as hub
    records={'revision':12,'sources':{},'watched':{},'items':{},'resume_hidden':{}}
    for i in range(n+watched):
        uid = str(100000+i)
        key = sha256(('fixture'+uid).encode()).hexdigest()
        series = media=='tv'
        identity = hub.media_identity(media, {'tmdb':uid},1,i%12+1,{'tmdb':uid} if series else None)
        row = dict(media=media, key=key, title='Fixture', identity=identity, position=61.75+i%10,
                   duration=1080, percentage=6, updated=20000-i, resume_revision=3)
        if series:
            row.update(season=1,episode=i%12+1,show_ids_verified=True,show_tmdb=uid)
        records['items' if i<n else 'watched'][key] = row
    return records


def render(env, data, media, home=True, bucket='continue'):
    import resume_hub as hub, xbmcplugin
    out=[]
    env['PARAMS']={'home':str(int(home)),'infinity_trace':'n1'}
    hub.trace_timing=noop
    hub.load_view=lambda *a,**kw:data
    xbmcplugin.addDirectoryItems=lambda handle,rows,total:out.extend(rows)
    env['listing'](media,bucket)
    return out


def measure(env, data, media):
    import resume_hub as hub
    saved = copy.deepcopy(data)
    groups = hub._resume_groups
    sizes=[]
    def count(rows,series=True):
        if not series:
            sizes.append(len(rows))
        return groups(rows,series)
    hub._resume_groups=count
    try:
        cards=render(env,data,media)
    finally:
        hub._resume_groups=groups
    assert saved==data and len(cards)==min(20,len(data['items']))
    assert all(float(item['props']['ResumeTime'])==data['items'][item['props']['Infinity.ResumeHub.Key']]['position']
               for _,item,_ in cards)
    elapsed=[]
    for _ in range(5):
        start=time.perf_counter_ns()
        repeated=render(env,data,media)
        elapsed.append((time.perf_counter_ns()-start)/1e6)
        assert repeated==cards and saved==data
    return dict(cards=len(cards),exact_group_passes=len(sizes),rows_examined=sum(sizes),
                render_ms_median=round(statistics.median(elapsed),2)),cards


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk',type=Path)
    args=parser.parse_args()
    original=prepare(args.apk)
    for media in ('movie','tv'):
        for items,watched in ((1,0),(20,26),(20,300),(100,600)):
            timings,_=measure(renderer(original),snapshot(media,items,watched),media)
            print(media,items,watched,timings)
