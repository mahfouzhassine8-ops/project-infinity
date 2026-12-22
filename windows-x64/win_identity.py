"""Stage Windows-only Command Center modules from the pinned 2103545 payload.

The native Windows launcher pins the staged entry points. Entry points bind the
Windows manifest and loader. The source-only import guard, ownership checks and
in-flight generation checks remain in effect. No Android signing material is used.
"""
import ast
import hashlib
from pathlib import Path
import re

CC = 'script.infinity.commandcenter'
OWNERS = (CC, 'script.infinity.rails', 'script.infinity.uirepair', 'script.infinity.watchedbridge')
SOURCE = 'd1dd20ec6c64ab2c6295f2797ca5f7620e0e5a48a4e33103ad50289baddcb822'
MANIFEST = 'INFINITY-WINDOWS-MODULES.v1'
MARK = '0' * 64

# Only Kodi's embedded Windows standard library can supply bootstrap imports.
BOOTSTRAP = r"""
# INFINITY_WINDOWS_MODULE_BOOTSTRAP_V1
import sys as _infinity_sys
import xbmcaddon as _infinity_addon
import xbmcvfs as _infinity_vfs
_infinity_paths = _infinity_sys.path[:]
_infinity_digest = '@MANIFEST@'
try:
    _infinity_sys.path[:] = [_infinity_vfs.translatePath('special://xbmc/system/Python/' + sub)
                             for sub in ('DLLs', 'Lib')]
    import hashlib as _infinity_hash
    import types as _infinity_types
    from pathlib import Path as _InfinityPath
    _infinity_cc = _infinity_addon.Addon('script.infinity.commandcenter')
    _infinity_folder = _InfinityPath(_infinity_vfs.translatePath('special://xbmc/addons'))
    _infinity_dir = _infinity_folder / 'script.infinity.commandcenter'
    if (_InfinityPath(_infinity_vfs.translatePath(_infinity_cc.getAddonInfo('path'))) != _infinity_dir
            or not _infinity_dir.is_absolute() or _infinity_dir.resolve(strict=True) != _infinity_dir):
        raise RuntimeError('Infinity requires the bundled Windows Command Center.')
    _infinity_root = str(_infinity_dir)
    _infinity_loader = _infinity_dir / 'module_contract.py'
    with _infinity_loader.open('rb') as _infinity_stream:
        _infinity_raw = _infinity_stream.read(4 * 1024 * 1024 + 1)
    if _infinity_hash.sha256(_infinity_raw).hexdigest() != '@LOADER@':
        raise RuntimeError('Windows module loader integrity check failed.')
    _infinity_contract_module = _infinity_sys.modules.get('module_contract')
    if _infinity_contract_module is None:
        _infinity_contract_module = _infinity_types.ModuleType('module_contract')
        _infinity_contract_module.__file__ = str(_infinity_loader)
        _infinity_contract_module.WINDOWS_DIGEST = _infinity_digest
        _infinity_sys.modules['module_contract'] = _infinity_contract_module
        exec(compile(_infinity_raw, str(_infinity_loader), 'exec', dont_inherit=True),
             _infinity_contract_module.__dict__)
    elif (_infinity_contract_module.WINDOWS_DIGEST != _infinity_digest or
          _infinity_contract_module.__file__ != str(_infinity_loader)):
        raise RuntimeError('Conflicting Infinity Windows module generation.')
finally:
    _infinity_sys.path[:] = _infinity_paths
_infinity_sys.path.insert(0, _infinity_root)
_infinity_contract = _infinity_contract_module.active_contract(
    _infinity_root, _infinity_cc.getAddonInfo('version'))
_infinity_entry = _infinity_contract.relative_origin(__file__)
if _infinity_entry not in _infinity_contract.entries:
    raise RuntimeError('Unrecognized Infinity Windows entry point.')
_infinity_contract.source(_infinity_entry)
del _infinity_raw, _infinity_paths
# END_INFINITY_WINDOWS_MODULE_BOOTSTRAP_V1
"""

