"""Compare the two actual Trakt Home tabs to the signed 535 input."""
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import hashlib
import json
import sys

import skin

apk = Path(sys.argv[1])
with apk.open('rb') as f:
    assert hashlib.file_digest(f,'sha256').hexdigest() == skin.BASE
key = skin.SKIN + 'unified/Home.xml'
with ZipFile(apk) as z:
    original = z.read(key)
out = {}
for role in ('QA','Recovery'):
    data, delta = skin.changes(apk,role)
    assert set(data) == set(delta) == {skin.SKIN+k for k in skin.META} | ({key} if role == 'QA' else set())
    out[role] = delta

data, _ = skin.changes(apk,'QA')
changed = data[key]
assert original.count(b'Umbrella - ') == 4
assert changed == original.replace(b'>Umbrella - ', b'>') and b'Umbrella - ' not in changed
restore = changed
root = ET.fromstring(changed)
home = root.find('.//control[@id="9000"]')
titles = {'traktmovies': ('Trakt Watchlist','Collection'), 'trakttv': ('Next Episodes','Progress Shows')}
seen = set()
for item in home.iter('item'):
    area = item.findtext('./property[@name="section"]')
    if area not in titles:
        continue
    if item.findtext('./property[@name="hubsource"]') == 'infinity':
        for prop in ('widgetName','widgetName.2'):
            assert item.findtext('./property[@name="'+prop+'"]').startswith('Infinity - ')
        continue
    assert area not in seen and item.findtext('./property[@name="hubsource"]') == 'trakt'
    assert any('plugin://plugin.video.umbrella/' in o.text for o in item.findall('onclick'))
    for prop, name in zip(('widgetName','widgetName.2'),titles[area]):
        assert item.findtext('./property[@name="'+prop+'"]') == name
        tag = ('<property name="'+prop+'">').encode()
        val = name.encode()+b'</property>'
        assert restore.count(tag+val) == 1
        restore = restore.replace(tag+val,tag+b'Umbrella - '+val)
        print(area, prop, name)
    seen.add(area)
assert seen == set(titles) and restore == original
print('Four visible headings. Reversing only those four labels reproduces Home.xml byte for byte.')
if '--record' in sys.argv:
    Path(__file__).with_name('approved.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
else:
    assert out == json.loads(Path(__file__).with_name('approved.json').read_text())
