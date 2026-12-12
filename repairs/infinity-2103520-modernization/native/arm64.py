"""Isolated native-only ARM64 integration against the signed 520 library and ABI."""
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from materialize import REFS, ENGINE, HERE, MAP, sha, prepare, blob
from stage import inventory, PINS

ROOT=HERE.parents[2]
BUILD=ROOT/'arm64-520'
OUT=BUILD/'native-output'
BASE=ROOT/'retained520'
PLAN=json.loads((HERE/'ARM64-REQUEST.json').read_text())
TOOL=Path('repairs/universal-persistence-2103401/build.py')
RECIPE=Path('scripts/infinity_live_app_ci_2.sh')


def run(*args, cwd=BUILD):
    subprocess.run(args,cwd=cwd,check=True)


def gate():
    if not __debug__:
        raise ValueError('Source checks require assertions')
    assert os.environ['GITHUB_REF']=='refs/heads/work/infinity-2103520-modernization'
    assert os.environ['NDK_VER']=='21.4.7075529'
    assert sha(BASE/'libkodi.so')==ENGINE
    assert sha(BASE/'NATIVE-SOURCE-MAP.json')==MAP
    proof=json.loads((BASE/'MUTEX-ARM64.json').read_bytes())
    assert proof['source']==REFS['2f78bcfa'] and proof['engine_sha256']==ENGINE and proof['full_arm64_link']
    assert PLAN['engine']==ENGINE and PLAN['files']==PINS
    assert PLAN['mode']=='arm64-only-no-installer'
    for p in (RECIPE, TOOL, Path('repairs/android-checkpoint-shutdown/native_ci.py'),
              Path('repairs/android-checkpoint-shutdown/install_ndk.sh')):
        assert (BUILD/p).read_bytes()==blob('9ce852eb',str(p))
    assert sha(BUILD/RECIPE)=='c9cad789b9f2ce8b29deff1ef171193794511073e40c36116130e06355e0d692'
    os.environ['GITHUB_WORKSPACE']=str(BUILD)


def checked():
    assert sha(OUT/'NATIVE-SOURCE-MAP.json')==PLAN['map']
    expected=json.loads((OUT/'NATIVE-SOURCE-MAP.json').read_bytes())
    assert len(expected)==9419
    return expected


def deps():
    assert inventory(BUILD/'kodi')==checked()
    recipe=(BUILD/RECIPE).read_text()
    start=recipe.index('\ncd kodi/tools/depends\n')
    end=recipe.index('\nmake -C target/cmakebuildsys BUILD_DIR="$BUILD_DIR"',start)
    run('bash','-c','set -euo pipefail\nmkdir -p "$DEPENDS" "$TARBALLS" "$BUILD_DIR"\n'+recipe[start:end])
    run('python3','repairs/android-checkpoint-shutdown/native_ci.py','mark-dependencies')


def abi(library):
    tool=Path(os.environ['ANDROID_HOME'])/'ndk/21.4.7075529/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf'
    def elf(*args):
        return subprocess.check_output([tool,*args,library],text=True)
    header=elf('-h')
    assert all(f in header for f in ['ELF64','AArch64','DYN'])
    symbols=set()
    for line in elf('--dyn-syms','--wide').splitlines():
        row=line.split()
        if len(row)>=8 and row[4] in ('GLOBAL','WEAK') and row[5] in ('DEFAULT','PROTECTED') and row[6]!='UND':
            symbols.add((row[7],row[3],row[4],row[5]))
    assert any(k[0]=='InfinityCommandCenterIdentityV1' for k in symbols)
    deps=set(re.findall(r'Shared library: \[([^\]]+)\]',elf('-d')))
    versions=tuple(re.findall(r'Rev:\s*\d+[^\n]*?Name:\s*(\S+)',elf('--version-info')))
    return symbols,deps,versions


def compile_only():
    expected=checked()
    file=BUILD/TOOL
    sys.path.insert(0,str(file.parent))
    spec=importlib.util.spec_from_file_location('retained_compiler',file)
    compiler=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compiler)
    compiler.OUT=OUT
    original=compiler.checked_sources
    def verify(root,pins,allow_generated=False):
        assert root==BUILD/'kodi' and pins==expected
        extras=original(root,pins,allow_generated=True)
        if not allow_generated:
            assert all(k.startswith('tools/depends/') for k in extras)
        return extras
    compiler.checked_sources=verify
    proof=compiler.compile_engine()
    engine=OUT/'libkodi.so'
    assert proof['complete_native_engine_compiled'] and proof['reviewed_file_count']==9419
    assert proof['native_sha256']==sha(engine)!=ENGINE
    assert proof['compile_recipe_sha256']=='d4f5a12673404c077ee2aec34a9e8323537fa94257b5e8aa32dc65f722289d52'
    root=Path(os.environ['BUILD_DIR'])
    for path in PINS:
        if path.endswith('.cpp'):
            assert len(list(root.rglob(Path(path).name+'.o')))==1,path
    binary=engine.read_bytes()
    for marker in [b'com.projectinfinity.kodi.InfinityVideoLockBridge',
                   b'Infinity activity observer publication refused', b'InfinityPersistenceMutex',
                   b'exactly_one_hash_verified_compat_resident_required',b'interpreter.returned',
                   b'175156814b4bab9f976e7cc454a95a06baf51a82da3a12abdbff4c28b49d087d']:
        assert marker in binary,marker
    before,after=abi(BASE/'libkodi.so'),abi(engine)
    diff=dict(removed=sorted(before[0]-after[0]),added=sorted(after[0]-before[0]),
              baseline_depends=sorted(before[1]),depends=sorted(after[1]),
              baseline_versions=before[2],versions=after[2])
    (OUT/'ABI.json').write_text(json.dumps(diff,indent=2)+'\n')
    assert before==after,'ARM64 ABI difference, see ABI.json'
    result=dict(status='PASS_ARM64_LINK_AND_520_ABI',sha256=sha(engine),baseline=ENGINE,
                commit=os.environ['GITHUB_SHA'],reviewed=9419,retained=9412,
                symbols=len(before[0]),staged_map=PLAN['map'],apk=False,fold_acceptance=False)
    (OUT/'ARM64.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__=='__main__':
    gate()
    if sys.argv[1]=='prepare':
        prepare(ROOT/'inputs/verified-p0-native-source.tar.gz',BASE/'NATIVE-SOURCE-MAP.json',BUILD)
        checked()
    elif sys.argv[1]=='deps':
        deps()
    elif sys.argv[1]=='compile':
        compile_only()
    else:
        raise ValueError('Unknown stage')
