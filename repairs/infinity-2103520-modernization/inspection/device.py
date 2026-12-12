"""Host-side USB inspection of a signed 520 installation. No ADB writes."""
import base64
import collections
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile

from filter_fold_trace import filtered_lines

PACKAGE = 'com.projectinfinity.kodi'
BASE = '/sdcard/Android/data/' + PACKAGE + '/files/.kodi'
APK = '6fde8ec9abe3bd4cf0b6a669fb39f91378d1f3bd9ae56075b97268757df3a3b6'
NAME = re.compile(r'[a-zA-Z0-9_+-][a-zA-Z0-9_.+-]{0,149}')
VERSION = re.compile(r'[0-9a-zA-Z._+~-]{1,64}')
SKIN = 'skin.infinity.diggz'
CC = 'script.infinity.commandcenter'
HEALTH = 'script.kodihealthcenter'
XMLS = ('Home.xml', 'DialogVideoInfo.xml', 'MyVideoNav.xml', 'DialogContextMenu.xml',
        'script-skinshortcuts-includes.xml', 'Variables_Widgets.xml', 'Includes_SelectorNative.xml')
ALLOWED_ROUTES = ('feed', 'live', 'history', 'music', 'play', 'search', 'trending', 'trailers',
                  'diggzportal', 'diggzportaltvinfo', 'diggzportalepisodeinfo', 'extendedinfo',
                  'extendedtvinfo', 'seasoninfo', 'episodeinfo', 'youtube', 'continue', 'watchlist')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def xml(raw):
    if not raw or b'<!DOCTYPE' in raw.upper() or b'\0' in raw:
        raise ValueError('Unsupported XML')
    return ET.fromstring(raw.decode('utf-8-sig'))


def manifest(raw):
    element = xml(raw)
    name, version = element.get('id', ''), element.get('version', '')
    if element.tag != 'addon' or not NAME.fullmatch(name) or not VERSION.fullmatch(version):
        raise ValueError('Unrecognized manifest')
    deps = {r.get('addon'): (r.get('version') or '0') for r in element.findall('requires/import')
            if r.get('optional') != 'true' and NAME.fullmatch(r.get('addon', ''))
            and VERSION.fullmatch(r.get('version') or '0')}
    points = sorted({e.get('point') for e in element.findall('extension')
                     if NAME.fullmatch(e.get('point',''))})
    return name, dict(version=version, sha256=digest(raw), requires=deps, extensions=points)


def layout(raw):
    # Static references may include conditionally hidden or disabled commands.
    text = raw.decode('utf-8-sig', errors='replace')
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    references = re.findall(r'(?:plugin://|(?:RunScript|RunAddon|RunPlugin)\(\s*["\x27]?)([a-zA-Z0-9_.-]+)', text, re.I)
    routes = re.findall(r'(?:[?&,]|&amp;)(?:mode|info|action)=([a-z_]+)\b', text, re.I)
    return dict(sha256=digest(raw), addons=sorted({n for n in references if NAME.fullmatch(n) and '.' in n}),
                selectors=sorted(set(routes).intersection(ALLOWED_ROUTES)),
                tags=dict(collections.Counter(re.findall(
                    r'<(onclick|oninfo|onload|onfocus|oncontextmenu|content|item|category)\b', text, re.I))))


def reference(package):
    # The distributed collector carries only this public, signed-package inventory.
    if digest(package.read_bytes()) != APK:
        raise ValueError('Unexpected baseline APK')
    with zipfile.ZipFile(package) as z:
        names = set(z.namelist())
        packages = dict(manifest(z.read(n)) for n in names
                        if re.fullmatch(r'assets/addons/[^/]+/addon.xml', n))
        prefix = 'assets/addons/' + SKIN + '/unified/'
        layouts = {n: layout(z.read(prefix+n)) for n in XMLS if prefix+n in names}
        entries = {n[len('assets/addons/'):]: digest(z.read(n)) for n in names
                   if re.fullmatch(r'assets/addons/(?:script\.infinity\.commandcenter|script\.kodihealthcenter|service\.infinity\.compat)/(?:default|service|plugin|resume_hub|saved_navigation|layout_service)\.py', n)}
    return dict(packaged=packages, layouts=layouts, entrypoints=entries)


def usb(exe, *args, timeout=25):
    p = subprocess.run([exe, '-d', *args], capture_output=True, timeout=timeout)
    return p.stdout if p.returncode == 0 else b''


