"""Only the active Infinity skin and its matching integrity metadata."""
from pathlib import Path
import hashlib
import json
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SKIN = 'assets/addons/skin.infinity.diggz/'
MANIFEST = 'Infinity-Protected-Manifest.json'
FILES = ('unified/Home.xml', 'unified/Includes_InfinityHomeUnified.xml',
         'unified/Custom_1198_InfinityNav.xml', 'unified/MyVideoNav.xml', 'unified/Includes_CinemaBrowse.xml')
META = ('addon.xml','infinity-skin.json',MANIFEST)
BASE = '00d3108b9a618c71c8a11a3694d9c36aa3d73c41edbec01297605d8479140201'


def require(cond, why):
    if not cond:
        raise RuntimeError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def update(data, old, new):
    require(data.count(old) == 1, 'Metadata drift: '+old[:55].decode())
    return data.replace(old, new, 1)


MOTION = '!String.IsEqual(Window(Home).Property(Infinity.OptionalMotionAllowed),false)'
FEEDS = tuple(str(view + n) for view in (8100,8600,8700,8800) for n in (1,2))


def motion(event, origin, duration, fade, alpha=0, condition=MOTION):
    # Kodi selects one animation per event. Queue both effects together.
    closing = event == 'WindowClose'
    start, end = ('0,0', origin) if closing else (origin, '0,0')
    a, b = (100, alpha) if closing else (alpha, 100)
    ease = 'in' if closing else 'out'
    return (f'<animation type="{event}" condition="{condition}" reversible="false">'
            f'<effect type="fade" start="{a}" end="{b}" time="{fade}" tween="sine" easing="{ease}"/>'
            f'<effect type="slide" start="{start}" end="{end}" time="{duration}" tween="cubic" easing="{ease}"/>'
            '</animation>')


def home(raw):
    # Reveal only newly visible section panels. The outgoing content must
    # disappear immediately so a fast reversal never leaves stale hit targets.
    x = ET.fromstring(raw)
    for panel in x.iter('control'):
        i = panel.get('id','')
        if (panel.get('type') == 'panel' and 'ListItem.Property(section)' in panel.findtext('visible','')
                and panel.findtext('content') == f'$VAR[InfinityP0HomeFeed{i}]'):
            require(panel.find('animation') is None and i.isdigit(), 'Panel changed '+i)
            opening = f'<control type="panel" id="{i}">'
            raw = update(raw, opening.encode(), (opening+motion('Visible','0,14',165,112,30)).encode())
    control = '<control type="group" id="40001">'
    returning = motion('WindowOpen','0,-8',148,106,68,MOTION+' + Window.Previous(videos)')
    return update(raw,control.encode(),(control+returning).encode())


def feeds(raw):
    x = ET.fromstring(raw)
    for i in FEEDS:
        name = 'InfinityP0HomeFeed'+i
        value = x.find(f'variable[@name="{name}"]/value')
        require(value.text.startswith('plugin://plugin.infinity.latestreleases/?action=feed&section='),
                'Not a Latest Releases row')
        old = value.get('condition')
        require('Infinity.Home.FirstViewportReady' in old and f'Control.IsVisible({i})' in old,
                'Unexpected Home readiness policy')
        # Keep any in-flight request across quick tab switches. Never request
        # an unvisited section, or change the section's URL or refresh key.
        gate = (f'Integer.IsGreater(Container({i}).NumItems,0) | '
                f'Container({i}).IsUpdating | Control.IsVisible({i})')
        prefix = f'<variable name="{name}"><value condition="'
        raw = update(raw,(prefix+old+'"').encode(),(prefix+gate+'"').encode())
    return raw


def drawer(raw):
    old = (f'<animation effect="fade" start="0" end="100" time="160" condition="{MOTION}">WindowOpen</animation>\n'
           f'      <animation effect="fade" start="100" end="0" time="110" condition="{MOTION}">WindowClose</animation>')
    raw = update(raw, old.encode(), (motion('WindowOpen','-46,0',205,135)+'\n      '+
                                     motion('WindowClose','-26,0',96,96)).encode())
    scrim = '<texture colordiffuse="$VAR[InfinityDrawerScrim]">infinity_ui/contract_white.png</texture>'
    fades = ''.join(f'<animation effect="fade" start="{a}" end="{b}" time="{ms}" condition="{MOTION}">{event}</animation>'
                    for a,b,ms,event in [(0,100,135,'WindowOpen'),(100,0,96,'WindowClose')])
    raw = update(raw, scrim.encode(),(scrim+fades).encode())
    return update(raw,b'<scrolltime>180</scrolltime>',b'<scrolltime tween="cubic" easing="out">180</scrolltime>')


def video(raw):
    include = b'<include>WindowOpenCloseAnimation</include>'
    require(raw.count(include)==2,'Window body changed')
    raw = raw.replace(include,(motion('WindowOpen','0,23',202,138)+motion('WindowClose','0,10',88,88)).encode())
    old = f'<animation effect="fade" start="68" end="100" time="135" tween="cubic" easing="out" condition="{MOTION}">WindowOpen</animation>'
    return update(raw,old.encode(),motion('WindowOpen','0,-9',162,121,56).encode())


def cinema(raw):
    group = '<include name="InfinityCinemaBrowseHeader">\n    <control type="group">'
    return update(raw,group.encode(),(group+motion('WindowOpen','0,-9',162,121,56)).encode())


EDIT = dict(zip(FILES,(home,feeds,drawer,video,cinema),strict=True))


def edited(apk, kind):
    require(kind in ('QA','Recovery'), 'Unknown role')
    result = {}
    with ZipFile(apk) as z:
        require({r.get('folder') for r in ET.fromstring(z.read(SKIN+'addon.xml')).iter('res')} == {'unified'},
                'Unexpected skin resolution')
        if kind == 'QA':
            for f in FILES:
                raw = EDIT[f](z.read(SKIN+f))
                ET.fromstring(raw)
                result[f] = raw

        number = b'283' if kind == 'QA' else b'284'
        result['addon.xml'] = update(z.read(SKIN+'addon.xml'), b'version="1.0.5.281"', b'version="1.0.5.'+number+b'"')
        for f in META[1:]:
            data = update(z.read(SKIN+f), b'"candidate": 281,', b'"candidate": '+number+b',')
            for key in (b'skin_version', b'version' if f != MANIFEST else b'candidate_version'):
                prefix = b'"'+key+b'": "1.0.5.'
                data = update(data, prefix+b'281"', prefix+number+b'"')
            result[f] = data

        protected = json.loads(result[MANIFEST])['protected_files']
        for f, raw in result.items():
            if f == MANIFEST:
                continue
            old = digest(z.read(SKIN+f))
            require(protected[f] == old, 'Baseline protection mismatch '+f)
            prefix = b'"'+f.encode()+b'": "'
            result[MANIFEST] = update(result[MANIFEST], prefix+old.encode(),prefix+digest(raw).encode())
            protected[f] = digest(raw)
        require(protected == json.loads(result[MANIFEST])['protected_files'], 'Invalid integrity manifest')
    return {SKIN+k:v for k,v in result.items()}


def changes(original, kind):
    files = edited(original, kind)
    with ZipFile(original) as z:
        delta = {k: dict(before=digest(z.read(k)), after=digest(data)) for k,data in files.items()}
    return files, delta
