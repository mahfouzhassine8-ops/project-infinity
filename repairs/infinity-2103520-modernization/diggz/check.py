"""Static contract tests against pinned 520 XML and Diggz source objects."""
import ast
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
import skin as s

SHA='6ab40f015114afff081b930059627fd828754810'


def check(apk,repo):
    def upstream(name):
        return subprocess.check_output(['git','-C',repo,'show',SHA+':omega/'+name]).decode()
    router=ast.parse(upstream('tmdbm.trailers/resources/lib/router.py'))
    routes={decorator.args[0].value for node in router.body if isinstance(node,ast.FunctionDef)
            for decorator in node.decorator_list if isinstance(decorator,ast.Call)
            and getattr(decorator.func,'id','')=='route' and decorator.args}
    assert {'trailers','trending'} <= routes
    assert 'router.dispatch(handle, mode, params)' in upstream('tmdbm.trailers/resources/lib/default.py')
    process=upstream('script.diggzportal/resources/lib/process.py')
    assert 'wm.open_movie_info(movie_id=params.get(' in process and 'wm.open_tvshow_info(tmdb_id=params.get(' in process
    assert 'diggzportaltvinfo' in process and 'info == str(addon_ID_short())' in process
    with tempfile.TemporaryDirectory() as td, zipfile.ZipFile(apk) as z:
        out=Path(td)/'overlay'
        s.stage(apk,out)
        for name in s.PINS:
            original=z.read(s.PREFIX+name)
            try:
                s.adapt(name,original+b' ')
            except ValueError:
                pass
            else:
                raise AssertionError('Drifted source accepted')
            raw=(out/s.PREFIX/name).read_bytes()
            root=ET.fromstring(raw)
            if name==s.DIALOG:
                calls=[n for n in root.findall('onload') if n.text.startswith('RunScript(script.diggzportal,')]
                assert len(calls)==2
                for n in calls:
                    assert n.get('condition').startswith(s.PORTAL+' + ')
                    assert n.text.endswith(',id=$INFO[ListItem.UniqueID(tmdb)])')
                    assert 'Title' not in n.text
                removed=re.sub(br'  <onload condition="[^"]*">RunScript\(script.diggzportal,.*?</onload>\n',b'',raw)
            else:
                groups=0
                for group in root.findall('include'):
                    new=[n for n in group.findall('item') if 'plugin://tmdbm.trailers/' in n.findtext('onclick','')]
                    if not new:
                        continue
                    groups+=1
                    movies=[n for n in group.findall('item') if n.findtext("property[@name='mainmenuid']")=='4']
                    assert [n.get('id') for n in movies]==list(map(str,range(1,11)))
                    assert movies[-2:]==new
                    for item,(_,label,mode) in zip(new,s.MOVIE_ITEMS):
                        assert item.findtext('visible')=='['+movies[7].findtext('visible')+'] + '+s.TRAILERS
                        assert item.find('onclick').get('condition')==s.TRAILERS
                        assert item.findtext('label')==label
                        assert item.findtext('onclick')==item.findtext("property[@name='path']")==item.findtext("property[@name='translatedPath']")
                        assert '?mode='+mode+'"' in item.findtext('onclick')
                assert groups==3
                removed=re.sub(br'\n    <item id="(?:9|10)">[^<]*<property name="id">[^<]*</property>\s*<property name="mainmenuid">4</property>\s*<label>(?:TMDbM Trailers|Trending Videos)</label>.*?</item>',b'',raw,flags=re.S)
            assert removed==original, name
    print('PASS exact reversibility, signed preimages, XML, dependencies, three projections and pinned upstream selectors')


if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))
