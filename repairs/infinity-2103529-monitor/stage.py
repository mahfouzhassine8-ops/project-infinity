"""Apply the monitor change to a verified scratch copy of the 529 engine."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = {'xbmc/interfaces/python/' + name for name in
         ('LanguageHook.h', 'PythonInvoker.cpp', 'XBPython.cpp')}
if not __debug__:
    raise RuntimeError('Verification requires assertions')


def digest(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(root):
    return {f.relative_to(root).as_posix(): digest(f)
            for f in root.rglob('*') if f.is_file()}


def prepare(root, baseline, out):
    assert not out.exists() and not out.resolve().is_relative_to(root.resolve())
    prior = json.loads((HERE.parent / 'infinity-2103527-retirement/linked-stage.json').read_bytes())
    plan = json.loads((HERE / 'inputs.json').read_bytes())
    assert prior['commit'] == plan['source']
    assert digest(baseline) == plan['baseline_map'] == prior['staged_map']
    assert set(plan['native']) == FILES
    inventory_before = json.loads(baseline.read_bytes())
    assert len(inventory_before) == 9419 and inventory(root) == inventory_before
    assert digest(HERE / 'native.patch') == plan['patch']
    expected = inventory_before.copy()
    for name in FILES:
        pins = plan['native'][name]
        assert expected[name] == pins['before'] != pins['after']
        expected[name] = pins['after']
    subprocess.run(['patch', '-p1', '--batch', '--forward', '--fuzz=0',
                    '-i', HERE / 'native.patch'], cwd=root, check=True)
    assert inventory(root) == expected
    data = (json.dumps(expected, indent=2, sort_keys=True) + '\n').encode()
    assert hashlib.sha256(data).hexdigest() == plan['map']
    out.write_bytes(data)


if __name__ == '__main__':
    prepare(*map(Path, sys.argv[1:]))