# Windows has neither dir_fd traversal nor directory fsync. Use a component-wise
# reparse check, compare opened handles and keep the digest of the bytes executed.
WIN_IO = r'''
class WindowsMutex:
    """One named Windows kernel object across Kodi Python subinterpreters."""
    def __init__(self, name):
        self.api = ctypes.WinDLL('kernel32', use_last_error=True)
        handle = ctypes.c_void_p
        self.api.CreateMutexW.argtypes = (handle, ctypes.c_int, ctypes.c_wchar_p)
        self.api.CreateMutexW.restype = handle
        self.api.CloseHandle.argtypes = (handle,)
        self.api.WaitForSingleObject.argtypes = (handle, ctypes.c_uint)
        self.api.WaitForSingleObject.restype = ctypes.c_uint
        self.api.ReleaseMutex.argtypes = (handle,)
        label = 'Local\\Infinity.Windows.%d.%s' % (os.getpid(), name)
        ctypes.set_last_error(0)
        self.handle = self.api.CreateMutexW(None, False, label)
        status = ctypes.get_last_error()
        if not self.handle:
            raise ctypes.WinError(status)
        self.exists = status == 183  # ERROR_ALREADY_EXISTS

    @classmethod
    def claim(cls, name):
        # Existence alone is an atomic, non-reentrant search admission.
        owner = cls(name)
        if not owner.exists:
            return owner
        owner.close()
        return None

    def close(self):
        if self.handle:
            self.api.CloseHandle(self.handle)
            self.handle = None

    def __enter__(self):
        # Profile writers can nest on one Win32 thread. Waiters in other
        # interpreters release the GIL during the bounded WinDLL call.
        result = self.api.WaitForSingleObject(self.handle, 5000)
        if result == 0:
            return self
        if result == 0x80:
            self.api.ReleaseMutex(self.handle)
        self.close()
        raise RuntimeError('Could not safely acquire the Infinity profile writer.')

    def __exit__(self, exc_type, exc_value, trace):
        try:
            if not self.api.ReleaseMutex(self.handle):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            self.close()


def read_descriptor(root, parts):
    import stat
    base = Path(root).absolute()
    if base.resolve(strict=True) != base:
        raise OSError('Unexpected Windows package root')
    target = base
    for name in parts:
        if name in ('', '.', '..') or any(c in name for c in '/\\:') or name.endswith(('.', ' ')):
            raise OSError('Invalid package path')
        target = target / name
        info = target.lstat()
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise OSError('Linked Windows package member')
    if not stat.S_ISREG(info.st_mode) or target.resolve(strict=True) != target:
        raise OSError('Invalid package member')
    fd = os.open(str(target), os.O_RDONLY | os.O_BINARY)
    try:
        if not os.path.samestat(info, os.fstat(fd)):
            raise OSError('Package member replaced while opening')
        return fd
    except BaseException:
        os.close(fd)
        raise


def _source_bytes(addons_root, relative, limit=4*1024*1024):
    parts = _relative(relative).split('/')
    try:
        with os.fdopen(read_descriptor(addons_root, parts), 'rb') as stream:
            before = os.fstat(stream.fileno())
            if before.st_size > limit:
                raise ContractRejected('Windows source exceeds its read limit.')
            raw = stream.read(limit + 1)
            after = os.fstat(stream.fileno())
            stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
            if len(raw) != before.st_size or stamp(before) != stamp(after):
                raise ContractRejected('Windows source changed while loading.')
            return raw
    except OSError as error:
        raise ContractRejected('The Windows module cannot be read safely.') from error


def write_through(source, target):
    # Replacements are same-directory. Never fall back to copy + delete.
    move = ctypes.WinDLL('kernel32', use_last_error=True).MoveFileExW
    move.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint)
    move.restype = ctypes.c_int
    if not move(str(source), str(target), 0x1 | 0x8):
        raise ctypes.WinError(ctypes.get_last_error())


def installed_identity(command_center_root, expected_package_version):
    if (os.name != 'nt' or Path(command_center_root).absolute() != Path(__file__).parent or
            expected_package_version != '0.3.5.91' or not re.fullmatch('[a-f0-9]{64}', WINDOWS_DIGEST)):
        raise ContractRejected('Incorrect Windows module root, version or generation.')
    raw = _source_bytes(Path(__file__).parent.parent, CC+'/INFINITY-WINDOWS-MODULES.v1', 128*1024)
    if hashlib.sha256(raw).hexdigest() != WINDOWS_DIGEST:
        raise ContractRejected('Windows module manifest changed.')
    return Identity(expected_package_version, PROTOCOL_API, WINDOWS_DIGEST)


'''

