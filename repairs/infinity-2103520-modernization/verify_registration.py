"""Compile the exact staged registration block against signed 520 members and disposable SQLite."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from check_registration import checked_source, OBSERVED, APK_SHA
from native.stage import PINS

HERE = Path(__file__).resolve().parent


def main(apk, source, manifest, staged, sqlite_include):
    assert hashlib.sha256(apk.read_bytes()).hexdigest() == APK_SHA
    schema, _ = checked_source(source, manifest)
    key = 'xbmc/addons/AddonManager.cpp'
    manager = (staged/key).read_bytes()
    assert hashlib.sha256(manager).hexdigest() == PINS[key]['after']
    block = manager.decode().split('bool CAddonMgr::Init()',1)[1].split(
        '#if defined(TARGET_ANDROID)',1)[1].split('#endif',1)[0]
    targets, digests = [], []
    contracts = (source/'xbmc/platform/android/activity/InfinityScriptCheckpointContracts.cpp').read_text()
    with zipfile.ZipFile(apk) as z:
        for name in OBSERVED[:3]:
            prefix = 'assets/addons/'+name+'/'
            member = ET.fromstring(z.read(prefix+'addon.xml'))
            assert member.get('id') == name
            targets.append('{"'+name+'","'+member.attrib['version']+'"}')
            for path in z.namelist():
                if path.startswith(prefix) and path.endswith(('.py','/addon.xml')):
                    digest = hashlib.sha256(z.read(path)).hexdigest()
                    digests.append('special://xbmc/'+path[len('assets/'):]+' '+digest)
                    if path.endswith(('compat/service.py','compat/compat_runtime.py','compat/checkpoint_runtime.py')):
                        assert digest in contracts
    text = (HERE/'native/register.cpp.in').read_text()
    text = text.replace('@@DDL@@',schema).replace('@@TARGETS@@',','.join(targets)).replace('@@BLOCK@@',block)
    with tempfile.TemporaryDirectory() as folder:
        exe = Path(folder)/'registration'
        subprocess.run(['g++','-std=c++17','-I',sqlite_include,'-x','c++','-',
                        '-l:libsqlite3.so.0','-lcrypto','-o',exe],check=True,text=True,input=text)
        subprocess.run([exe],input='\n'.join(digests),text=True,check=True,timeout=10)
    print('Signed manifests and Python members checked',len(digests))


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
