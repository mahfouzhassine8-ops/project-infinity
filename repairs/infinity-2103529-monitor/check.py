"""Exercise the selected 529 monitor path in a private CPython subinterpreter."""
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
retained = here.parent / 'infinity-2103527-retirement'
source = Path(sys.argv[1]).resolve()
target = Path(sys.argv[2]).resolve()
mod = source / 'xbmc/interfaces/python'
prior = (retained/'observer.cpp.in').read_text()
hook = (mod/'LanguageHook.cpp').read_text()
xp = (mod/'XBPython.cpp').read_text()
patched = 'CheckpointMonitorOwner(' in xp

def function(src, name):
    start = src.index(name)
    indent = src[src.rindex('\n', 0, start)+1:start]
    return src[start:src.index('\n'+indent+'}', start)+len(indent)+2]

blocks = {
    'host_includes': prior[:prior.index('int main(')],
    'host_setup': prior[prior.index('int main('):prior.index('  if(mode=="old"')],
    'get_invoker': function(hook,'long PythonLanguageHook::GetInvokerId()'),
    'unregister': function(xp,'void XBPython::UnregisterPythonMonitorCallBack('),
    'register': function(xp,'void XBPython::RegisterPythonMonitorCallBack('),
    'notify': function(xp,'void XBPython::NotifyScriptAborting('),
    'patched': str(patched).lower(), 'checkpoint_owner':'', 'bind':'', 'bind_other':'',
}
if patched:
    blocks['checkpoint_owner'] = function(xp,'static long CheckpointMonitorOwner(')
    h = (mod/'LanguageHook.h').read_text()
    assert 'long m_checkpointOwner{-1};' in h
    invoker=(mod/'PythonInvoker.cpp').read_text()
    assert 'm_languageHook->m_checkpointOwner = GetId();\n#endif\n    m_languageHook->RegisterMe();' in invoker
    blocks['bind'] = 'owner->m_checkpointOwner=22;'
    blocks['bind_other'] = 'other->m_checkpointOwner=13;'
template=(here/'fixture.cpp.in').read_text()
for name, text in blocks.items():
    template=template.replace('@'+name+'@',text)
assert '@' not in template.replace('@contextlib.contextmanager','')
target.mkdir(parents=True,exist_ok=True)
(target/'observer.cpp.in').write_text(template)
(target/'utils').mkdir(exist_ok=True)
(target/'utils/log.h').write_text('#pragma once\nstruct CLog { template<typename... A> static void Log(A...) {} }; constexpr int LOGDEBUG=0, LOGWARNING=1;\n')
env = dict(os.environ,L=str(target),B=str(target))
compile_host=(retained/'compile-host.sh').read_text().replace('g++ -std=', 'g++ -I"$L" -std=')
subprocess.run(['bash','-c',compile_host,'compile-host.sh',source,'monitor'],env=env,check=True)
for case in ['early','late','direct']+(['duplicate','buffer','sqlite'] if patched else []):
    with tempfile.TemporaryDirectory(dir=target) as d:
        home=Path(d)/'profile/addon_data/script.infinityqa.locks'
        home.mkdir(parents=True)
        sentinel=home/'settings.xml'
        sentinel.write_bytes(b'<settings><setting id="fixture">unchanged</setting></settings>')
        pre=hashlib.sha256(sentinel.read_bytes()).digest()
        (Path(d)/'startup.py').write_text('import control\nobserved=control.observed\n')
        (Path(d)/'control.py').write_text('observed=register_monitor()\n')
        subprocess.run([target/'monitor',case,Path(env['PY'])/'Lib'],cwd=d,check=True,timeout=20)
        assert hashlib.sha256(sentinel.read_bytes()).digest()==pre
