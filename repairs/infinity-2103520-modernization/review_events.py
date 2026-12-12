"""Offline correlation of a filtered USB report, with no guessed GIL or owner attribution."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'infinity-2103518-empty-shell-20261119'))
from filter_fold_trace import MUTEX, decision
from inspection.extra_milestones import milestone

SITES={1:'xbmc/platform/android/activity/InfinityScriptPersistence.h',
       2:'xbmc/platform/android/activity/InfinityProtectedWrites.h',
       3:'xbmc/interfaces/python/InfinityPythonPersistence.h'}


def location(rows,site,line):
    if not site or not line:
        return None
    path=SITES[site]
    if not 0<line<=len(rows[site]) or 'InfinityPersistenceWaitTrace::Guard' not in rows[site][line-1]:
        raise ValueError('Unrecognized 520 site')
    return f'{path}:{line}'


def sources(native, manifest):
    raw=manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest()!='84ab116a2c8c0b558d1b4a6ef698dfbbd74bca707c4407d3d860343d69b27072':
        raise ValueError('Incorrect source manifest')
    pins=json.loads(raw)
    result={}
    for site,path in SITES.items():
        src=(native/path).read_bytes()
        if hashlib.sha256(src).hexdigest()!=pins[path]:
            raise ValueError('Unrecognized 520 guard source')
        result[site]=src.decode().splitlines()
    return result


def review(lines,rows):
    workers=defaultdict(list)
    waits=[]
    finished={}
    quality=defaultdict(list)
    navigation=[]
    for line in lines:
        if line.startswith('{'):
            row=json.loads(line)
            pid=row.pop('android_pid')
            row.pop('android_time')
            if type(pid)!=int or decision('INFINITY_SAVED_NAVIGATION '+json.dumps(row))!=row:
                raise ValueError('Unexpected navigation record')
            navigation.append((pid,row['monotonic_ms'],row['boundary'],row['outcome']))
            continue
        _,_,pid,_,tag,body=line.rstrip().split(' ',5)
        pid=int(pid)
        if tag=='Kodi' and milestone(body):
            event=dict(x.split('=',1) for x in body.split()[1:])
            if event['stage']=='trace.overflow':
                quality[pid].append('trace.overflow count='+event['value'])
            workers[pid,int(event['tid']),int(event['invoker'])].append(event)
        elif tag=='InfinityPersistenceMutex' and MUTEX.fullmatch(body):
            phase,*parts=body.split()
            fields={k:int(v) for k,v in (p.split('=') for p in parts)}
            if phase=='phase=waiting':
                waits.append((pid,fields))
            elif phase=='phase=completed':
                finished[pid,fields['ticket']]=fields
            else:
                quality[pid].append(body)
        else:
            raise ValueError('Only filtered 520 event records are supported')

    incomplete=[]
    last_workers=[]
    refusals=[]
    by_thread=defaultdict(list)
    for (pid,tid,invoker),events in workers.items():
        pending=None
        for event in sorted(events,key=lambda x:int(x['us'])):
            by_thread[pid,tid].append((int(event['us']),invoker,event['stage']))
            if event['stage'].startswith(('refused.','gate.')) or event['stage']=='handler.rejected':
                refusals.append(dict(pid=pid,tid=tid,invoker=invoker,stage=event['stage'],
                                     us=int(event['us']),request=int(event['request'])))
            if event['stage']=='interpreter.create':
                pending=dict(pid=pid,tid=tid,invoker=invoker,addon=event.get('addon'),create_us=int(event['us']))
            elif pending and event['stage']=='interpreter.returned':
                pending.update(returned_us=int(event['us']),return_value=int(event['value']))
            elif pending and event['stage'] in ('interpreter.created','interpreter.failed'):
                pending=None
        if pending:
            incomplete.append(pending)
        if invoker>=0:
            last_workers.append(dict(pid=pid,tid=tid,invoker=invoker,stage=event['stage'],
                                     us=int(event['us']),value=int(event['value'])))
    def preceding(pid,tid,at):
        return max((x for x in by_thread[pid,tid] if x[0]<=at),default=None)
    samples=[]
    for pid,s in waits:
        if s['observed_us']-s['started_us']!=s['wait_us']:
            raise ValueError('Inconsistent wait duration')
        fields=dict(pid=pid,at_us=s['observed_us'],ticket=s['ticket'],waiter=s['tid'],
                    waiter_site=location(rows,s['site'],s['line']),wait_us=s['wait_us'],
                    prior_worker_event=preceding(pid,s['tid'],s['started_us']))
        for who,prefix in [('waiter',''),('owner','owner_')]:
            ticket=s[prefix+'ticket']
            if who=='owner':
                if not ticket:
                    fields['owner']=None
                    continue
                fields.update(owner=s['owner_tid'],owner_ticket=ticket,
                              owner_site=location(rows,s['owner_site'],s['owner_line']),
                              owner_acquired_us=s['acquired_us'],
                              prior_owner_event=preceding(pid,s['owner_tid'],s['acquired_us']))
            done=finished.get((pid,ticket))
            if done and all(done[k]==s[prefix+k] for k in ('tid','site','line')):
                fields[who+'_completion']=done
        samples.append(fields)
    return dict(last_worker_events=last_workers,admission_events=refusals,
                observer_and_loss=dict(quality),unclosed_creation_intervals=incomplete,
                sampled_waits=samples,slow_completions=[dict(pid=p,**s) for (p,_),s in finished.items()],
                navigation=sorted(navigation,key=lambda v:(v[0],v[1])))


if __name__=='__main__':
    report,root,manifest=map(Path,sys.argv[1:])
    with zipfile.ZipFile(report) as z:
        if z.getinfo('events.txt').file_size>16*1024*1024:
            raise ValueError('Unexpected event size')
        print(json.dumps(review(z.read('events.txt').decode().splitlines(),sources(root,manifest)),indent=2))
