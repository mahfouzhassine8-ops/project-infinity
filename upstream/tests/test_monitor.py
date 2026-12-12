import datetime as dt
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor as m


class Monitor(unittest.TestCase):
    def test_signing_source(self):
        runtime = m.TARGET['runtime']
        self.assertEqual(runtime['version_code'], 2103520)
        self.assertEqual(runtime['source_commit'], '497981978f880eea79fbc4a5dcd308c7725590e8')
        self.assertEqual(runtime['apk_sha256'], '6fde8ec9abe3bd4cf0b6a669fb39f91378d1f3bd9ae56075b97268757df3a3b6')
        self.assertFalse(runtime['accepted'])

    def test_release_channels(self):
        api = Mock()
        api.pages.return_value = [dict(tag_name=tag, draft=False, prerelease=pre) for tag, pre in
                                  [('22.0-Piers', False), ('22.1-Piers', True)]]
        tags = {'21.3-Omega': m.TARGET['upstream']['commit'], '22.0-Piers': '1'*40,
                '22.1-Piers': '2'*40, '23.0-Z': '3'*40, '22.0rc2-Piers': '4'*40}
        with patch.object(m.watch, 'read_official_tags', return_value=tags):
            result = m.stable(api)
        self.assertEqual([r['tag'] for r in result['published_release']], ['22.0-Piers'])
        self.assertEqual([r['tag'] for r in result['source_tag_only']], ['23.0-Z'])

    def test_tip_pin_and_window(self):
        api = Mock()
        api.request.return_value = dict(sha='b'*40)
        api.pages.return_value = [dict(sha='e'*40, parents=[{}], commit=dict(message='Python callback'))]
        out = m.nightly(api, 'Piers', 'time')
        self.assertEqual(out['candidates']['e'*40]['review'], ['scripts'])
        api.request.assert_called_once_with('/repos/xbmc/xbmc/commits/Piers')
        api.pages.assert_called_once_with('/repos/xbmc/xbmc/commits?sha='+'b'*40+'&since=time')

    def test_catalog_identity_and_metadata(self):
        old = b'<addons><addon id="repository.diggz" version="29"/></addons>'
        new = old.replace(b'/>', b'><requires/></addon>')
        for bad in (b'<addons/>', b'<!DOCTYPE x>'+old, old.replace(b'29', b'@x')):
            with self.assertRaises(RuntimeError):
                m.catalog(bad)
        with patch.object(m, 'index', side_effect=[old, new]), patch.object(m, 'tip', return_value='5'*40), \
             patch.dict(m.TARGET['diggz'], index_sha256=hashlib.sha256(old).hexdigest()):
            self.assertEqual(m.diggz(None)['changes'], {'repository.diggz': ['29','29']})

    def test_one_failed_channel_does_not_hide_others(self):
        def nightly(api, branch, since):
            if branch == 'master':
                raise RuntimeError('private details')
            return dict(tip='a'*40, candidates={}, commits_including_merges=0)
        with tempfile.TemporaryDirectory() as tmp, patch.object(m, 'nightly', side_effect=nightly), \
             patch.object(m, 'stable', return_value={'published_release': []}), \
             patch.object(m, 'diggz', return_value=dict(tip='c'*40, changes={})):
            folder = Path(tmp)
            self.assertTrue(m.report(None, dt.datetime.now(dt.timezone.utc), folder))
            self.assertEqual(len(list(folder.glob('*.json'))), 4)
            self.assertEqual(json.loads((folder/'Piers.json').read_text())['tip'], 'a'*40)
            summary = (folder/'summary.md').read_text()
            self.assertIn('**master** — UNAVAILABLE', summary)
            self.assertNotIn('private details', summary)
