"""Only the active Infinity skin and its matching integrity metadata."""
from pathlib import Path
import hashlib
import json
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SKIN = 'assets/addons/skin.infinity.diggz/'
MANIFEST = 'Infinity-Protected-Manifest.json'
FILES = ('unified/Variables.xml', 'unified/Includes_CinemaBrowse.xml')
META = ('addon.xml','infinity-skin.json',MANIFEST)
BASE = '0ec7f12ff51e492f00954a0fe8ff274248a6b001ad38429cdff75ad0a84274b9'


def require(cond, why):
    if not cond:
        raise RuntimeError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def update(data, old, new):
    require(data.count(old) == 1, 'Metadata drift: '+old[:55].decode())
    return data.replace(old, new, 1)


# Use the same four route predicates as the 533 top heading. The provider's
# folder name remains authoritative in the add-on itself and on child pages.
SECTIONS = (
    ('InfinityBrowseMovies', 'Discover Movies'),
    ('InfinityBrowseShows', 'Discover TV Shows'),
    ('InfinityTraktMovies', 'Trakt Movies'),
    ('InfinityTraktShows', 'Trakt TV Shows'),
)


def directory_labels(name, raw):
    nested = ' | '.join('$EXP['+key+']' for key, _ in SECTIONS)
    def prepend(variable, entries):
        nonlocal raw
        tag = ('<variable name="'+variable+'">').encode()
        rows = ''.join('\n    <value condition="'+rule+'">'+text+'</value>' for rule, text in entries)
        raw = update(raw, tag, tag+rows.encode())

    if name == FILES[0]:
        prepend('InfinityResumeDirectoryTitle',
                [('$EXP['+key+']', label) for key, label in SECTIONS])
        # The generic top bar has a separate filtered branch. Keep its suffix.
        active = 'Window.IsActive(videos) + ['+nested+']'
        prepend('BreadcrumbsVar', [
            (active+' + Container.Filtered', '$VAR[BreadcrumbsFillerVar]$VAR[InfinityResumeDirectoryTitle,[COLOR grey2],: $LOCALIZE[587][/COLOR]]'),
            (active, '$VAR[BreadcrumbsFillerVar]$VAR[InfinityResumeDirectoryTitle]')])
    elif name == FILES[1]:
        prepend('InfinityCinemaBrowseTitle', [(nested, '$VAR[InfinityResumeDirectoryTitle]')])
    else:
        raise ValueError(name)
    return raw


def edited(apk, kind):
    require(kind in ('QA','Recovery'), 'Unknown role')
    result = {}
    with ZipFile(apk) as z:
        require({r.get('folder') for r in ET.fromstring(z.read(SKIN+'addon.xml')).iter('res')} == {'unified'},
                'Unexpected skin resolution')
        if kind == 'QA':
            for f in FILES:
                raw = directory_labels(f, z.read(SKIN+f))
                ET.fromstring(raw)
                result[f] = raw

        number = b'279' if kind == 'QA' else b'280'
        result['addon.xml'] = update(z.read(SKIN+'addon.xml'), b'version="1.0.5.277"', b'version="1.0.5.'+number+b'"')
        for f in META[1:]:
            data = update(z.read(SKIN+f), b'"candidate": 277,', b'"candidate": '+number+b',')
            for key in (b'skin_version', b'version' if f != MANIFEST else b'candidate_version'):
                prefix = b'"'+key+b'": "1.0.5.'
                data = update(data, prefix+b'277"', prefix+number+b'"')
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
