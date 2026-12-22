"""Read-only PE, add-on and installer integrity checks. Never runs the app."""
import json
import shutil
import subprocess
from pathlib import Path
import pefile
from compile import tree
from stage import OUT, APP, ENGINE, VC, sha, check
from inputs import BUNDLE, CACHE, QA, KODI

SYSTEM = set("""advapi32 bcrypt cfgmgr32 comctl32 crypt32 d3d11 d3dcompiler_47 dinput8
dnsapi dsound dwmapi dwrite dxgi gdi32 iphlpapi kernel32 mpr msvcrt netapi32 ntdll
ole32 oleaut32 pdh powrprof rpcrt4 setupapi shell32 shlwapi user32 version winhttp winmm
ws2_32 wsdapi wintrust normaliz uxtheme comdlg32 imm32 usp10""".split())
RUNTIME = {'concrt140', 'msvcp140', 'vcruntime140', 'vcruntime140_1'}
SETUP = OUT / 'Infinity-Windows-x64-QA.exe'


def pe_info(path):
    with pefile.PE(str(path), fast_load=True) as pe:
        if pe.FILE_HEADER.Machine != 0x8664 or pe.OPTIONAL_HEADER.Magic != 0x20B:
            raise ValueError('Wrong PE platform ' + str(path))
        pe.parse_data_directories(directories=[1, 13])
        names = sorted({i.dll.decode().lower() for attr in ('DIRECTORY_ENTRY_IMPORT', 'DIRECTORY_ENTRY_DELAY_IMPORT')
                        for i in getattr(pe, attr, [])})
        cert = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
        return dict(imports=names, architecture='AMD64 PE32+', certificate_table_bytes=cert.Size)


def verify():
    archive = OUT / 'extracted'
    if archive.exists():
        shutil.rmtree(archive)
    subprocess.run([shutil.which('7z'), 'x', '-y', '-o'+str(archive), str(SETUP)], check=True)
    expected = json.loads((OUT / 'PAYLOAD.json').read_text())
    actual = tree(archive)
    diff = [name for name in expected if expected[name] != actual.get(name)]
    extra = [name for name in actual if name not in expected and
             not (name.startswith('$PLUGINSDIR/') or name == 'Uninstall.exe')]
    if diff or extra or tree(APP) != expected:
        raise ValueError(f'NSIS payload mismatch {len(diff)} differences {diff[:8]} extras {extra[:8]}')
    check(archive / '$PLUGINSDIR/vc_redist.x64.exe', VC)
    check(archive / 'InfinityEngine.bin', ENGINE)
    check(archive / 'Infinity.exe', sha(OUT / 'Infinity.exe'))
    setup = pe_info(SETUP)
    native = {p: pe_info(archive / p) for p in expected if Path(p).suffix.lower() in ('.exe','.bin','.dll','.pyd')}
    if setup['certificate_table_bytes'] or native['Infinity.exe']['certificate_table_bytes']:
        raise ValueError('Unexpected signing state. Verify Authenticode separately.')
    missing = set()
    for name, info in list(native.items()) + [('setup', setup)]:
        for dep in info['imports']:
            if (dep.startswith('api-ms-win-') or Path(dep).stem in SYSTEM or
                    (name != 'setup' and (Path(dep).stem in RUNTIME or
                     dep in {p.lower() for p in native} or
                     str(Path(name).parent / dep).lower() in {p.lower() for p in native}))):
                continue
            missing.add((name, dep))
    if missing:
        raise ValueError(f'Unresolved PE imports {missing}')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    if (archive/'Infinity.build').read_text().splitlines()[-1] != commit:
        raise ValueError('Windows commit and package mismatch')
    info = dict(project='Infinity', version='1.0.0.1', branch='infinity-windows-x64',
                source=commit, engine_installer_sha256=KODI, source_apk_sha256=QA,
                staged_input_sha256=sha(CACHE/BUNDLE), signature='UNSIGNED',
                runtime='NOT RUN', app_files_compared=len(expected), pe_files=len(native),
                application=native, setup=setup,
                artifacts={p.name:sha(p) for p in [SETUP, OUT/'Infinity.exe', OUT/'PAYLOAD.json',
                                                   OUT/'COMPONENTS.json', archive/'InfinityEngine.bin']})
    (OUT/'BUILD.json').write_text(json.dumps(info, indent=2, sort_keys=True)+'\n')
    print(f'Verified {len(expected)} installed files, bundled VC runtime and {len(native)} AMD64 application images.')
    print('Launcher and installer AMD64, unsigned. No unresolved normal or delay imports.')
    print('Windows commit', commit, 'installer SHA-256', sha(SETUP))
    report = f"""# Infinity for Windows x64 • QA 1

Windows commit [`{commit}`](https://github.com/mahfouzhassine8-ops/project-infinity/commit/{commit})
builds version 1.0.0.1. The extracted Infinity.build contains that commit.

| Selected check | Result |
| --- | --- |
| GCC 14.2.0 MinGW-w64 native launcher and resources | Compiled AMD64 PE32+ |
| Official Kodi 21.3 x64 engine | Integrated, unchanged SHA-256 `{ENGINE}` |
| Windows Python and add-on dependencies | Python 3.8 syntax and declared mandatory add-on imports checked |
| PE imports | {len(native)} AMD64 application images checked including delay imports. Bundled files, VC++ x64 or Windows system libraries satisfy the import lists. |
| NSIS 3.11 AMD64 Unicode setup | Compiled and extracted. All {len(expected)} payload files and the VC++ installer matched SHA-256. |
| Authenticode | **Unsigned** launcher and setup. No certificate table present. |
| Installer SHA-256 | `{sha(SETUP)}` |
| Infinity.exe SHA-256 | `{sha(OUT/'Infinity.exe')}` |

The packaged engine was integrated from the verified Windows distribution.
The native launcher and installer were compiled for this release. PE imports
do not cover every dynamically loaded codec, online service or device driver.

**Not run** — installer execution, application launch, playback, provider sign-in,
input, hardware acceleration, HDR, DPI, upgrade, uninstallation, recovery,
shutdown, reopening, Android workflows and physical device tests. The owner
performs acceptance. See COMPATIBILITY.md for feature limitations, SOURCE.md for
source provenance and INSTALL.txt for installation and rollback.
"""
    (OUT/'BUILD.md').write_text(report)
    for path in ('INSTALL.txt', 'COMPATIBILITY.md', 'SOURCE.md'):
        shutil.copyfile(APP/path, OUT/path)
    artifacts = [SETUP, OUT/'Infinity.exe', CACHE/BUNDLE]
    artifacts.extend(OUT/p for p in ('COMPONENTS.json','BUILD.json','BUILD.md','PAYLOAD.json',
                                     'INSTALL.txt','COMPATIBILITY.md','SOURCE.md'))
    (OUT/'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in artifacts))


if __name__ == '__main__':
    verify()
