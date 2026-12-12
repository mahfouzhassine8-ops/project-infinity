"""Replay the observed competing requests in source-bound 520 dispatch and worker code."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
from stage import MAP, inventory, PINS

HERE = Path(__file__).resolve().parent


def make(source):
    generic = source/'xbmc/interfaces/generic'
    script = (generic/'ScriptInvocationManager.cpp').read_text()
    lic = (generic/'LanguageInvokerThread.cpp').read_text()
    invoker = (source/'xbmc/interfaces/python/PythonInvoker.cpp').read_text()
    harness = (HERE.parents[1]/'infinity-2103518-empty-shell-20261119/startup-harness.cpp.in').read_text()
    start = invoker.index('#if defined(TARGET_ANDROID)\n      InfinityScriptPersistence::InitializationProgress(GetId(), "native.interpreter.main_state"')
    end = invoker.index('      newInterp = true;',start) + len('      newInterp = true;')
    prefix = harness[:harness.index('  void Exercise()')].replace('@@CALL_SITE@@',invoker[start:end])+'};\n'
    # Keep the real invoker base, recursive manager lock, worker state machine,
    # both ExecuteAsync overloads and ownership/dispatch branches. Provide the
    # host thread, filesystem, handler and manager completion callback only.
    def stripped(file):
        return '\n'.join(l for l in (generic/file).read_text().splitlines()
                         if not l.startswith(('#include', '#pragma once')))
    hdr = stripped('ScriptInvocationManager.h').replace('private:', 'public:')
    common = '\n'.join([stripped('ILanguageInvocationHandler.h'),stripped('ILanguageInvoker.h'),
                      stripped('ILanguageInvoker.cpp'),hdr,stripped('LanguageInvokerThread.h')])
    threads = lic[lic.index('CLanguageInvokerThread::CLanguageInvokerThread('):lic.index('void CLanguageInvokerThread::OnException()')]
    dispatch = script[script.index('int CScriptInvocationManager::GetReusablePluginHandle('):script.index('int CScriptInvocationManager::ExecuteSync(')]
    test = (HERE/'dispatch.cpp.in').read_text()
    return ('#define INFINITY_PERSISTENCE_WAIT_TRACE_HOST\n'+prefix+
            test.replace('@@TYPES@@',common).replace('@@THREAD@@',threads).replace('@@DISPATCH@@',dispatch))


def run(source, manifest, python, sqlite_include, mode):
    assert mode in ('before','after')
    raw=manifest.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==MAP
    expected=json.loads(raw)
    if mode=='after':
        expected.update({k:v['after'] for k,v in PINS.items()})
    assert inventory(source)==expected
    with tempfile.TemporaryDirectory() as td:
        cpp=Path(td)/'dispatch.cpp'
        cpp.write_text(('#define HAS_RESTART_GUARD\n' if mode=='after' else '') + make(source))
        binary=cpp.with_suffix('')
        subprocess.run(['g++','-std=c++20','-DTARGET_POSIX','-g','-O1','-fno-omit-frame-pointer',
                        '-Wno-deprecated-declarations','-Wl,--wrap=pthread_mutex_lock',
                        '-pthread','-rdynamic','-I',python/'Include','-I',python,
                        '-I',source/'xbmc','-I',sqlite_include,cpp,
                        source/'xbmc/platform/posix/threads/RecursiveMutex.cpp',
                        python/'libpython3.11.a','-lm','-ldl','-lexpat','-l:libcrypto.so.3',
                        '-l:libsqlite3.so.0','-o',binary],check=True)
        subprocess.run([binary, mode,python/'Lib'],check=True,timeout=40)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:5]),sys.argv[5])
