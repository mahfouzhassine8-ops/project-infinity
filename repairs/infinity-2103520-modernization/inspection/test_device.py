import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import package  # import retained diagnostic filters before device
import device as d


class Device(unittest.TestCase):
    def test_refuse_wrong_device_version_and_hash(self):
        for value in (b'unauthorized',b'versionCode=2103518',b'fake-hash'):
            def read(*args, **kw):
                return {'get-state': value if value==b'unauthorized' else b'device',
                     'dumpsys': value if value.startswith(b'versionCode') else b'versionCode=2103520',
                     'pm':b'package:/data/app/~~a/infinity/base.apk', 'sha256sum': value}[args[-1] if len(args)==1 else args[1]]
            with self.assertRaises(RuntimeError):
                d.authenticate(read)

    def test_unreadable_not_missing(self):
        out = d.audit(lambda *args,**kw:b'', {'packaged':{}})
        self.assertIsNone(out['user_addons'])
        self.assertNotIn('required_but_unobserved',out)

    def test_select_only_expected_metadata(self):
        manifest = b'<addon id="script.diggzportal" version="10.24.57"><requires><import addon="tmdbm.trailers"/></requires><extension point="kodi.context.item"><label>private</label></extension></addon>'
        raw = b'READY\nscript.diggzportal '+base64.b64encode(manifest)+b'\nother '+base64.b64encode(manifest)
        settings = b'<settings><setting id="buildversion">42.7</setting><setting id="password">private</setting></settings>'
        out = d.audit(lambda *a,**kw:raw if 'echo READY' in a[1] else settings,
                      dict(packaged={},layouts={},entrypoints={}))
        self.assertEqual(out['unreadable_or_mismatched'],1)
        self.assertEqual(out['required_but_unobserved'],{'script.diggzportal':['tmdbm.trailers']})
        self.assertEqual(out['default_profile_only']['chef'],{'buildversion':'42.7'})
        self.assertNotIn('private',json.dumps(out))
        with self.assertRaises(ValueError):
            d.xml(b'<!DOCTYPE a><x/>')

    def test_layout_excludes_values_and_comments(self):
        data = b'<onclick>ActivateWindow(Videos,plugin://tmdbm.trailers/?mode=feed&amp;key=private)</onclick><!-- plugin://secret.x -->'
        row = d.layout(data)
        self.assertEqual(row['addons'],['tmdbm.trailers'])
        self.assertEqual(row['selectors'],['feed'])
        self.assertNotIn('private',str(row))

    def test_snapshot_requires_foreground(self):
        with tempfile.TemporaryDirectory() as folder, patch('builtins.input',return_value='YES'):
            self.assertIsNone(d.snapshot(lambda *args:b'mCurrentFocus=other.app/',Path(folder),'front'))
            self.assertFalse(list(Path(folder).iterdir()))

    def test_packaged_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            exe = folder/'adb'
            events = [
                '12-10 10:00:01.300 12 14 I Kodi: InfinityStartupTrace stage=interpreter.create request=1 invoker=3 tid=143 us=500 value=0 flags=1 tracked=1 addon=script.example',
                '12-10 10:00:02.100 12 99 I InfinityPersistenceMutex: phase=waiting ticket=2 tid=143 site=2 line=201 started_us=1000 observed_us=200000 wait_us=199000 owner_ticket=1 owner_tid=901 owner_site=1 owner_line=157 acquired_us=400',
                '12-10 10:00:03.450 12 22 I Kodi: INFINITY_SAVED_NAVIGATION '+json.dumps(dict(schema=1,stage='continue_navigation',epoch_ms=90,monotonic_ms=8,boundary='recovery_required',outcome='remembered_route_fingerprint_mismatch')),
                '12-10 10:00:03.451 12 22 I Kodi: https://private.invalid/?password=SECRET']
            exe.write_text("""#!/usr/bin/env python3
import sys,time
a=sys.argv
assert a[1]=='-d'
if a[2]=='get-state':print('device')
elif a[2]=='shell':print({'dumpsys':'versionCode=2103520','pm':'package:/data/app/example/base.apk','sha256sum':'"""+d.APK+"""'}[a[3]])
elif a[2]=='logcat':
 print("""+repr('\n'.join(events))+""",flush=True)
 time.sleep(20)
elif a[2]=='exec-out':
 assert 'echo READY' in a[3]
 time.sleep(0.4)
else:raise Exception()
""")
            exe.chmod(0o700)
            import os
            pyz=folder/'capture.pyz'
            pyz.write_bytes(Path(sys.argv[1]).read_bytes())
            subprocess.run([sys.executable,str(pyz)],input=b'\n\n\n',check=True,timeout=10,
                           env=dict(os.environ,PATH=str(folder)+os.pathsep+os.environ['PATH']))
            with zipfile.ZipFile(next(folder.glob('*/*.zip'))) as z:
                self.assertEqual(sorted(z.namelist()), ['events.txt','inventory.json'])
                self.assertEqual(json.loads(z.read('inventory.json'))['filtered_counts'],
                                 dict(navigation=1,mutex=1,startup=1))
                self.assertNotIn(b'SECRET',z.read('events.txt'))


if __name__=='__main__':
    unittest.main(argv=[sys.argv[0]])
