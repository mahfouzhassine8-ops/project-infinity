"""Check both rows, including the previously overlooked inner directory name."""
import hashlib, json, re, sys, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
import skin

apk = Path(sys.argv[1])
with apk.open('rb') as f:
    assert hashlib.file_digest(f,'sha256').hexdigest() == skin.BASE
qa, qdelta = skin.changes(apk,'QA')
_, rdelta = skin.changes(apk,'Recovery')
assert len(qdelta)==5 and len(rdelta)==3
d=skin.SKIN+'unified/'
with zipfile.ZipFile(apk) as z:
    def xml(name, before=False):
        key=d+name+'.xml'
        return ET.fromstring(z.read(key) if before or key not in qa else qa[key])
    def var(root,key):
        return root.find('./variable[@name="'+key+'"]')
    sources = ['View_50_List','Includes_InfinityMediaLists']
    for source in sources:
        labels=[l for l in xml(source).iter('label') if l.text=='$VAR[InfinityResumeDirectoryTitle]']
        assert len(labels)==3, source
    v=xml('Variables')
    root=var(v,'InfinityResumeDirectoryTitle')
    assert var(xml('Variables',True),'InfinityResumeDirectoryTitle')[-1].text=='$INFO[Container.FolderName]'
    cinema=var(xml('Includes_CinemaBrowse'),'InfinityCinemaBrowseTitle')
    crumb=var(v,'BreadcrumbsVar')
    assert '$LOCALIZE[587]' in crumb[0].text
    assert all('$VAR[InfinityResumeDirectoryTitle' in x.text for x in (cinema[0],crumb[0],crumb[1]))
    exp={x.get('name'):x.text for x in v.findall('expression')}
    def route(url):
        for row in root[:4]:
            key=re.fullmatch(r'\$EXP\[(\w+)\]',row.get('condition'))[1]
            prefix=re.fullmatch(r'String.StartsWith\(Container.FolderPath,([^()]+)\)',exp[key])[1]
            if url.startswith(prefix):return key,row.text
        return None
    expected={'MOVIES':'Discover Movies','TV SHOWS':'Discover TV Shows','TRAKT MOVIES':'Trakt Movies','TRAKT TV':'Trakt TV Shows'}
    main=xml('Home').find('.//control[@id="9000"]')
    matched=set()
    for item in main.iter('item'):
        name=item.findtext('label')
        for action in item.findall('onclick'):
            link=re.fullmatch(r'ActivateWindow\(Videos,"([^"]+)",return\)',action.text or '')
            if not link: continue
            if name not in expected:
                assert route(link[1]) is None
                continue
            key,title=route(link[1])
            symbol='$EXP['+key+']'
            assert title==expected[name] and symbol in cinema[0].get('condition')
            assert all(symbol in node.get('condition') for node in crumb[:2])
            assert var(v,'InfinityVideoSectionTitle').find('value[@condition="'+symbol+'"]').text==name
            assert route(link[1].replace('Navigator','NavigatorOther')) is None
            assert route(link[1].replace('umbrella','other')) is None
            matched.add(name)
            print(name,'->',title)
    assert matched==set(expected)
    for path in ('plugin://plugin.video.umbrella/','plugin://plugin.video.umbrella/?action=search','plugin://plugin.video.umbrella/?action=movies&url=popular','plugin://script.infinity.commandcenter/?action=library&media=movie&bucket=continue'):
        assert route(path) is None
    for f,changes in [('Variables', [('InfinityResumeDirectoryTitle',4), ('BreadcrumbsVar',2)]), ('Includes_CinemaBrowse',[('InfinityCinemaBrowseTitle',1)])]:
        baseline=xml(f,True)
        new=xml(f)
        for name,n in changes:
            del var(new,name)[:n]
        assert ET.canonicalize(ET.tostring(new), strip_text=True)==ET.canonicalize(ET.tostring(baseline),strip_text=True)
print('Verified six list consumers, two breadcrumb paths, Cinema, four Home roots and preserved defaults.')
Path(sys.argv[2]).write_text(json.dumps({'QA':qdelta,'Recovery':rdelta},indent=2,sort_keys=True)+'\n')
