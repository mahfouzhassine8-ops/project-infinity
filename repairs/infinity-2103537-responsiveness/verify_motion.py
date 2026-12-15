"""Focused skin and motion contract against the exact signed input."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import sys
import xml.etree.ElementTree as ET

import skin

base = Path(sys.argv[1])
with base.open('rb') as fp:
    assert hashlib.file_digest(fp,'sha256').hexdigest() == skin.BASE
receipt = json.loads((skin.HERE/'approved.json').read_bytes())
qa = skin.edited(base,'QA')
# Two existing metadata discrepancies in the signed APK. Pin both sides.
original_drift = {
    'unified/DialogVideoInfo.xml': ('5e79e8db63567c27753d8d058382d20ecc74b2bb21a32be2e96ebe1261f22b32',
                                    '058f7ab3152b91a18ab1aef747a6e70e13c05a47333a532ee2a11b056c1e39e8'),
    'unified/script-skinshortcuts-includes.xml': ('544425b90d3cdccbf21b01b2cfff0f673fc592091dd8e3e8b83f53d5411dea18',
                                                 '041cf4797533e3b94594560f819f79f3fb47fa9da16f8bdf33e1d1687ac357e2'),
}
for kind in ('QA','Recovery'):
    assets, hashes = skin.changes(base,kind)
    assert hashes == receipt[kind]
    assert len(assets)==(8 if kind=='QA' else 3)
    manifest = json.loads(assets[skin.SKIN+skin.MANIFEST])
    with ZipFile(base) as z:
        baseline = json.loads(z.read(skin.SKIN+skin.MANIFEST))['protected_files']
        assert len(baseline)==949 and set(baseline)==set(manifest['protected_files'])
        for path, expected in manifest['protected_files'].items():
            key=skin.SKIN+path
            actual=skin.digest(z.read(key))
            if path in original_drift:
                assert (baseline[path],actual)==original_drift[path]
                assert key not in assets and expected==baseline[path]
            else:
                assert actual==baseline[path] and (skin.digest(assets[key]) if key in assets else actual)==expected,key
    print(kind,'947 protected hashes match. Both pre-existing mismatches identical to 537.')
def plain(root):
    for node in root.iter():
        if node.text and not node.text.strip():
            node.text=None
        node.tail=None
    return ET.tostring(root)

def clean(root):
    for group in root.iter():
        for el in list(group):
            if el.tag=='animation' or (el.tag=='include' and el.text=='WindowOpenCloseAnimation'):
                group.remove(el)

with ZipFile(base) as z:
    for file in skin.FILES:
        key=skin.SKIN+file
        orig,new=map(ET.fromstring,(z.read(key),qa[key]))
        if file.endswith('Unified.xml'):
            for i in skin.FEEDS:
                path=f'variable[@name="InfinityP0HomeFeed{i}"]/value'
                old,node=orig.find(path),new.find(path)
                section='movies' if i.endswith('1') else 'tvshows'
                assert node.text==old.text and f'&section={section}&reload=' in node.text
                assert node.get('condition')==(f'Integer.IsGreater(Container({i}).NumItems,0) | '
                    f'Container({i}).IsUpdating | Control.IsVisible({i})')
                node.set('condition',old.get('condition'))
            assert len(skin.FEEDS)==8
        else:
            combined=[a for a in new.iter('animation') if a.get('condition','').startswith(skin.MOTION) and a.get('type')]
            for a in combined:
                assert a.get('reversible')=='false'
                assert [e.get('type') for e in a]==['fade','slide']
                assert all(int(e.get('time'))<=205 and not e.get('delay') for e in a)
                if a.get('type')=='WindowClose':
                    assert int(a[1].get('time'))<=96
                else:
                    assert a[0].get('end')=='100' and a[1].get('end')=='0,0'
            if file.endswith('/Home.xml'):
                panels={p.get('id') for p in new.iter('control') if p.find('animation[@type="Visible"]') is not None}
                assert set(skin.FEEDS)<=panels and len(panels)>32
                assert len(combined)==len(panels)+1
                assert 'Window.Previous(videos)' in new.find('.//control[@id="40001"]/animation').get('condition')
                print(len(panels),'section panels, eight Latest Releases gates and Home return')
            elif '1198_' in file:
                assert len(combined)==2
                timing=new.find('.//control[@id="1198899"]/scrolltime')
                assert timing.attrib=={'tween':'cubic','easing':'out'} and timing.text=='180'
                timing.attrib.clear()
            elif file.endswith('MyVideoNav.xml'):
                assert len(combined)==5
                assert sum(a.get('type')=='WindowOpen' for a in combined)==3
            else:
                assert len(combined)==1
            clean(orig)
            clean(new)
        assert plain(orig)==plain(new),file
print('Layout, button and focus actions, navigation, feed URLs, limits and other provider gates preserved')
