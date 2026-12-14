"""Only the active Infinity skin and its matching integrity metadata."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
HEADER = HERE.parent/'infinity-2103531-section-headers'
PLAYER = HERE.parent/'infinity-2103531-player-translucency'
SKIN = 'assets/addons/skin.infinity.diggz/'
MANIFEST = 'Infinity-Protected-Manifest.json'
FILES = ('unified/Home.xml', 'unified/IncludesVariables.xml', 'unified/Variables.xml',
         'unified/MyVideoNav.xml', 'unified/VideoOSD.xml')
META = ('addon.xml','infinity-skin.json',MANIFEST)
BASE = '206e3c4fbc6f9e4ffbb927eb8c271e197a3afecd8235068fc8f24f159529ea2b'


def require(cond, why):
    if not cond:
        raise RuntimeError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def update(data, old, new):
    require(data.count(old) == 1, 'Metadata drift: '+old[:55].decode())
    return data.replace(old, new, 1)


def edited(apk, kind):
    require(kind in ('QA','Recovery'), 'Unknown role')
    result = {}
    with ZipFile(apk) as z, TemporaryDirectory() as tmp:
        require({r.get('folder') for r in ET.fromstring(z.read(SKIN+'addon.xml')).iter('res')} == {'unified'},
                'Unexpected skin resolution')
        if kind == 'QA':
            for f in FILES:
                z.extract(SKIN+f, tmp)
            for p in (HEADER/'headers.patch',PLAYER/'player.patch',HERE/'polish.patch'):
                subprocess.run(['git','apply','--whitespace=error',p],cwd=tmp,check=True)
            require({str(p.relative_to(tmp)) for p in Path(tmp).rglob('*') if p.is_file()} ==
                    {SKIN+f for f in FILES}, 'Unexpected skin file')
            for f in FILES:
                raw = (Path(tmp)/SKIN/f).read_bytes()
                ET.fromstring(raw)
                require(raw != z.read(SKIN+f), 'Missing edit '+f)
                result[f] = raw

        # 276 was allocated by a previous forward package. Never reuse its identity.
        number = b'277' if kind == 'QA' else b'278'
        result['addon.xml'] = update(z.read(SKIN+'addon.xml'), b'version="1.0.5.275"', b'version="1.0.5.'+number+b'"')
        for f in META[1:]:
            data = update(z.read(SKIN+f), b'"candidate": 275,', b'"candidate": '+number+b',')
            for key in (b'skin_version', b'version' if f != MANIFEST else b'candidate_version'):
                prefix = b'"'+key+b'": "1.0.5.'
                data = update(data, prefix+b'275"', prefix+number+b'"')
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
