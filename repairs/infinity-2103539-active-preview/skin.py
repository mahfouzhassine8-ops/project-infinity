"""Only the active Infinity skin and its matching integrity metadata."""
from pathlib import Path
import hashlib
import json
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SKIN = 'assets/addons/skin.infinity.diggz/'
MANIFEST = 'Infinity-Protected-Manifest.json'
FILES = ('unified/Includes_InfinityHomeUnified.xml',)
META = ('addon.xml','infinity-skin.json',MANIFEST)
BASE = '3bbe3fd5f21095b45a671f151325f1a616bb934b96a0c5798049b33c3f1d64db'


def require(cond, why):
    if not cond:
        raise RuntimeError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def update(data, old, new):
    require(data.count(old) == 1, 'Metadata drift: '+old[:55].decode())
    return data.replace(old, new, 1)


VIEWS = {8100:'normal', 8600:'cinema', 8700:'twopane', 8800:'compact'}
FEEDS = {str(base+n):(view,section) for base,view in VIEWS.items()
         for n,section in enumerate(('movies','tvshows'),1)}


def feed_condition(i, view, section):
    # Visibility alone is transient while the layouts are initialized.
    # Updating can maintain an eligible request but cannot select a layout.
    mode = 'Window(Home).Property(Infinity.EffectiveViewMode)'
    explicit = 'String.IsEqual(Skin.String(Infinity.VisualMode),normal)'
    active = f'String.IsEqual({mode},{view})'
    if view == 'normal':
        layout = f'[{explicit} | {active}]'
    else:
        fallback = f'[String.IsEmpty({mode}) + String.IsEqual(Skin.String(Infinity.HomeView),{view})]'
        layout = f'[!{explicit} + [{active} | {fallback}]]'
    section_gate = f'String.IsEqual(Container(9000).ListItem.Property(section),{section})'
    return (f'Integer.IsGreater(Container({i}).NumItems,0) | '
            f'[{section_gate} + {layout} + [Control.IsVisible({i}) | Container({i}).IsUpdating]]')


def feeds(raw):
    for i, (view,section) in FEEDS.items():
        prefix = f'<variable name="InfinityP0HomeFeed{i}"><value condition="'
        old = f'Integer.IsGreater(Container({i}).NumItems,0) | Container({i}).IsUpdating | Control.IsVisible({i})'
        raw = update(raw,(prefix+old+'"').encode(),(prefix+feed_condition(i,view,section)+'"').encode())
    return raw


def edited(apk, kind):
    require(kind in ('QA','Recovery'), 'Unknown role')
    result = {}
    with ZipFile(apk) as z:
        require({r.get('folder') for r in ET.fromstring(z.read(SKIN+'addon.xml')).iter('res')} == {'unified'},
                'Unexpected skin resolution')
        if kind == 'QA':
            for f in FILES:
                raw = feeds(z.read(SKIN+f))
                ET.fromstring(raw)
                result[f] = raw

        number = b'285' if kind == 'QA' else b'286'
        result['addon.xml'] = update(z.read(SKIN+'addon.xml'), b'version="1.0.5.283"', b'version="1.0.5.'+number+b'"')
        for f in META[1:]:
            data = update(z.read(SKIN+f), b'"candidate": 283,', b'"candidate": '+number+b',')
            for key in (b'skin_version', b'version' if f != MANIFEST else b'candidate_version'):
                prefix = b'"'+key+b'": "1.0.5.'
                data = update(data, prefix+b'283"', prefix+number+b'"')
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
