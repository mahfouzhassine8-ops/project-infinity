"""Evaluate the eight actual Kodi expressions across transient Home states."""
import hashlib
from itertools import product
import json
import re
import sys
from zipfile import ZipFile
from pathlib import Path
import xml.etree.ElementTree as ET
import skin

apk=Path(sys.argv[1])
with apk.open('rb') as fp:
    assert hashlib.file_digest(fp,'sha256').hexdigest()==skin.BASE
qa,changes=skin.changes(apk,'QA')
recovery,other=skin.changes(apk,'Recovery')
assert len(changes)==4 and len(other)==3
key=skin.SKIN+skin.FILES[0]
with ZipFile(apk) as z:
    old=z.read(key)
    home=ET.fromstring(z.read(skin.SKIN+'unified/Home.xml'))
    for path in qa.keys()|recovery.keys():
        assert z.getinfo(path)
orig=ET.fromstring(old)
current=ET.fromstring(qa[key])
conditions={}
undo=qa[key]
for i,(layout,section) in skin.FEEDS.items():
    path=f'variable[@name="InfinityP0HomeFeed{i}"]/value'
    o=orig.find(path)
    n=current.find(path)
    assert n.text==o.text and '&section='+section+'&reload=' in n.text
    panel=home.find(f'.//control[@id="{i}"]')
    assert panel.findtext('content')==f'$VAR[InfinityP0HomeFeed{i}]'
    assert panel.find('content').get('limit')=='20'
    assert f'Property(section),{section})' in panel.findtext('visible')
    assert f'Infinity.EffectiveViewMode),{layout})' in panel.findtext('visible')
    undo=skin.update(undo,n.get('condition').encode(),o.get('condition').encode())
    expr=n.get('condition')
    for name in ('normal','cinema','twopane','compact'):
        expr=expr.replace(f'String.IsEqual(Window(Home).Property(Infinity.EffectiveViewMode),{name})',f'(mode=="{name}")')
        expr=expr.replace(f'String.IsEqual(Skin.String(Infinity.HomeView),{name})',f'(saved=="{name}")')
    expr=expr.replace('String.IsEqual(Skin.String(Infinity.VisualMode),normal)','explicit')
    expr=expr.replace('String.IsEmpty(Window(Home).Property(Infinity.EffectiveViewMode))','(mode=="")')
    expr=expr.replace(f'String.IsEqual(Container(9000).ListItem.Property(section),{section})',f'(tab=="{section}")')
    expr=expr.replace(f'Integer.IsGreater(Container({i}).NumItems,0)','populated')
    expr=expr.replace(f'Control.IsVisible({i})','visible').replace(f'Container({i}).IsUpdating','pending')
    expr=expr.replace('!', ' not ').replace(' + ',' and ').replace(' | ',' or ').replace('[','(').replace(']',')')
    from ast import parse, walk, Name, Call
    tree=parse(expr,mode='eval')
    assert not any(isinstance(x,Call) for x in walk(tree))
    assert {x.id for x in walk(tree) if isinstance(x,Name)}<={'mode','saved','explicit','tab','visible','pending','populated'}
    conditions[i]=compile(tree,'<skin>','eval')
assert undo==old and len(conditions)==8
modes=list(skin.VIEWS.values())
checks=0
for mode,saved,tab,explicit,visible,pending,populated in product(['']+modes,['']+modes,
        ['','movies','tvshows','sports','traktmovies'],*[ (False,True) ]*4):
    chosen='normal' if explicit else mode or (saved if saved!='normal' else '')
    scope=locals().copy()
    enabled=[i for i,rule in conditions.items() if eval(rule,{'__builtins__':{}},scope)]
    if populated:
        assert len(enabled)==8
    elif chosen and tab in ('movies','tvshows') and (visible or pending):
        assert enabled==[i for i,pair in skin.FEEDS.items() if pair==(chosen,tab)]
    else:
        assert not enabled
    checks+=1
assert len([i for i in conditions if 'Control.IsVisible' in orig.find(f'variable[@name="InfinityP0HomeFeed{i}"]/value').get('condition')])==8
print(checks,'Home state combinations. At most one empty panel can request a feed, even if all report visible or updating.')
print('Reversing eight conditions restores the exact signed 539 skin file. No other content, layout, runtime, or route changes.')
(skin.HERE/'approved.json').write_text(json.dumps({'QA':changes,'Recovery':other},sort_keys=True,indent=2)+'\n')
