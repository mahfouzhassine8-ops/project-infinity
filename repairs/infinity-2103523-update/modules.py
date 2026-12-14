"""Only sign complete, byte-pinned Command Center manifests from the verified 523 overlay."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
HOME = HERE.parent / 'infinity-2103523-home'
sys.path.insert(0, str(HOME))
from combined import combined, CHANGES, ROOT, KEY, KEY_SHA, digest, require

MAN = ROOT + 'INFINITY-MODULES.v1'
SIG = MAN + '.sig'
ADDON = ROOT + 'addon.xml'
VERSIONS = {'QA': '0.3.5.89', 'Recovery': '0.3.5.90'}


def generate(apk, kind):
    with TemporaryDirectory() as scratch, ZipFile(apk) as src:
        dest = Path(scratch) / 'app'
        combined(apk, dest, KEY)
        require(json.loads((dest / 'source-receipt.json').read_bytes()) ==
                json.loads((HOME / 'evidence/combined-source.json').read_bytes()), 'Reviewed source changed')
        replacements = {name: (dest / name).read_bytes() for name in CHANGES} if kind == 'QA' else {}
        version = VERSIONS[kind]
        addon = src.read(ADDON)
        require(addon.count(b'version="0.3.5.87"') == 1, 'Original Command Center version')
        replacements[ADDON] = addon.replace(b'version="0.3.5.87"', ('version="' + version + '"').encode())
        lines = src.read(MAN).decode('ascii').splitlines()
        lines[1] = 'package\t' + version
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
    pins = json.loads((HERE / 'modules.json').read_bytes())[kind]
    require({n: digest(data) for n, data in files.items()} == pins, 'Wrong approved module set')
    return files


def verified(apk, kind, signature):
    files = checked(apk, kind)
    require(digest(KEY.read_bytes()) == KEY_SHA, 'Signer key changed')
    with TemporaryDirectory() as scratch:
        sig = Path(scratch) / 'module.sig'
        sig.write_bytes(signature)
        subprocess.run(['openssl', 'dgst', '-sha256', '-verify', KEY, '-signature', sig],
                       input=files[MAN], check=True)
    files[SIG] = signature
    return files