# Only the digest field that binds back to this manifest is normalized. It
# MUST equal the live digest before normalization. All executed bytes are bound.
ENTRY_VERIFY = '''        checked = raw
        if relative in self.entries:
            marker = ("_infinity_digest = '" + WINDOWS_DIGEST + "'").encode("ascii")
            if raw.count(marker) != 1:
                raise ContractRejected('Mismatched Windows entry generation.')
            checked = raw.replace(marker, marker.replace(WINDOWS_DIGEST.encode('ascii'), b'0'*64))
        if hashlib.sha256(checked).hexdigest() != self.files[relative]:'''


def digest(data):
    return hashlib.sha256(data).hexdigest()


def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected 545 source at ' + old[:65])
    return text.replace(old, new)


def section(text, start, stop, new):
    i = text.index(start)
    return text[:i] + new + text[text.index(stop, i):]


def windows_loader(original):
    code = section(original, '"""Infinity', 'from __future__', '"""Windows source-only module loader."""\n')
    code = section(code, '_native_library = None', 'class ContractRejected', '')
    code = section(code, 'def _native():', 'class Identity:', '')
    code = section(code, 'def installed_identity(', 'def _relative(', '')
    code = section(code, 'def _source_bytes(', 'class Contract:', WIN_IO)
    code = code.replace('INFINITY-MODULES', 'INFINITY-WINDOWS-MODULES')
    code = change(code, '        if hashlib.sha256(raw).hexdigest() != self.files[relative]:', ENTRY_VERIFY)
    code = section(code, '        path = os.path.abspath(origin)', '    def source(self, relative):',
                   '''        try:
            relative = Path(origin).absolute().relative_to(self.root).as_posix()
        except ValueError:
            return None
        return relative if relative.split('/', 1)[0].lower() in ADDONS else None

''')
    return code.replace('signed module', 'Windows module').replace('Signed module', 'Windows module').replace(
        'Native-authenticated module', 'Windows module')


