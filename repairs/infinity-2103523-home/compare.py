"""Compare full Home card outputs and grouping work with signed 523."""
from render_check import ROOT, prepare, snapshot, render, renderer, measure
from hashlib import sha256
from pathlib import Path
import ast
import copy
import json
import random
import subprocess
import sys
import tempfile


def patch(src):
    with tempfile.TemporaryDirectory() as root:
        path=Path(root)/'plugin.py'
        path.write_bytes(src)
        subprocess.run(['patch','--silent','--fuzz=0','--forward','-p1','-i',
                        str(Path(__file__).resolve().with_name('home.patch'))],cwd=root,check=True)
        raw=path.read_bytes()
        assert [p.name for p in Path(root).iterdir()]==['plugin.py']
    def funcs(blob):
        return {n.name:ast.dump(n) for n in ast.parse(blob).body if isinstance(n,ast.FunctionDef)}
    left,right=funcs(src),funcs(raw)
    assert set(left)-set(right)==set()
    assert {k for k,v in right.items() if v!=left.get(k)}=={'_list_item','listing','_home_progress_views'}
    return raw


def verify(before,after):
    import resume_hub as hub
    checked=0
    def compare(data, media, home=True, bucket='continue'):
        nonlocal checked
        saved=copy.deepcopy(data)
        first=render(before,data,media,home,bucket)
        assert saved==data
        second=render(after,data,media,home,bucket)
        assert saved==data and first==second,(media,checked)
        checked+=1
        return second

    for media in ('movie','tv'):
        data=snapshot(media,10,0)
        compare(snapshot(media,0,0),media)
        compare(snapshot(media,1,0),media)
        compare(data,media,False)
        compare(data,media,True,'watched')
        compare(data,'all')
        first,second,third,*rest=list(data['items'])
        entry=data['items'][first]
        def offset(cards):
            return float(next(li for _,li,_ in cards if li['props']['Infinity.ResumeHub.Key']==first)['props']['ResumeTime'])
        assert offset(compare(data,media))==61.75
        entry['position']=207.375
        assert offset(compare(data,media))==207.375
        entry['position']=1026
        assert offset(compare(data,media))==0
        entry['position']=222
        data['items'][second].pop('identity')
        data['items'][second]['source']='file:///example-local'
        data['items'][second]['stable_source']='file:///example-local'
        data['items'][third].pop('position')
        data['items'][rest[0]]['position']=True
        data['items'][rest[1]]['duration']=0
        data['items'][rest[2]]['position']='nan'
        data['resume_hidden'][rest[3]]={}
        data['watched'][first]=dict(entry,updated=100)
        assert offset(compare(data,media))==222
        entry['playback_occurrence']='1'*32
        data['watched'][first]['completed_occurrence']='1'*32
        assert offset(compare(data,media))==0
        data['watched'][first]['completed_occurrence']='2'*32
        data['watched'][first]['updated']=entry['updated']+1
        assert offset(compare(data,media))==0
        data['watched'].clear()
        entry['stable_source']='plugin://plugin.video.themoviedb.helper/?action=test'
        direct=compare(data,media)
        assert direct[0][0]==entry['stable_source']
        data['sources'][first]={'route':entry['stable_source'],'failures':2}
        assert compare(data,media)[0][0]!=entry['stable_source']
        entry.pop('stable_source')
        entry['identity']['ids']['imdb']='tt0123456'
        alias=copy.deepcopy(entry)
        alias['identity']['ids']={'imdb':'tt0123456','tvdb':'876'}
        data['watched']['d'*64]=dict(alias,updated=2)
        via=copy.deepcopy(entry)
        via['identity']['ids']={'tvdb':'876'}
        data['watched']['e'*64]=dict(via,updated=entry['updated']+3)
        assert offset(compare(data,media))==0
        via['identity']['ids']['tmdb']='432134'
        assert offset(compare(data,media))==0
        data['watched'].clear()
        if media=='tv':
            other=copy.deepcopy(entry)
            other['identity']['episode']+=1
            other['episode']+=1
            data['watched']['c'*64]=dict(other,updated=entry['updated']+8)
            assert offset(compare(data,media))==222
        else:
            source='plugin://plugin.video.watchnixtoons2/?action=actionResolve&url=%2Fexample'
            entry.update(source=source,stable_source=source,identity=hub.watchnixtoons_source_identity(source,'movie'))
            assert entry['identity']
            assert offset(compare(data,media))==222
        compare(snapshot(media,3,601),media)

    # Repeated tokens, distinct scopes, transitive aliases and contradictory IDs.
    rng=random.Random(523)
    for _ in range(48):
        media=rng.choice(['tv','movie'])
        data=snapshot(media,16,20)
        for bucket in ('items','watched'):
            for key,entry in data[bucket].items():
                if rng.randrange(12)==0:
                    entry.pop('identity')
                    continue
                ids={s:str(rng.randrange(1,16)) for s in ('tmdb','tvdb') if rng.randrange(2)}
                ids.setdefault(rng.choice(['tmdb','tvdb']),str(rng.randrange(1,16)))
                entry['identity']['ids']=ids
                if rng.randrange(3)==0:
                    entry['resume_verified_ids']=dict(ids,imdb='tt00000'+str(rng.randrange(10,20)))
                if media=='tv':
                    entry['identity']['episode']=entry['episode']=rng.randint(1,3)
                entry['updated']=rng.randrange(5)
                if bucket=='items' and rng.randrange(8)==0:
                    data['resume_hidden'][key]={}
        compare(data,media)
    return checked


if __name__=='__main__':
    assert __debug__
    src=prepare(Path(sys.argv[1]))
    raw=patch(src)
    before,after=renderer(src),renderer(raw)
    record=dict(python=sys.version.split()[0],member=ROOT+'plugin.py',before=sha256(src).hexdigest(),
                after=sha256(raw).hexdigest(),matched=verify(before,after),comparisons=[])
    for media in ('movie','tv'):
        for items,watched in ((1,0),(20,26),(20,300),(100,600)):
            data=snapshot(media,items,watched)
            left,a=measure(before,data,media)
            right,b=measure(after,data,media)
            assert a==b and right['rows_examined']<=left['rows_examined']
            if items>1:
                assert right['rows_examined']==items+watched+2*left['cards']
            record['comparisons'].append(dict(media=media,items=items,watched=watched,baseline=left,candidate=right))
    print(json.dumps(record,indent=2))
