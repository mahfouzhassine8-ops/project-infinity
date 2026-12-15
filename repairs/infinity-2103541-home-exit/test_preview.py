"""Run against the exact 541 observer, in its own throwaway host interpreter."""
from pathlib import Path
import hashlib
import json
import os
import runpy
import sys
import tempfile
import traceback

here = Path(__file__).resolve().parent
native, tree, mapping = map(Path, sys.argv[1:])
assert sys.version_info[:3] == (3, 11, 7)
source = 'xbmc/interfaces/python/InfinityPythonPersistenceSource.h'
raw = (native/source).read_bytes()
assert hashlib.sha256(raw).hexdigest() == json.loads(mapping.read_bytes())[source]
observer = {}
exec(raw.split(b'R"infinity_source(')[1].split(b')infinity_source"')[0], observer)
# Reuse the original provider double and full list/route assertions on the new writer.
suite = here.parent/'infinity-2103537-responsiveness/test_latest.py'
sys.argv = [str(suite), str(tree)]
env = dict(__file__=str(here/'test_latest.py'))
exec(compile(suite.read_bytes(), str(suite), 'exec'), env)
path = Path(tempfile.mkdtemp())/'preview.json'
key = path, 'test'
rows = env['feed']('movies', 2)
old = runpy.run_path(str(env['provider']/'default.py'))['_preview_write']
new = runpy.run_path(str(here/'latest/default.py'))['_preview_write']
faults, stack, events = [], [], []
def fail(name,*args):
    faults.append(name)
    stack.extend(frame.name for frame in traceback.extract_stack())
def protect(op, token, targets):
    events.append(op)
    return len(events)

owner = observer['Observer'](fail, lambda *args: None, host_probe=True, protect=protect)
try:
    old(key, rows,'movies')
    assert faults == ['unobserved_raw_buffer_access'] * 2 and stack.count('NamedTemporaryFile') == 2, (faults,stack)
    print('541 reproduced', faults, 'via NamedTemporaryFile and File.__getattr__')
    faults.clear()
    events.clear()
    new(key, rows, 'movies')
    assert not faults and json.loads(path.read_bytes())['rows'] == rows
    assert events.index('dirty') < events.index('file.close') < events.index('clean') < events.index('namespace.replace')
    assert path.stat().st_mode & 0o777 == 0o600
    before = path.read_bytes()
    random_bytes = os.urandom
    os.urandom = lambda n: bytes(n)
    staged = path.with_name('.infinity-preview-'+'00'*16)
    staged.write_bytes(b'other request')
    try:
        new(key, rows, 'movies')
        raise AssertionError('Overwrote a colliding file')
    except FileExistsError:
        assert staged.read_bytes()==b'other request' and path.read_bytes()==before
    finally:
        os.urandom = random_bytes
    staged.unlink()
    assert not faults
    original = observer['File'].write
    def short(file,data):
        return original(file,data[:-1])
    observer['File'].write = short
    try:
        new(key, rows, 'movies')
        raise AssertionError('Published a partial preview')
    except OSError:
        assert list(path.parent.iterdir()) == [path] and path.read_bytes() == before
    finally:
        observer['File'].write = original
    assert not faults
    with open(path.parent/'probe','xb') as file:
        file.raw
        try:
            file.write(object())
        except TypeError:
            pass
    assert faults==['unobserved_raw_buffer_access','buffered_write_failed'],faults
    print('Corrected writer clean, closed before replace, collision safe, private mode, short write discarded. Raw access and real write errors still reported.')
finally:
    owner.finish()
    for module, name, original, replacement in reversed(owner.originals):
        setattr(module, name, original)
    for p in path.parent.iterdir():
        p.unlink()
    path.parent.rmdir()