def port_scripts(cc):
    def edit(name, transform):
        path = cc / name
        path.write_bytes(transform(path.read_text(encoding='utf-8')).encode('utf-8'))

    # The Android engine owner and checkpoint API never exist on Windows.
    # Keep the existing non-participant path with serialized, atomic JSON writes.
    edit('persistence_participant.py', lambda s: change(s, 'import fcntl\n', ''))
    edit('persistence_participant.py', lambda s: section(s, '    def _os_gate(self):', '    @contextmanager\n    def transaction',
        '''    def _os_gate(self):
        raise PersistenceError("Android engine owner unavailable on Windows")

'''))
    edit('checkpoint_runtime.py', lambda s: section(s, 'def store_for(profile):', 'def serialized_profile(',
        '''def store_for(profile):
    if (Path(profile) / ".android-checkpoint" / "engine.json").exists():
        raise PersistenceError("Android checkpoint data cannot be used on Windows")
    return None  # No native checkpoint owner or receipt on Windows.


@contextmanager
def write_scope(profile, session=None):
    from module_contract import WindowsMutex, require_current
    if session is not None:
        raise PersistenceError("Android checkpoint sessions cannot authorize Windows writes")
    with WindowsMutex("ProfileWriter"):
        require_current()
        store_for(profile)
        yield


'''))

    def common(s):
        s = change(s, 'import checkpoint_runtime', 'import checkpoint_runtime\nfrom module_contract import read_descriptor, write_through')
        s = section(s, '        directory_flags = os.O_RDONLY', '        descriptors.append(descriptor)',
                    '        descriptor = read_descriptor(root, parts)\n')
        s = section(s, '        os.replace(name, target)', '    finally:\n        if os.path.exists(name):',
                    '        write_through(name, target)\n')
        return change(s, 'os.replace(name, str(path))', 'write_through(name, path)')

    edit('common.py', common)
    edit('service.py', lambda s: section(s, '        directory = os.open(str(root)', '        descriptors.append(descriptor)',
        "        from module_contract import read_descriptor\n        descriptor = read_descriptor(root, ('Infinity-Protected-Manifest.json',))\n"))

    def rails(s):
        s = section(s, 'def sync_dir(path):', 'def atomic_bytes(', 'from module_contract import write_through\n\n\n')
        s = change(s, 'os.replace(temporary, str(path))\n        sync_dir(path.parent)', 'write_through(temporary, path)')
        s = change(s, 'import fcntl', 'import msvcrt\n    import errno')
        s = change(s, 'fcntl.flock(lockfile.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)',
                   'lockfile.seek(0)\n                msvcrt.locking(lockfile.fileno(), msvcrt.LK_NBLCK, 1)')
        s = change(s, 'except BlockingIOError:', 'except OSError as error:\n                if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):\n                    raise')
        return change(s, 'fcntl.flock(lockfile.fileno(), fcntl.LOCK_UN)', 'lockfile.seek(0)\n            msvcrt.locking(lockfile.fileno(), msvcrt.LK_UNLCK, 1)')

    edit('infinity_modules/rails/store.py', rails)
    # Kodi 21.3 for Windows embeds Python 3.8. These must be strict descendants.
    for name in ('experience.py', 'infinity_modules/watchedbridge/provider_contracts.py',
                 'saved_navigation.py', 'saved_playback.py', 'infinity_search.py'):
        edit(name, lambda s: s.replace('not path.is_relative_to(root)', 'root not in path.parents')
             .replace('not p.resolve().is_relative_to(root.resolve())', 'root.resolve() not in p.resolve().parents')
             .replace('not path.resolve().is_relative_to(root)', 'root not in path.resolve().parents'))

    def search(s):
        # Preserve the public routes, provider verification, cancellation
        # type and shared_history implementation from the packaged owner.
        fragment = Path(__file__).with_name('windows_search.py').read_text(encoding='utf-8')
        s = section(s, '"""On-demand Infinity Search', 'from __future__', '')
        s = section(s, 'class _VisibleCancellation:', 'def search_all(', fragment + '\n\n')
        s = section(s, 'def _search_modal_admission():\n    """Atomic', 'def open_search(', '')
        return section(s, "def _open_search(media='movie'):", 'def shared_history(', '')

    edit('infinity_search.py', search)

    # Preserve local playback routes across restarts and before subsequent
    # library identity checks. Do not treat Windows device or URI syntax as
    # a durable local file. Network sources retain the original SMB/NFS rules.
    drive_route = r'''    if re.match(r'^[A-Za-z]:[\\/](?![\\/])', route):
        from pathlib import PureWindowsPath
        parts = PureWindowsPath(route).parts[1:]
        if parts and all(part not in ('.', '..') and not part.endswith(('.', ' ')) and
                         not PureWindowsPath(part).is_reserved() and
                         not any(ord(c) < 32 or c in ':*?"<>|' for c in part)
                         for part in parts):
            return route
        return ''
'''
    anchor = "    if parsed.scheme in ('file', 'smb', 'nfs', 'special'):"
    edit('experience.py', lambda s: change(s, anchor, drive_route + anchor))

    continuity = cc.parent / 'skin.infinity.diggz/resources/lib/infinity_continuity.py'
    data = change(continuity.read_text(encoding='utf-8'), 'import fcntl', 'import msvcrt')
    data = change(data, 'fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)',
                  'lock.seek(0)\n            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)')
    continuity.write_bytes(data.encode('utf-8'))


