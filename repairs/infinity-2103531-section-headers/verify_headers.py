"""Check the two header parameters against the signed 531 Home shortcuts, offline."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

SKIN = 'assets/addons/skin.infinity.diggz/'
UI = SKIN + 'unified/'
PIN = '206e3c4fbc6f9e4ffbb927eb8c271e197a3afecd8235068fc8f24f159529ea2b'
PATCH = Path(__file__).with_name('headers.patch').resolve()
apk = Path(sys.argv[1])
with apk.open('rb') as f:
    assert hashlib.file_digest(f, 'sha256').hexdigest() == PIN
with zipfile.ZipFile(apk) as z, tempfile.TemporaryDirectory() as tmp:
    assert {e.get('folder') for e in ET.fromstring(z.read(SKIN+'addon.xml')).iter('res')} == {'unified'}
    home = ET.fromstring(z.read(UI+'Home.xml'))
    menu, = [c for c in home.iter('control') if c.get('id') == '9000']
    actions = {t.findtext('label'): a.text for t in menu.iter('item') for a in t.findall('onclick')
               if a.text.startswith('ActivateWindow(')}
    assert len(actions) == 13
    paths = {s: m[1] for s, action in actions.items()
             if (m := re.fullmatch(r'ActivateWindow\(Videos,"([^"]+)",return\)', action))}
    assert set(paths) == {'MOVIES', 'TV SHOWS', 'SPORTS', 'TRAKT MOVIES', 'TRAKT TV',
                          'INFINITY MOVIES', 'INFINITY TV', 'ARCADE'}
    names = [UI+'MyVideoNav.xml', UI+'Variables.xml']
    for n in names:
        z.extract(n, tmp)
    subprocess.run(['git', 'apply', '--whitespace=error', str(PATCH)], cwd=tmp, check=True)
    assert {str(f.relative_to(tmp)) for f in Path(tmp).rglob('*') if f.is_file()} == set(names)
    nav, rules = [Path(tmp,n).read_bytes() for n in names]
    old_nav, old_rules = map(z.read, names)
    print('Signed 531 input SHA-256', PIN)
    for n, new in zip(names, (nav, rules)):
        print(n, hashlib.sha256(z.read(n)).hexdigest(), '->', hashlib.sha256(new).hexdigest())
    assert nav == old_nav.replace(b'name="Title" value="VIDEOS"', b'name="Title" value="$VAR[InfinityVideoSectionTitle]"', 1).replace(
        b'name="Subtitle" value="$VAR[InfinityResumeDirectoryTitle]"', b'name="Subtitle" value="$VAR[InfinityVideoSectionCaption]"', 1)
    header, = ET.fromstring(nav).findall('.//include[@content="InfinitySecondaryHeader"]')
    assert [p.get('value') for p in header] == ['$VAR[InfinityVideoSectionTitle]', '$VAR[InfinityVideoSectionCaption]']
    anchor = b'  <variable name="InfinityResumeDirectoryTitle">'
    begin, end = old_rules.index(anchor), rules.index(anchor)
    assert rules[:begin] + rules[end:] == old_rules
    additions = ET.fromstring(b'<includes>'+rules[begin:end]+b'</includes>')
    assert all(c.tag in ('expression','variable') for c in additions)
    existing = b'\n'.join(z.read(n) for n in z.namelist() if n.startswith(UI) and n.endswith('.xml'))
    assert all(('name="'+c.get('name')+'"').encode() not in existing for c in additions)
    ET.fromstring(rules)
    print('Unchanged Home actions, controls, original variables and header layout')
    print('Other Home windows:', ', '.join(k for k in actions if k not in paths))

# Evaluate only the literal folder predicates used in this patch. Fail on any
# other syntax, including an unescaped Kodi boolean operator inside a URL.
expr = {c.get('name'): c.text for c in additions.findall('expression')}
def matches(cond, url):
    for part in cond.split(' | '):
        ref = re.fullmatch(r'\$EXP\[(\w+)\]', part)
        if ref:
            if matches(expr[ref[1]], url):
                return True
            continue
        op, s = re.fullmatch(r'String\.(IsEqual|StartsWith)\(Container.FolderPath,([^+!|\[\]()]+)\)', part).groups()
        if (url == s if op == 'IsEqual' else url.startswith(s)):
            return True
    return False

def labels(url):
    return tuple(next(c.text for c in v if 'condition' not in c.attrib or matches(c.get('condition'), url))
                 for v in additions.findall('variable'))

original = '$VAR[InfinityResumeDirectoryTitle]'
for name, url in paths.items():
    expected = {'MOVIES': 'Discover', 'TV SHOWS': 'Discover', 'TRAKT MOVIES': 'My Trakt library',
                'TRAKT TV': 'My Trakt library', 'INFINITY MOVIES': 'My library',
                'INFINITY TV': 'My library'}.get(name, original)
    assert labels(url) == (name, expected), name
    if '?' not in url:
        assert labels(url+'/') == labels(url)
    print(name, expected if expected != original else 'existing folder caption')
cc = 'plugin://script.infinity.commandcenter/?action='
for media in ('movie', 'tv'):
    for folder in ('library&media='+media+'&bucket=watchlist', 'library&media='+media+'&bucket=continue',
                   'custom-lists&media='+media):
        assert labels(cc+folder) == ('INFINITY', original)
for other in ('', 'videodb://movies/', cc+'tv-other', cc+'search-provider', cc+'continue',
              'plugin://plugin.video.sporthdme.other/', 'plugin://plugin.program.iagl/other',
              paths['MOVIES'].replace('movieNavigator','movieNavigatorMore'),
              paths['TV SHOWS'].replace('umbrella','other'), 'plugin://plugin.video.umbrella/?action=search'):
    assert labels(other) == ('VIDEOS', original)
for label in ('TV SHOWS','MOVIES','SPORTS','INFINITY MOVIES','INFINITY TV','MOVIES'):
    assert labels(paths[label])[0] == label
print('Passed static header checks on 8 shortcuts, slash variants, 6 subfolders and 10 other paths.')