def authenticate(read):
    if read('get-state').strip() != b'device':
        raise RuntimeError('Connect one unlocked USB Fold and authorize ADB on the phone.')
    package = read('shell', 'dumpsys', 'package', PACKAGE)
    version = re.search(rb'^\s*versionCode=(\d+)\b', package, re.M)
    if not version or version[1] != b'2103520':
        raise RuntimeError('This requires the existing 2103520 installation. No inspection performed.')
    paths = read('shell', 'pm', 'path', PACKAGE).decode('ascii', 'replace').splitlines()
    if len(paths) != 1 or not re.fullmatch(r'package:/data/app/[A-Za-z0-9/_=.+~-]+/base.apk', paths[0]):
        raise RuntimeError('Could not verify a single installed APK.')
    actual = read('shell', 'sha256sum', paths[0][8:], timeout=90).split()
    if not actual or actual[0].decode('ascii','replace') != APK:
        raise RuntimeError('The 520 APK hash could not be verified. No inspection performed.')


def read_file(read, path, limit):
    if not re.fullmatch(r'[A-Za-z0-9._+/-]+', path) or '..' in path.split('/'):
        raise ValueError('Unexpected component path')
    full = BASE + '/' + path
    # Do not follow symlinked files or addon roots.
    dirs = path.split('/')
    guards = ' && '.join('test ! -L '+BASE+'/'+ '/'.join(dirs[:i]) for i in range(1,len(dirs)+1))
    data = read('exec-out', guards + ' && test -f ' + full + ' && head -c ' + str(limit+1) + ' ' + full + ' 2>/dev/null')
    return data if len(data) <= limit else b''


def scan_manifests(read):
    # One constant USB request. Never interpolate a filename into a shell command.
    command = ('cd ' + BASE + '/addons 2>/dev/null || exit 1; echo READY; '
               'for d in *; do f="$d/addon.xml"; [ -f "$f" ] && [ ! -L "$d" ] && [ ! -L "$f" ] || continue; '
               'printf "%s " "$d"; head -c 524289 "$f" | base64 | tr -d "\\r\\n"; echo; done')
    data = read('exec-out', command, timeout=150).splitlines()
    packages, invalid = {}, 0
    if not data or data[0].strip() != b'READY':
        return None, 0
    for line in data[1:]:
        try:
            folder, encoded = line.split(b' ', 1)
            value = base64.b64decode(encoded, validate=True)
            if len(value) > 524288:
                raise ValueError('Oversized manifest')
            name, record = manifest(value)
            if folder.decode('ascii') != name or name in packages:
                raise ValueError('Ambiguous add-on directory')
            packages[name] = record
        except (ValueError, ET.ParseError, LookupError):
            invalid += 1
    return packages, invalid


def settings(read, path, keys):
    try:
        root = xml(read_file(read, path, 2**20))
    except (ValueError, ET.ParseError, LookupError):
        return {}
    result = {}
    for el in root.iter('setting'):
        key = el.get('id')
        if key not in keys:
            continue
        value = re.sub(r'\[[^\]]*\]', '', el.text or el.get('value','')).strip()
        if key == 'buildname':
            if re.fullmatch(r'[A-Za-z0-9 ._+()\-]{1,72}',value) and re.search(r'(diggz|xenon|auraflix|no build installed)', value, re.I):
                result[key] = value
        elif (NAME if key == 'lookandfeel.skin' else VERSION).fullmatch(value):
            result[key] = value
    return result


def audit(read, ref):
    packages, rejected = scan_manifests(read)
    state = dict(version=2103520, apk_sha256=APK, user_addons=packages,
                 unreadable_or_mismatched=rejected, user_data_access='unavailable' if packages is None else 'manifest_directory_only',
                 **{'core_manifests': {k:v['version'] for k,v in ref['packaged'].items() if k.startswith('xbmc.')}})
    if packages is None:
        return state
    visible = {**ref['packaged'], **packages}
    state['addon_manifest_differences'] = {k:ref['packaged'][k]['version'] for k in packages
                                         if k in ref['packaged'] and packages[k]['sha256'] != ref['packaged'][k]['sha256']}
    state['required_but_unobserved'] = {k:sorted(set(v['requires']) - visible.keys()) for k,v in visible.items()
                                       if set(v['requires']) - visible.keys()}
    state['default_profile_only'] = dict(
        skin=settings(read, 'userdata/guisettings.xml', {'lookandfeel.skin'}),
        chef=settings(read, 'userdata/addon_data/plugin.program.chef21/settings.xml', {'buildname','buildversion'}))
    state['entrypoint_matches'] = {}
    for name, sha in ref['entrypoints'].items():
        if name.split('/')[0] in packages:
            raw = read_file(read,'addons/'+name,1024**2)
            state['entrypoint_matches'][name] = digest(raw)==sha if raw else None
    state['layouts'] = {}
    for skin in [SKIN, 'skin.xenon2', 'skin.auraflix', 'skin.diggzflix2']:
        if skin not in packages and skin != SKIN:
            continue
        folder = 'unified' if skin == SKIN else '1080i' if skin=='skin.auraflix' else '16x9'
        group = {}
        for name in XMLS:
            raw = read_file(read,'addons/'+skin+'/'+folder+'/'+name,8*1024**2) if skin in packages else b''
            value = layout(raw) if raw else ref['layouts'].get(name) if skin == SKIN and skin not in packages else None
            if value:
                group[name] = dict(value, source='external' if raw else 'apk',
                                   unobserved=sorted(set(value['addons'])-visible.keys()))
        state['layouts'][skin] = group
    return state


