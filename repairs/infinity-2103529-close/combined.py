"""Run the monitor test with four unrelated inaccessible handles at Exit."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOST = HERE.parent / "infinity-2103529-monitor"
source, out = map(lambda s: Path(s).resolve(), sys.argv[1:])
if not __debug__ or out.exists():
    raise SystemExit("Use a fresh output directory and enable assertions")
for pin in (HOST, HERE):
    import hashlib
    for name, row in json.loads((pin / "inputs.json").read_bytes())["native"].items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == row["after"]
fixture = (HOST / "fixture.cpp.in").read_text()
driver = (HOST / "check.py").read_text()
extra = r"""
// Deterministic in-process test double for the Android getattr outcome.
// File descriptors, procfs identity reads, events and actual locks are real.
static int restrictedHandles[4]={-1,-1,-1,-1};
static unsigned seen=0;
extern "C" int __real_fstat64(int, struct stat64*);
extern "C" int __wrap_fstat64(int fd, struct stat64* result) {
  for(unsigned i=0;i<4;++i)
    if(fd>=0 && restrictedHandles[i]==fd) {
      seen |= 1U << i; errno=EACCES;return -1;
    }
  return __real_fstat64(fd,result);
}
"""
fixture = fixture.replace('@host_setup@', extra + '\n@host_setup@')
fixture = fixture.replace('  assert(B::Begin(73));', '''
  for(auto& fd:restrictedHandles){
    fd=::open("/dev/null",O_RDONLY|O_CLOEXEC);
    assert(fd>=0);
  }
  assert(B::Begin(73));''')
fixture = fixture.replace('  auto snap=B::GetSnapshot();',
                          '  auto snap=B::GetSnapshot();\n  assert(seen==15);')
driver = driver.replace('here = Path(__file__).resolve().parent', 'here = Path(' + repr(str(HOST)) + ')')
driver = driver.replace("(here/'fixture.cpp.in').read_text()", "Path(__file__).with_suffix('.in').read_text()")
driver = driver.replace('g++ -I"$L" -std=', 'g++ -I"$L" -Wl,--wrap=fstat64 -std=')
assert 'assert(seen==15)' in fixture and '--wrap=fstat64' in driver
with tempfile.TemporaryDirectory() as scratch:
    script = Path(scratch) / 'combined.py'
    script.write_text(driver)
    script.with_suffix('.in').write_text(fixture)
    subprocess.run([sys.executable, script, source, out], check=True)
