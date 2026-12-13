"""Native-only successor of the reviewed 521 integration. No release or signing code."""
import hashlib, json, os, shutil, subprocess, sys, tarfile
from pathlib import Path
from stage import PLAN, HERE, apply, prepare, digest, inventory

ROOT=HERE.parents[1]
PRIOR=ROOT/'repairs/infinity-2103520-modernization/native'
# Keep the existing materializer and compiler in their own import context.
import importlib.util
def previous():
    del sys.modules['stage']
    sys.path.insert(0,str(PRIOR))
    spec=importlib.util.spec_from_file_location('producer521',PRIOR/'arm64.py')
    producer=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    return producer
old=previous()
BUILD,OUT=old.BUILD,old.OUT
BASE=ROOT/'retained521'
MAP='NATIVE-SOURCE-MAP.json'
def run(*args,cwd=BUILD):
    subprocess.run(list(map(str,args)),cwd=cwd,check=True)
def read(*args):
    return subprocess.check_output(list(map(str,args)))
def save(name,record):
    (OUT/name).write_text(json.dumps(record,sort_keys=True,indent=2)+'\n')
def gate():
    old.gate()
    assert digest(BASE/'libkodi.so')==PLAN['engine']
    assert digest(BASE/MAP)==PLAN['baseline_map']==old.PLAN['map']
    link=json.loads((BASE/'ARM64.json').read_text())
    assert link['commit']=='55238a1080d4d1fe387670f854c4e81518dc89ba' and link['sha256']==PLAN['engine']
    assert PLAN['mode']=='arm64-only-no-installer'
    request=json.loads((HERE/'ARM64-REQUEST.json').read_bytes())
    for f,v in request['files'].items():
        assert digest(ROOT/f)==v,f
def sources():
    old.prepare(ROOT/'inputs/verified-p0-native-source.tar.gz',old.BASE/MAP,BUILD)
    assert old.checked()==json.loads((BASE/MAP).read_bytes())
    assert digest(OUT/MAP)==PLAN['baseline_map']
    prepare(BUILD/'kodi',BASE/MAP,OUT/MAP)
    save('NATIVE-DELTA.json',PLAN['native'])
def ndk():
    return Path(os.environ['ANDROID_HOME'])/'ndk'/os.environ['NDK_VER']/'toolchains/llvm/prebuilt/linux-x86_64/bin'
def archive_members(archive):
    # LLVM archives can have duplicate basenames. Compare every occurrence
    # in order including long names, excluding only the generated symbol index.
    rows=[]
    with archive.open('rb') as f:
        assert f.read(8)==b'!<arch>\n'
        while header:=f.read(60):
            assert len(header)==60 and header[-2:]==b'`\n'
            size=int(header[48:58]); name=header[:16].strip()
            data=f.read(size);assert len(data)==size
            if size%2:f.read(1)
            if name in (b'/',b'/SYM64/'):continue
            rows.append((name.decode().rstrip('/'),hashlib.sha256(data).hexdigest()))
    return rows
def dependencies():
    assert digest(OUT/MAP)==PLAN['map'] and inventory(BUILD/'kodi')==json.loads((OUT/MAP).read_text())
    run('python3','repairs/android-checkpoint-shutdown/native_ci.py','verify-dependencies')
    prefix=Path(os.environ['DEPENDS'])/'aarch64-linux-android-21-debug'
    src=BUILD/'python-521'
    src.mkdir()
    archive=BUILD/'Python-3.11.7.tar.xz'
    if not archive.exists():
        run('curl','-fSL','--retry','3','https://www.python.org/ftp/python/3.11.7/Python-3.11.7.tar.xz','-o',archive)
    assert hashlib.sha512(archive.read_bytes()).hexdigest()==PLAN['python_sha512']
    assert PLAN['python_sha512'] in (BUILD/'kodi/tools/depends/target/python3/PYTHON3-VERSION').read_text()
    run('tar','-xJf',archive,'--strip-components=1','-C',src)
    apply(src,'python')
    shutil.copyfile(prefix/'include/python3.11/pyconfig.h',src/'pyconfig.h')
    tools=ndk()
    common='-DANDROID -fexceptions -funwind-tables -fstack-protector-strong -no-canonical-prefixes -fPIC -DPIC -mtune=cortex-a53 -Og -g -D_DEBUG'.split()
    common+=['-isystem',prefix/'include/android-21','-isystem',prefix/'include']
    flags='-c -Wsign-compare -Wunreachable-code -DNDEBUG -g -fwrapv -O3 -Wall'.split()+common
    flags+='-std=c11 -Wextra -Wno-unused-parameter -Wno-missing-field-initializers -Wstrict-prototypes -Werror=implicit-function-declaration -fvisibility=hidden -I./Include/internal -I. -I./Include'.split()+common+['-DPy_BUILD_CORE']
    for unit in ('ceval','import'):
        run(tools/'aarch64-linux-android21-clang',*flags,'-o',unit+'.o','Python/'+unit+'.c',cwd=src)
    libs=sorted(set(p.resolve() for p in (prefix/'lib').rglob('libpython3.11.a')))
    assert libs
    receipt=[]
    for lib in libs:
        assert lib.is_relative_to(prefix)
        before=archive_members(lib)
        assert all(sum(n==unit for n,h in before)==1 for unit in ('import.o','ceval.o'))
        temp=src/'candidate.a'
        shutil.copyfile(lib,temp)
        run(tools/'llvm-ar','rcs',temp,'ceval.o','import.o',cwd=src)
        after=archive_members(temp)
        assert [n for n,h in before]==[n for n,h in after]
        diff={n:[a,b] for (n,a),(_,b) in zip(before,after) if a!=b}
        assert set(diff)=={'ceval.o','import.o'} and all(digest(src/n)==h[1] for n,h in diff.items())
        receipt.append(dict(path=str(lib.relative_to(prefix)),before=digest(lib),after=digest(temp),members=len(after),changes=diff))
        temp.replace(lib)
    save('CPYTHON.json',dict(archives=receipt,inputs=PLAN['python'],sha512=PLAN['python_sha512']))
    print('Only ceval.o and import.o replaced',receipt)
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
    before,after=old.abi(BASE/'libkodi.so'),old.abi(engine)
    save('ABI.json',dict(removed=sorted(before[0]-after[0]),added=sorted(after[0]-before[0]),
        baseline_depends=sorted(before[1]),depends=sorted(after[1]),baseline_versions=before[2],versions=after[2]))
    assert before==after,'ABI difference'
    save('ARM64.json',dict(status='PASS_ARM64_LINK_AND_521_ABI',sha256=digest(engine),baseline=PLAN['engine'],
        commit=os.environ['GITHUB_SHA'],reviewed=9419,retained=9417,symbols=len(before[0]),staged_map=PLAN['map'],
        python_objects=['ceval.o','import.o'],apk=False,fold_acceptance=False))
if __name__=='__main__':
    gate()
    {'prepare':sources,'deps':dependencies,'compile':link}[sys.argv[1]]()