def snapshot(read, folder, side):
    # User-confirmed, local only. No screenshots in the shareable report.
    if input('Show Infinity only on the '+side+' display. Type YES for a private screenshot or Enter to skip: ').strip() != 'YES':
        return None
    focus = read('shell','dumpsys','window','windows')
    if not re.search(rb'mCurrentFocus=.*?\bcom\.projectinfinity\.kodi/', focus):
        print('Infinity focus could not be confirmed. Skipping this screenshot.')
        return None
    png = read('exec-out','screencap','-p')
    if len(png) < 24 or not png.startswith(b'\x89PNG\r\n\x1a\n'):
        return None
    (folder / (side+'-PRIVATE.png')).write_bytes(png)
    return struct.unpack('>II', png[16:24])


def main():
    here = Path(sys.argv[0]).resolve().parent
    exe = shutil.which('adb') or next((str(p) for p in [here/'platform-tools/adb.exe', Path.home()/'Downloads/platform-tools/adb.exe']
                                       if p.is_file()), None)
    if not exe:
        raise RuntimeError('Put the official platform-tools folder in Downloads or put adb on PATH.')
    def read(*args, **kw):
        return usb(exe, *args, **kw)
    authenticate(read)
    with zipfile.ZipFile(sys.argv[0]) as archive:
        ref = json.loads(archive.read('reference.json'))
    folder = Path(tempfile.mkdtemp(prefix='Infinity-520-',dir=here))
    trace = folder/'events.txt'
    stats = collections.Counter()
    with subprocess.Popen([exe,'-d','logcat','-v','threadtime','-T','1','Kodi:I','InfinityPersistenceMutex:I','*:S'],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                          encoding='utf-8',errors='replace') as reader:
        def collect():
            with trace.open('x',encoding='utf-8') as sink:
                for row in filtered_lines(reader.stdout):
                    stats['navigation' if row.startswith('{') else 'mutex' if ' InfinityPersistenceMutex ' in row else 'startup'] += 1
                    sink.write(row+'\n')
                    sink.flush()
        worker = threading.Thread(target=collect,daemon=True)
        worker.start()
        try:
            print('Verified signed 520. Capture running. Open Infinity normally if needed. No app actions are automated.')
            report = audit(read,ref)
            if report['user_addons'] is None:
                print('Android did not expose the external manifests. No permission changes attempted.')
            else:
                print('External manifests read:',len(report['user_addons']))
            print('If Empty Shell occurs, leave it visible for 20 seconds. No need to create or restore any records.')
            print('Only if an old failing title exists and you want its decision recorded, select it normally.')
            input('Press Enter when ready to finish the trace. ')
            report['display_pixels'] = {side:snapshot(read,folder,side) for side in ('front','inner')}
            report['stream_ended_early'] = reader.poll() is not None
        finally:
            if reader.poll() is None:
                reader.terminate()
            worker.join(5)
    if worker.is_alive() or not trace.exists():
        raise RuntimeError('The local log reader did not complete.')
    report['filtered_counts'] = dict(stats)
    output = folder/'Infinity-520-review.zip'
    with zipfile.ZipFile(output,'x',zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('inventory.json',json.dumps(report,sort_keys=True,indent=2))
        archive.write(trace,'events.txt')
    print('Filtered events:',dict(stats) or 'none')
    print('Review and share only', output)
    print('Screenshots stay separate and private. No diagnostic upload was made.')


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, KeyboardInterrupt, EOFError, subprocess.SubprocessError) as exc:
        print(str(exc) if isinstance(exc,RuntimeError) else 'Inspection interrupted or USB unavailable. No app changes made.')
        sys.exit(1)
