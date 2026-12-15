"""Change only the drawer handler and required signed module metadata."""
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
KEY = HERE.parent / 'infinity-final-closure-2103407/ORIGINAL-INFINITY-PUBLIC-KEY.pem'
KEY_SHA = 'bc883be4515d328935b1f3e28294bfc0fe0f2614083274db63b1d24d4da172e8'
BASE = '91f72cb9b7513d520455add6ebb1f90eefa6b7d35b67031b7a8ca23a7b550244'
ROOT = 'assets/addons/script.infinity.commandcenter/'
MAN = ROOT + 'INFINITY-MODULES.v1'
SIG = MAN + '.sig'
ADDON = ROOT + 'addon.xml'
NAV = ROOT + 'library_navigation.py'
VERSIONS = {'QA': '0.3.5.91', 'Recovery': '0.3.5.92'}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def signature(payload, sig):
    require(digest(KEY.read_bytes()) == KEY_SHA, 'Verification key changed')
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'manifest.sig'
        path.write_bytes(sig)
        subprocess.run(['openssl','dgst','-sha256','-verify',KEY,'-signature',path],
                       input=payload,check=True)


def generate(apk, kind):
    version = VERSIONS[kind]
    with open(apk,'rb') as f:
        require(hashlib.file_digest(f,'sha256').hexdigest() == BASE, 'Unknown 541 input')
    with ZipFile(apk) as src:
        original = src.read(MAN)
        signature(original, src.read(SIG))
        lines = original.decode('ascii').splitlines()
        require(lines[:3] == ['INFINITY-MODULES/1','package\t0.3.5.89','protocol\t1'], 'Original protocol')
        lines[1] = 'package\t' + version
        addon = src.read(ADDON)
        require(addon.count(b'version="0.3.5.89"') == 1, 'Original version')
        replacements = {ADDON: addon.replace(b'version="0.3.5.89"', ('version="'+version+'"').encode())}
        require(digest(src.read(NAV)) == '7fd5c5a75ba054a92a46914dfbc0348b11b6e4988650d952b7c3c8fad3c505fe', 'Unknown drawer')
        if kind == 'QA':
            replacements[NAV] = (HERE / 'library_navigation.py').read_bytes()
            compile(replacements[NAV], NAV, 'exec')
        seen = set()
        for i, row in enumerate(lines):
            if row.startswith('file\t'):
                _, old, path = row.split('\t')
                name = 'assets/addons/' + path
                require(name not in seen and digest(src.read(name)) == old, 'Inventory preimage')
                seen.add(name)
                if name in replacements:
                    lines[i] = 'file\t' + digest(replacements[name]) + '\t' + path
        require(len(seen) == 81 and replacements.keys() <= seen, 'Incomplete module inventory')
        replacements[MAN] = ('\n'.join(lines) + '\n').encode('ascii')
        return replacements


def checked(apk, kind):
    files = generate(apk, kind)
    pins = json.loads((HERE/'modules.json').read_bytes())[kind]
    require({n:digest(data) for n,data in files.items()} == pins, 'Unapproved module change')
    return files


def verified(apk, kind, sig):
    files = checked(apk, kind)
    signature(files[MAN], sig)
    files[SIG] = sig
    return files
