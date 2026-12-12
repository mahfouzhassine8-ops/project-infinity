"""Check delayed logging, ambiguity and loss with controlled trace events."""
import sys
from pathlib import Path
from review_events import review, sources

rows=sources(*map(Path,sys.argv[1:]))
def milestone(stage,us,pid=10):
    return (f'12-12 09:59:00.311 {pid} 91 Kodi InfinityStartupTrace stage=interpreter.{stage} '
            f'request=0 invoker=5 tid=12 us={us} value=1 flags=0 tracked=2')
wait=('12-12 09:59:00.311 10 52 InfinityPersistenceMutex phase=waiting ticket=9 tid=12 site=2 '
      'line=201 started_us=1000 observed_us=250000 wait_us=249000 owner_ticket=6 owner_tid=17 '
      'owner_site=1 owner_line=157 acquired_us=920')
owner=('12-12 09:59:00.512 10 52 InfinityPersistenceMutex phase=completed ticket=6 tid=17 '
       'site=1 line=157 started_us=810 acquired_us=920 released_us=300000 wait_us=110')
loss='12-12 09:58:59.200 10 52 InfinityPersistenceMutex phase=loss wait_slots=1 completion_slots=0 sample_limit=0 log_writes=0'
events=[loss,wait,owner,milestone('create',900),milestone('returned',950,11)]
result=review(events,rows)
assert result['observer_and_loss'][10]==[loss.split(' ',5)[5]]
row=result['sampled_waits'][0]
assert row['owner']==17 and row['waiter']==12 and row['owner_completion']['released_us']==300000
assert row['prior_worker_event']==(900,5,'interpreter.create')
assert result['unclosed_creation_intervals'][0]['pid']==10
events.extend([milestone('returned',970),milestone('created',300000)])
result=review(events,rows)
assert not result['unclosed_creation_intervals']
assert result['sampled_waits'][0]['prior_worker_event']==(970,5,'interpreter.returned')
assert review([wait.replace('owner_ticket=6','owner_ticket=0').replace('owner_tid=17','owner_tid=0')],rows)['sampled_waits'][0]['owner'] is None
assert review([wait,owner.replace('512 10','512 11')],rows)['sampled_waits'][0].get('owner_completion') is None
print('PASS native TID, delayed drain, cross-PID isolation, marker intervals, owner unknown, completion and loss')

from inspection.extra_milestones import filtered_lines
import hashlib, json, re
native, manifest = map(Path,sys.argv[1:])
header='xbmc/interfaces/generic/InfinityStartupTrace.h'
code=(native/header).read_bytes()
assert hashlib.sha256(code).hexdigest()==json.loads(manifest.read_bytes())[header]
names=re.findall(r'"([a-z_.]+)"',code.decode().split('inline const char* Name(Stage s)')[1].split('const unsigned index')[0])
def line(name):
    return milestone('create',999).replace('interpreter.create',name).replace('91 Kodi ','91 I Kodi: prefix ')
retained=list(filtered_lines([line(n) for n in names]+[line('fake.freetext'),line('gil.restore_wait')+' secret']))
assert len(names)>40 and len(names)==len(retained)
assert [x.split('stage=')[1].split()[0] for x in retained]==names
test=review(list(filtered_lines([line('refused.startup_gate'),line('gil.restore_wait')])),rows)
assert test['admission_events'][0]['stage']=='refused.startup_gate'
assert test['last_worker_events'][0]['stage']=='gil.restore_wait'
print('PASS',len(names),'distinct startup and dispatch milestones, unknown stages and trailing fields dropped')