def adapt(engine: Path):
    addons = engine / 'addons'
    cc = addons / CC
    original = (cc / 'INFINITY-MODULES.v1').read_bytes()
    if digest(original) != SOURCE:
        raise ValueError('Expected the exact 2103545 module inventory')
    rows = original.decode('ascii').splitlines()
    entries = {line.split('\t')[2] for line in rows if line.startswith('entry\t')}
    files = {line.split('\t')[2]: line.split('\t')[1] for line in rows if line.startswith('file\t')}
    if len(entries) != 11 or not entries.issubset(files):
        raise ValueError('Unexpected 545 entry point inventory')
    for name, source_hash in files.items():
        path = addons / name
        if (name.split('/')[0] not in OWNERS or 'cobra' in name.lower() or
                '..' in Path(name).parts or digest(path.read_bytes()) != source_hash):
            raise ValueError('Unexpected module source ' + name)
    for owner in OWNERS:
        for path in (addons / owner).rglob('*.py'):
            if path.relative_to(addons).as_posix() not in files:
                raise ValueError('Unlisted module ' + str(path))

    for owner, old in (('script.infinity.rails', 'android linux osx'), ('script.infinity.uirepair', 'android linux')):
        path = addons / owner / 'addon.xml'
        path.write_bytes(change(path.read_text(encoding='utf-8'), '<platform>' + old + '</platform>',
                                '<platform>windows-x86_64</platform>').encode('utf-8'))
    port_scripts(cc)
    loader = cc / 'module_contract.py'
    loader.write_bytes(windows_loader(loader.read_text(encoding='utf-8')).encode('utf-8'))
    loader_sha = digest(loader.read_bytes())
    bootstrap = BOOTSTRAP.replace('@LOADER@', loader_sha).replace('@MANIFEST@', MARK)
    for relative in entries:
        path = addons / relative
        data = path.read_text(encoding='utf-8')
        start = data.index('# INFINITY_AUTHENTICATED_MODULE_BOOTSTRAP_V1')
        end = data.index('# END_INFINITY_AUTHENTICATED_MODULE_BOOTSTRAP_V1') + len('# END_INFINITY_AUTHENTICATED_MODULE_BOOTSTRAP_V1')
        path.write_bytes((data[:start] + bootstrap + data[end:]).encode('utf-8'))

    result = ['INFINITY-WINDOWS-MODULES/1', rows[1], rows[2], 'capability\tfirst-party-modules-v1']
    for name in sorted(files):
        result.append('file\t' + digest((addons / name).read_bytes()) + '\t' + name)
    result.extend(line for line in rows if line.startswith('entry\t'))
    manifest = ('\n'.join(result) + '\n').encode('ascii')
    (cc / MANIFEST).write_bytes(manifest)
    identity = digest(manifest)
    for relative in entries:
        path = addons / relative
        data = change(path.read_text(encoding='utf-8'), "_infinity_digest = '" + MARK + "'",
                      "_infinity_digest = '" + identity + "'")
        path.write_bytes(data.encode('utf-8'))

    # Static compilation and integrity only. Do not import the application.
    verify(engine, identity)
    return identity


def verify(engine: Path, identity: str):
    addons = engine / 'addons'
    body = (addons / CC / MANIFEST).read_bytes()
    if digest(body) != identity:
        raise ValueError('Windows manifest changed')
    rows = body.decode('ascii').splitlines()
    entries = {line.split('\t')[2] for line in rows if line.startswith('entry\t')}
    loader_sha = digest((addons / CC / 'module_contract.py').read_bytes())
    for line in rows:
        if not line.startswith('file\t'):
            continue
        _, expected, name = line.split('\t')
        raw = (addons / name).read_bytes()
        if name.endswith('.py'):
            text = raw.decode('utf-8')
            ast.parse(text, filename=name, feature_version=(3, 8))
            compile(text, name, 'exec', dont_inherit=True)
            for token in ('KODI_ANDROID_LIBS', 'InfinityCommandCenterIdentityV1', '.is_relative_to(', 'import fcntl'):
                if token in text:
                    raise ValueError('Unsupported Windows dependency in ' + name + ': ' + token)
        if name in entries:
            if loader_sha not in text:
                raise ValueError('Loader digest missing in ' + name)
            raw = change(text, "_infinity_digest = '" + identity + "'", "_infinity_digest = '" + MARK + "'").encode('utf-8')
        if digest(raw) != expected:
            raise ValueError('Windows module integrity failure ' + name)
