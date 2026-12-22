"""Build the private, portable Windows distribution without executing it."""
import ast
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from inputs import ADDONS, BUNDLE, CACHE, LOCK, ROOT, check, prepare, safe, sha
import win_controls
import win_identity
import win_layout

OUT = ROOT / 'out'
APP = OUT / 'app'
ENGINE = 'fef16f362aa405ab83fe7e7f34948c3b062df9d0701eb883f7834301562fe0ae'
VC = 'cc0ff0eb1dc3f5188ae6300faef32bf5beeba4bdd6e8e445a9184072096b713b'
# Android's native policy hooks have no equivalent property consumer in desktop Kodi.
EXCLUDED = {'script.infinity.audiopolicy', 'service.infinity.refresh'}


def extract(source, dest, allowed):
    with zipfile.ZipFile(CACHE / source) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            name = safe(info.filename)
            if name.split('/')[0] not in allowed:
                raise ValueError('Unexpected dependency root ' + name)
            target = dest / name
            if target.exists() and not name.startswith('media/'):
                raise ValueError('File collision ' + name)
            z.extract(info, dest)


def defaults(path, values):
    doc = ET.parse(path, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    for key, (old, new) in values.items():
        node = doc.find(f".//setting[@id='{key}']/default")
        if node is None or node.text != old:
            raise ValueError('Unexpected Kodi default ' + key)
        node.text = new
    doc.write(path, encoding='utf-8', xml_declaration=True)


def version(v):
    return tuple(int(i) for i in re.findall('[0-9]+', v.split('+')[0]))


def check_addons(expected):
    enabled = ET.parse(APP / 'system/addon-manifest.xml')
    nodes = {p.parent.name: ET.parse(p).getroot() for p in sorted((APP / 'addons').glob('*/addon.xml'))}
    if set(nodes) != {n.text for n in enabled.findall('addon')}:
        raise ValueError('System add-on manifest mismatch')
    versions = {k: a.attrib['version'] for k, a in nodes.items()}
    for name, a in nodes.items():
        if name != a.get('id'):
            raise ValueError('Add-on id mismatch ' + name)
        platform = a.findtext('extension/platform', 'all').lower().split()
        if not {'windows', 'windows-x86_64', 'all', 'windx'} & set(platform):
            raise ValueError((name, platform))
        for imp in a.findall('requires/import'):
            if imp.get('optional') == 'true':
                continue
            dep = imp.attrib['addon']
            if dep not in versions or version(versions[dep]) < version(imp.get('version', '0')):
                raise ValueError((name, dep, versions.get(dep), imp.attrib))
        for ext in a.findall('extension'):
            lib = ext.get('library_windows', ext.get('library'))
            if lib and name in expected and not (APP/'addons'/name/lib).exists():
                raise ValueError(f'Missing {name}/{lib}')
    if not expected.issubset(nodes):
        raise ValueError('Missing add-on')
    total = 0
    for name in sorted(expected):
        for p in sorted((APP / 'addons' / name).rglob('*.py')):
            ast.parse(p.read_bytes(), filename=str(p), feature_version=(3, 8))
            total += 1
    print('Windows add-on dependency closure', len(versions), 'Python 3.8 syntax files', total)
    return versions


def stage():
    prepare()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    subprocess.run([shutil.which('7z'), 'x', str(CACHE / 'kodi.exe'), '-o'+str(APP), '-y'], check=True)
    check(APP / 'kodi.exe', ENGINE).rename(APP / 'InfinityEngine.bin')
    check(APP / '$TEMP/vcredist/vcredist_x64.exe', VC).rename(OUT / 'vc_redist.x64.exe')
    for path in ('$PLUGINSDIR', '$TEMP', 'addons/service.xbmc.versioncheck'):
        shutil.rmtree(APP / path)
    for path in ('AppxManifest.xml', 'Uninstall.exe', 'zlibd.dll'):
        (APP / path).unlink()
    for stub in (APP / 'system/Python/Lib/distutils/command').glob('wininst-*.exe'):
        stub.unlink()  # Legacy Python package installers, unused by Kodi
    extract(BUNDLE, APP, {'addons', 'media'})
    addons = APP / 'addons'
    for name in EXCLUDED:
        shutil.rmtree(addons / name)
    expected = ADDONS - EXCLUDED
    for key, item in LOCK.items():
        name = key.split('+')[0]
        extract(item['name'], addons, {name})
        expected.add(name)
    manifest = APP / 'system/addon-manifest.xml'
    doc = ET.parse(manifest)
    for n in list(doc.getroot()):
        if n.text == 'service.xbmc.versioncheck':
            doc.getroot().remove(n)
    for name in sorted(expected - {n.text for n in doc.findall('addon')}):
        ET.SubElement(doc.getroot(), 'addon', optional='true').text = name
    ET.indent(doc)
    doc.write(manifest, encoding='utf-8', xml_declaration=True)
    defaults(APP / 'system/settings/settings.xml', {
        'lookandfeel.skin': ('skin.estuary', 'skin.infinity.diggz'),
        'general.addonupdates': ('0', '1'),
        'services.devicename': ('Kodi', 'Infinity'),
        'input.enablemouse': ('true', 'true'),
        'input.enablejoystick': ('true', 'true'),
        'videoplayer.usedxva2': ('true', 'true'),
    })
    identity = win_identity.adapt(APP)
    layout = win_layout.adapt(APP)
    controls = win_controls.adapt(APP)
    win_identity.verify(APP, identity)
    versions = check_addons(expected)
    data = dict(addons=versions, module_sha256=identity, layout=layout, directinput_maps=controls,
                windows_engine_sha256=sha(APP / 'InfinityEngine.bin'), vc_redist_sha256=VC)
    (OUT/'COMPONENTS.json').write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')
    print('Windows engine, add-ons, desktop layouts and module manifest staged', identity)


if __name__ == '__main__':
    stage()
