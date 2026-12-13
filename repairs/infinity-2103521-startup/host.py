"""Focused 521 integration fixture. Reuse the previously built host runtime and extension objects."""
import os,sys,subprocess,shutil,json,tempfile,re
from pathlib import Path
from stage import HERE,PLAN,apply,digest

def run(*cmd,**kw):
    subprocess.run(list(map(str,cmd)),check=True,**kw)

def build(tree,py,lab,build):
    base=build/'pins'
    (base/'Python').mkdir(parents=True)
    for k,v in PLAN['native'].items():
        assert digest(tree/k)==v['after']
    for k in PLAN['python']:
        shutil.copyfile(py/k,base/k)
    apply(base,'python')
    source=(tree/'xbmc/interfaces/python/PythonInvoker.cpp').read_text()
    def section(a,b):
        i=source.index(a)
        return source[i:source.index(b,i)]
    create=section('      m_mainThreadState = PyThreadState_New(owner->interp);','      newInterp = true;')+'      newInterp = true;'
    stop=section('#if defined(TARGET_ANDROID)\n      const auto* ordinaryStop =', '#if defined(TARGET_ANDROID)\n      InfinityVfsOpenTrace::Request(GetId(),"async_python_exception_set")')
    helpers=section('// Per-interpreter state is accessed only', '// Invoked ONLY on a native checkpoint')
    data=(HERE/'host.cpp.in').read_text().replace('@@STOP@@',stop).replace('@@HELPERS@@',helpers).replace('@@CREATE@@',create)
    assert '@@' not in data
    (build/'host.cpp').write_text(data)
    inc=['-I'+str(py/k) for k in ['Include/internal','.','Include','Python']]
    for unit in ('import','ceval'):
        run('gcc','-c','-O1','-g','-fno-omit-frame-pointer','-fvisibility=hidden','-DNDEBUG','-DPy_BUILD_CORE',*inc,'-o',build/(unit+'.o'),base/'Python'/(unit+'.c'))
    run('objcopy','--globalize-symbol=import_lock','--globalize-symbol=import_lock_level','--globalize-symbol=import_lock_thread',build/'import.o',build/'read.o')
    run('g++','-std=c++20','-Wno-deprecated-declarations','-pthread','-no-pie','-rdynamic',
        *['-Wl,--wrap='+n for n in ('Py_Initialize','stat64','PyThread_acquire_lock')],
        '-I'+str(tree/'xbmc'),'-I'+str(py.parent/'sqlite-autoconf-3390400'),*inc,
        build/'host.cpp',lab/'static/reg.o',lab/'static/extensions.o',build/'read.o',build/'ceval.o',py/'libpython3.11.a',
        '-lm','-ldl','-lexpat','-l:libffi.so.8','-l:libcrypto.so.3','-l:libsqlite3.so.0','-o',build/'startup')

def check(py,build):
    result={}
    for case in ['collision','natural','delay','cooperate','idle','open-transaction']:
        env=dict(os.environ)
        if case=='open-transaction':env['OPEN_TXN']='1'
        with tempfile.TemporaryDirectory(dir=build) as d:
            p=subprocess.run([build/'startup','collision' if case=='open-transaction' else case,py/'Lib'],cwd=d,
                             env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=26)
        (build/(case+'.log')).write_text(p.stdout)
        assert not re.search(r'Traceback|Exception in thread|Assertion|ModuleNotFoundError|ImportError',p.stdout)
        if case=='open-transaction':
            assert p.returncode==42 and 'transaction_still_blocked' in p.stdout
            result[case]='sqlite_pending_transaction_at_retirement'
        else:
            assert p.returncode==0,(case,p.returncode,p.stdout[-450:])
            line,=[l for l in p.stdout.splitlines() if ' at=final ' in l]
            row={k:int(v) for k,v in (p.split('=') for p in line.split()[2:]) if k!='child_tid'}
            assert all(row[k]==23 for k in ['gil','create','returned','ledger_done','observer_begin','script_enter','retired'])
            assert all(row[k]==0 for k in ['import_waiters','depth','owner_child','ledger_slow','ledger_lost','overflow'])
            assert row['child_done']==row['service_done']==1
            assert 'ledger active=0 blocking=0 advisory=0' in p.stdout
            if case in ('collision','natural','delay'):
                assert len(re.findall('interruption_frame=child ',p.stdout))==1
            if case in ('collision','natural'):
                assert row['child_import_waits']>0 and 'child_owns_import=1' not in p.stdout
            result[case]=row
        print(case,result[case],flush=True)
    (build/'host-results.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    tree,py,lab,b=map(lambda p:Path(p).resolve(),sys.argv[1:])
    b.mkdir()
    build(tree,py,lab,b)
    check(py,b)
