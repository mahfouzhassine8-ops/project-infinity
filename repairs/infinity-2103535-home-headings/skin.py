"""Only the active Infinity skin and its matching integrity metadata."""
from pathlib import Path
import hashlib
import json
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SKIN = 'assets/addons/skin.infinity.diggz/'
MANIFEST = 'Infinity-Protected-Manifest.json'
FILES = ('unified/Home.xml',)
META = ('addon.xml','infinity-skin.json',MANIFEST)
BASE = '5ee68f8666c342f7d849ca9f9797f90a83382630a8026ba95ea0a2f182e73ba4'


def require(cond, why):
    if not cond:
        raise RuntimeError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def update(data, old, new):
    require(data.count(old) == 1, 'Metadata drift: '+old[:55].decode())
    return data.replace(old, new, 1)


# These are presentation properties, never provider actions or URLs.
HEADINGS = ('Trakt Watchlist', 'Collection', 'Next Episodes', 'Progress Shows')


def home_titles(raw):
    for i, title in enumerate(HEADINGS):
        key = 'widgetName.2' if i % 2 else 'widgetName'
        prop = '<property name="' + key + '">'
        raw = update(raw, (prop + 'Umbrella - ' + title + '</property>').encode(),
                     (prop + title + '</property>').encode())
    return raw


def edited(apk, kind):
    require(kind in ('QA','Recovery'), 'Unknown role')
    result = {}
    with ZipFile(apk) as z:
        require({r.get('folder') for r in ET.fromstring(z.read(SKIN+'addon.xml')).iter('res')} == {'unified'},
                'Unexpected skin resolution')
        if kind == 'QA':
            for f in FILES:
                raw = home_titles(z.read(SKIN+f))
                ET.fromstring(raw)
                result[f] = raw

        number = b'281' if kind == 'QA' else b'282'
        result['addon.xml'] = update(z.read(SKIN+'addon.xml'), b'version="1.0.5.279"', b'version="1.0.5.'+number+b'"')
        for f in META[1:]:
            data = update(z.read(SKIN+f), b'"candidate": 279,', b'"candidate": '+number+b',')
            for key in (b'skin_version', b'version' if f != MANIFEST else b'candidate_version'):
                prefix = b'"'+key+b'": "1.0.5.'
                data = update(data, prefix+b'279"', prefix+number+b'"')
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
