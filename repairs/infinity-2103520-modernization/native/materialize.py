"""Recover only the exact 2103520 bytes recorded by the original ARM64 producer."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from stage import inventory, stage, PINS, MAP

HERE = Path(__file__).resolve().parent
REPAIRS = HERE.parents[1]
REFS = {
    '9ce852eb': '9ce852ebb044a82853ef93af24e34a07ed96daff',
    'dea5df60': 'dea5df6063b49d65099c7958722f2b9f33895600',
    '2f78bcfa': '2f78bcfa9fe5bec39abb34c422ac18246207cdc2',
}
ENGINE = '7a8600bd9279d708a7530aaf82dcbb2f295cf28a061635096f6d92a4e7ffca91'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def blob(ref, path):
    return subprocess.check_output(['git','show',REFS[ref]+':'+path],cwd=HERE)


def prepare(archive, manifest, build):
    assert sha(archive)=='b147411ef39a5a76250bc17ca41907866f5df684faa9397c84a3ce99c50ac213'
    assert sha(manifest)==MAP
    expected=json.loads(manifest.read_bytes())
    original=build/'signed520'
    original.mkdir(parents=True)
    modes={}
    with tarfile.open(archive,'r:gz') as tf:
        for entry in tf:
            rel=entry.name.removeprefix('./')
            if (entry.isfile() or entry.islnk() or entry.issym()) and rel in expected:
                out=original/rel
                out.parent.mkdir(exist_ok=True,parents=True)
                out.write_bytes(tf.extractfile(entry).read())
                modes[rel]=entry.mode & 0o777

    # These are byte sources only. No overlay is applied to any candidate
    # until all 9419 hashes match the independently pinned 520 inventory.
    for patch in ('infinity-native-touch-2103451-20261105/BASELINE451-RESTORATION.patch',
                  'infinity-native-graphics-462-20261107/GRAPHICS-GESTURE-RENDER.patch'):
        subprocess.run(['git','apply','--unidiff-zero',str(REPAIRS/patch)],check=True,cwd=original,
                       env=dict(os.environ,GIT_CEILING_DIRECTORIES=str(build.resolve())))
    for rel, (ref,path) in json.loads((HERE/'retained.json').read_bytes()).items():
        assert rel in expected
        data=blob(ref,path)
        if rel.endswith('/InfinityStartupTrace.h'):
            data=b'#define INFINITY_STARTUP_TRACE_QA 1 // This native artifact is internal diagnostic QA only.\n'+data
        (original/rel).write_bytes(data)
    patches = [blob('2f78bcfa','repairs/infinity-2103514-targeted-20261118/startup-boundary-abi.patch'),
               (REPAIRS/'infinity-2103518-empty-shell-20261119/persistence-mutex.patch').read_bytes()]
    for patch in patches:
        subprocess.run(['patch','--batch','--forward','--fuzz=0','-p1'],input=patch,cwd=original,check=True)
    for rel,mode in modes.items():
        (original/rel).chmod(mode)
    for name in REFS.values():
        print('Immutable input',name)
    stage(original, manifest, build/'kodi')
    for rel,mode in modes.items():
        (build/'kodi'/rel).chmod(mode)
    result=inventory(build/'kodi')
    assert len(PINS)==7 and {k for k in expected if result[k]!=expected[k]}==set(PINS)
    out=build/'native-output'
    out.mkdir()
    (out/'NATIVE-SOURCE-MAP.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    shutil.copyfile(HERE/'pins.json',out/'NATIVE-DELTA.json')
    print('Signed 520 materialized, 9412 retained, 7 changed. No APK or data inputs modified.')


if __name__=='__main__':
    prepare(*map(Path,sys.argv[1:]))
