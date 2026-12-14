"""Selected scan admission and ledger regression, using signed and staged source inputs."""
from pathlib import Path
import hashlib,sys,json,subprocess,tempfile
HERE=Path(__file__).resolve().parent
inputs=json.loads((HERE/'inputs.json').read_bytes())
def test(root, manifest, original):
    assert hashlib.sha256(manifest.read_bytes()).hexdigest()==inputs['baseline_map' if original else 'map']
    files=json.loads(manifest.read_bytes())
    def source(file):
        p=root/'xbmc'/file
        assert hashlib.sha256(p.read_bytes()).hexdigest()==files['xbmc/'+file]
        return p.read_text()
    def part(text,begin,end):
        start=text.index(begin)
        return text[start:text.index(end,start)]
    mgr=source('utils/JobManager.cpp')
    checkpoint=source('platform/android/activity/InfinityAndroidCheckpoint.cpp')
    scanner=source('music/infoscanner/MusicInfoScanner.cpp')
    for f in ('utils/Job.h','utils/JobCheckpoint.h','dbwrappers/InfinityDatabaseBarrier.h',
              'platform/android/activity/InfinityAndroidCheckpoint.h','platform/android/activity/InfinityProtectedWrites.h'):
        source(f)
    values=dict(REQUIRED=part(checkpoint,'constexpr const char* REQUIRED[]','// Keep all 17'),
                OWNER=part(checkpoint,'bool IsRequiredOwner(', 'bool IsAcceptedPlaybackWorkOnThisThread()'),
                GUARD=part(checkpoint,'CheckpointWriteGuard::CheckpointWriteGuard','CoordinatorWriteScope::CoordinatorWriteScope'),
                TRACK=part(mgr,'void CJobManager::TrackCheckpointJob(', 'void CJobManager::TrackCheckpointPhase('),
                SCAN=part(scanner,'    const auto replaceDirectory =', '\n  }\n  else') if not original else '')
    body=(HERE/'host.cpp.in').read_text()
    for key,v in values.items():body=body.replace('@'+key+'@',v)
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'check'
        subprocess.run(['g++','-std=c++17','-pthread','-I',root/'xbmc','-x','c++','-','-o',exe]+(['-DORIGINAL'] if original else []),input=body,text=True,check=True)
        return subprocess.check_output([exe],text=True).strip()
if __name__=='__main__':
    a,b,c,d=map(Path,sys.argv[1:])
    result=dict(before=test(a,b,True),after=test(c,d,False),verified_source_map=inputs['map'],
                scope='Host C++ with stand-in queue, job, settings and directory I/O. Actual admission, ledger, write guard and native DB barrier. No device exit claim.')
    print(result)
    (HERE/'host-results.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
