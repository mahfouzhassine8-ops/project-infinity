"""Prepare exact Windows inputs. Never package the combined APK or use signing keys."""
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / 'cache'
LOCK = json.loads((ROOT / 'addons.lock.json').read_text())
KODI = '2c46c2bd60b38bb60eb0a5e3468bfd43e9235521eae2910b8c81455e46335c5c'
QA = '9022023971ec2546e2c46e1c58b47f5004311709bb6575c441edbf94e2084c55'
BUNDLE = 'Infinity-Windows-2103545-inputs.zip'
RELEASE = 'https://github.com/mahfouzhassine8-ops/project-infinity/releases/download/infinity-windows-x64-qa-1/'
ADDONS = {
    'skin.infinity.diggz', 'script.infinity.commandcenter', 'script.infinity.rails',
    'script.infinity.watchedbridge', 'script.infinity.uirepair', 'script.infinity.audiopolicy',
    'script.infinity.live', 'script.kodihealthcenter', 'service.infinity.compat',
    'service.infinity.refresh', 'script.skinshortcuts', 'script.module.tmdbhelper.sync.trakt',
    'resource.images.recordlabels.white', 'resource.images.studios.white',
}
MEDIA = {'splash.jpg', 'icon16x16.png', 'icon32x32.png', 'icon48x48.png',
         'icon80x80.png', 'icon120x120.png', 'icon256x256.png'}


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def check(path, digest):
    if sha(path) != digest:
        raise ValueError(f'Unexpected SHA-256 for {path}')
    return path


def fetch(filename, url, digest):
    path = CACHE / filename
    if not path.exists():
        tmp = path.with_suffix('.part')
        subprocess.run(['curl', '-fsSL', '--proto', '=https', '--retry', '3', url, '-o', tmp], check=True)
        check(tmp, digest).replace(path)
    return check(path, digest)


def safe(path):
    p = PurePosixPath(path)
    if (not p.parts or p.is_absolute() or '..' in p.parts or p.as_posix() != path or
            any(c in path for c in '\\:*?"<>|') or
            any(s.endswith((' ', '.')) or PureWindowsPath(s).is_reserved() for s in p.parts)):
        raise ValueError(f'Invalid Windows payload path {path}')
    return path


def recover(apk):
    """Deterministic allowlist export for replay after the Actions artifact expires."""
    check(apk, QA)
    with zipfile.ZipFile(apk) as z, zipfile.ZipFile(CACHE / BUNDLE, 'w') as out:
        for path in sorted(z.namelist()):
            parts = path.split('/')
            if path.endswith('/') or parts[0] != 'assets':
                continue
            if not ((len(parts) >= 4 and parts[1] == 'addons' and parts[2] in ADDONS)
                    or (len(parts) == 3 and parts[1] == 'media' and parts[2] in MEDIA)):
                continue
            if 'cobra' in path.lower() or path.lower().endswith(('.so', '.dex', '.apk', '.class', '.pyc')):
                raise ValueError('Unexpected non-Windows file ' + path)
            info = zipfile.ZipInfo(safe(path[7:]))
            out.writestr(info, z.read(path), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)


def prepare():
    CACHE.mkdir(exist_ok=True)
    fetch('kodi.exe', 'https://mirrors.kodi.tv/releases/windows/win64/kodi-21.3-Omega-x64.exe', KODI)
    for item in LOCK.values():
        fetch(item['name'], item['url'], item['sha256'])
    expected = (ROOT / 'bundle.sha256').read_text().split()[0]
    if not (CACHE / BUNDLE).exists() and (CACHE / 'QA.apk').exists():
        recover(CACHE / 'QA.apk')
    fetch(BUNDLE, RELEASE + BUNDLE, expected)
