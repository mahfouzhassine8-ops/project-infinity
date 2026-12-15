"""Retain the signed 537 build recipe, CPython and full source inventory."""
import json, os, sys, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / 'infinity-2103529-combined'))
import engine_combined as previous
from engine_combined import BUILD, OUT, MAP, inventory, digest, old, save, ndk, read, importlib

PLAN = json.loads((HERE / 'inputs.json').read_bytes())
BASE = ROOT / 'retained531'


def gate():
    previous.gate()
    request = json.loads((HERE / 'ARM64-REQUEST.json').read_bytes())
    for name, value in request['files'].items():
        assert digest(ROOT / name) == value, name
    signed = json.loads((previous.HERE / 'linked-stage.json').read_bytes())
    assert signed['staged_map'] == PLAN['baseline_map'] == digest(BASE / MAP)
    assert signed['proposed_member_changes']['lib/arm64-v8a/libkodi.so']['after'] == PLAN['engine'] == digest(BASE / 'libkodi.so')
    proof = json.loads((BASE / 'ARM64.json').read_bytes())
    assert proof['status'] == 'PASS_ARM64_LINK_AND_529_ABI' and proof['commit'] == signed['commit']
    assert proof['sha256'] == PLAN['engine'] and PLAN['baseline']['versionCode'] == 2103537
    assert PLAN['python'] == previous.PLAN['python'] and PLAN['python_sha512'] == previous.PLAN['python_sha512']
    assert PLAN['mode'] == 'arm64-only-no-installer'


def sources():
    previous.sources()
    assert (OUT / MAP).read_bytes() == (BASE / MAP).read_bytes()
    tree = BUILD / 'kodi'
    m = json.loads((BASE / MAP).read_bytes())
    assert set(PLAN['native']) == {'xbmc/guilib/listproviders/DirectoryProvider.cpp', 'xbmc/guilib/GUIControlGroupList.cpp', 'xbmc/addons/AddonManager.cpp', 'xbmc/guilib/GUIBaseContainer.cpp'}
    for n, pins in PLAN['native'].items():
        assert m[n] == pins['before']
        m[n] = pins['after']
    subprocess.run(['patch', '-p1', '--batch', '--forward', '--fuzz=0', '-i', HERE / 'native.patch'],
                   cwd=tree, check=True)
    assert len(m) == 9419 and inventory(tree) == m
    save(MAP, m)
    save('NATIVE-DELTA.json', PLAN['native'])
    assert digest(OUT / MAP) == PLAN['map']


def dependencies():
    # Reuse the pinned dependency archive and the two exact prior Python edits.
    previous.PLAN = dict(previous.PLAN, map=PLAN['map'])
    previous.dependencies()
    assert json.loads((OUT / 'CPYTHON.json').read_bytes()) == json.loads((BASE / 'CPYTHON.json').read_bytes())


def link():
    expected=json.loads((OUT/MAP).read_bytes())
    assert digest(OUT/MAP)==PLAN['map'] and inventory(BUILD/'kodi')==expected
    prefix=Path(os.environ['DEPENDS'])/'aarch64-linux-android-21-debug'
    for a in json.loads((OUT/'CPYTHON.json').read_bytes())['archives']:
        assert digest(prefix/a['path'])==a['after']
    file=BUILD/old.TOOL
    sys.path.insert(0,str(file.parent))
    spec=importlib.util.spec_from_file_location('retained_compiler',file)
    compiler=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compiler)
    compiler.OUT=OUT
    proof=compiler.compile_engine()
    engine=OUT/'libkodi.so'
    assert proof['complete_native_engine_compiled'] and proof['reviewed_file_count']==9419
    assert proof['native_sha256']==digest(engine)!=PLAN['engine']
    assert proof['compile_recipe_sha256']=='d4f5a12673404c077ee2aec34a9e8323537fa94257b5e8aa32dc65f722289d52'
    assert len(list(Path(os.environ['BUILD_DIR']).rglob('PythonInvoker.cpp.o')))==1
    syms=read(ndk()/'llvm-readelf','--symbols','--wide',engine)
    for name in (b'InfinityImportStopArmed',b'InfinityDeliverPendingExit'):
        assert any(line.endswith(b' '+name) and b'LOCAL' in line and b'UND' not in line for line in syms.splitlines())
    binary=engine.read_bytes()
    for marker in [b'com.projectinfinity.kodi.InfinityVideoLockBridge',b'Infinity activity observer publication refused',
                   b'InfinityPersistenceMutex',b'exactly_one_hash_verified_compat_resident_required',b'interpreter.returned',
                   b'175156814b4bab9f976e7cc454a95a06baf51a82da3a12abdbff4c28b49d087d']:
        assert marker in binary,marker
    assert b"music_library_scan" in binary and b"flock:closed:" in binary and b"flock:retired:" in binary
    assert b'/proc/self/fdinfo/' in binary
    assert len(list(Path(os.environ['BUILD_DIR']).rglob('GUIControlGroupList.cpp.o')))==1
    assert b'Infinity.DrawerOpen' in binary and b'Infinity.OptionalMotionAllowed' in binary
    added_keys = [digest(HERE/'latest'/'default.py'), digest(HERE/'latest'/'addon.xml')]
    assert all(pin.encode() in binary for pin in added_keys)
    assert b'&infinity_home=20' in binary
    before,after=old.abi(BASE/'libkodi.so'),old.abi(engine)
    save('ABI.json',dict(removed=sorted(before[0]-after[0]),added=sorted(after[0]-before[0]),
        baseline_depends=sorted(before[1]),depends=sorted(after[1]),baseline_versions=before[2],versions=after[2]))
    assert before==after,'ABI difference'
    save('ARM64.json',dict(status='PASS_ARM64_LINK_AND_537_ABI',sha256=digest(engine),baseline=PLAN['engine'],
        commit=os.environ['GITHUB_SHA'],reviewed=9419,retained=9415,symbols=len(before[0]),staged_map=PLAN['map'],
        python_objects=['ceval.o','import.o'],apk=False,fold_acceptance=False))
if __name__=='__main__':
    gate()
    {'prepare':sources,'deps':dependencies,'compile':link}[sys.argv[1]]()
