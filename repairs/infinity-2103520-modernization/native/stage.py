"""Apply the two selected source backports to a new, verified 520 staging tree."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MAP = '84ab116a2c8c0b558d1b4a6ef698dfbbd74bca707c4407d3d860343d69b27072'
PINS = json.loads((HERE/'pins.json').read_bytes())


def inventory(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}


def stage(source, source_map, destination):
    raw = source_map.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MAP:
        raise ValueError('Unrecognized native manifest')
    before = json.loads(raw)
    if len(before)!=9419 or inventory(source) != before:
        raise ValueError('Incomplete or modified 520 source tree')
    if destination.exists() or source.resolve() in destination.resolve().parents:
        raise ValueError('Provide a new staging directory outside the input tree')
    after = before.copy()
    for name, pin in PINS.items():
        if pin['before']!=before[name]:
            raise ValueError(name)
        after[name]=pin['after']
    # Keep the original tree read-only. Copy file contents, never link to the inputs.
    destination.mkdir()
    for name in before:
        target = destination/name
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(source/name,target)
    subprocess.run(['patch','--fuzz=0','--batch','--forward','-p1','-i',str(HERE/'selected.patch')],
                   cwd=destination,check=True)
    if inventory(destination)!=after:
        raise ValueError('Unexpected file delta')
    print('Native stage verified:', len(before), 'files,',len(PINS),'changed')


if __name__=='__main__':
    stage(*map(Path,sys.argv[1:]))
