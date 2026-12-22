"""Compile the x64 entry point and generate an exact NSIS install/uninstall inventory."""
import json
import os
import shutil
import subprocess
from stage import APP, OUT, ROOT, safe, sha, win_identity

CC = 'x86_64-w64-mingw32-gcc-posix'


def run(*args):
    print('+', *args, flush=True)
    subprocess.run(args, check=True)


def tree(root):
    return {safe(p.relative_to(root).as_posix()): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}


def native():
    paths = tree(APP)
    # Bind the engine, first-party service and UI entry points, including the
    # manifest used to verify every imported Command Center module in process.
    with (OUT / 'payload.h').open('w') as out:
        out.write('static const struct { const WCHAR *path; BYTE sha256[32]; } pins[] = {\n')
        for path, digest in paths.items():
            if path in ('InfinityEngine.bin', 'system/addon-manifest.xml', 'system/settings/settings.xml',
                        'addons/skin.infinity.diggz/Infinity-Protected-Manifest.json') or (
                    path.split('/')[0] == 'addons' and
                    (path.endswith('/addon.xml') or path.split('/')[1] in win_identity.OWNERS
                     or ('infinity' in path and path.endswith('.py')))):
                data = ','.join('0x'+digest[i:i+2] for i in range(0, 64, 2))
                out.write('{L'+json.dumps(path.replace('/', '\\'))+',{'+data+'}},\n')
        out.write('};\n')
    run('x86_64-w64-mingw32-windres', '--preprocessor='+CC, '--preprocessor-arg=-E', '--preprocessor-arg=-xc',
        '--preprocessor-arg=-DRC_INVOKED', 'Infinity.rc', '-O', 'coff', '-o', 'out/icon.o')
    run(CC, '-Os', '-std=c11', '-Wall', '-Wextra', '-Werror', '-DUNICODE', '-DQA_BUILD=1',
        '-Iout', '-municode', '-mwindows', '-static', '-s', '-Wl,--no-insert-timestamp',
        '-o', 'out/app/Infinity.exe', 'Infinity.c', 'out/icon.o', '-lbcrypt', '-lshell32', '-lwinhttp')
    shutil.copyfile(APP/'Infinity.exe', OUT/'Infinity.exe')
    print('Infinity.exe SHA-256', sha(OUT/'Infinity.exe'))


def package():
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    (APP/'Infinity.build').write_text(f'Infinity Windows 1.0.0.1\n{commit}\n')
    for path in ('INSTALL.txt', 'COMPATIBILITY.md', 'SOURCE.md'):
        shutil.copyfile(ROOT/path, APP/path)
    shutil.copyfile(OUT/'COMPONENTS.json', APP/'COMPONENTS.json')
    inventory = tree(APP)
    if len(set(p.casefold() for p in inventory)) != len(inventory):
        raise ValueError('Case-insensitive path collision in payload')
    with (OUT/'files.nsh').open('w') as add, (OUT/'remove.nsh').open('w') as remove:
        parent, dirs = None, set()
        for path in inventory:
            if any(s in path.lower() for s in ('cobra', 'portable_data', '.apk', '.dex', '.so/')) or path.endswith('.so'):
                raise ValueError('Invalid installation path ' + path)
            os.utime(APP/path, (1767225600, 1767225600))
            name = path.replace('$', '$$')
            rel = name.replace('/', '\\')
            directory = rel.rpartition('\\')[0]
            if parent != directory:
                parent = directory
                add.write('SetOutPath "$INSTDIR'+('\\'+parent if parent else '')+'"\n')
            add.write('File "out/app/'+name+'"\n')
            remove.write('Delete "$INSTDIR\\'+rel+'"\n')
            while directory:
                dirs.add(directory)
                directory = directory.rpartition('\\')[0]
        for directory in sorted(dirs, reverse=True):
            remove.write('RMDir "$INSTDIR\\'+directory+'"\n')
        add.write('SetOutPath "$INSTDIR"\n')
    (OUT/'PAYLOAD.json').write_text(json.dumps(inventory, sort_keys=True, indent=2)+'\n')
    os.utime(OUT / "vc_redist.x64.exe", (1767225600, 1767225600))
    run('makensis', '-V3', '-WX', 'installer.nsi')


if __name__ == '__main__':
    native()
    package()
