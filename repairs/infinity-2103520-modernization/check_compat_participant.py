"""Offline check of the signed 520 compat service. No app or shutdown coordinator."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from diggz.skin import APK_SHA
from native.stage import MAP

ID = 'service.infinity.compat'
PREFIX = 'assets/addons/' + ID + '/'


def service_sources(apk, root, manifest):
    assert hashlib.sha256(apk.read_bytes()).hexdigest() == APK_SHA
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == MAP
    path = 'xbmc/platform/android/activity/InfinityScriptCheckpointContracts.cpp'
    source = (root / path).read_bytes()
    assert hashlib.sha256(source).hexdigest() == json.loads(manifest.read_bytes())[path]
    contract = source.decode().split('{"service.infinity.compat/service.py", "service.infinity.compat", "compat", {', 1)[1].split('}},', 1)[0]
    pins = dict(re.findall(r'\{"service\.infinity\.compat/(\w+\.py)", "([a-f0-9]{64})"\}', contract))
    assert set(pins) == {'service.py', 'compat_runtime.py', 'checkpoint_runtime.py'}
    with ZipFile(apk) as z:
        xml = ET.fromstring(z.read(PREFIX + 'addon.xml'))
        assert xml.get('id') == ID and xml.get('version') == '0.7.2'
        assert xml.find("extension[@point='xbmc.service']").get('library') == 'service.py'
        scripts = {name: z.read(PREFIX + name) for name in pins}
    assert all(hashlib.sha256(buf).hexdigest() == pins[name] for name, buf in scripts.items())
    return scripts


class FenceReached(Exception):
    pass


def check(files, root, scenario):
    profile, control = root / 'compat', root / 'control'
    control.mkdir()
    base = dict(schema=1, pid=os.getpid(), owner='test_owner_520_0001')
    session = 'test_session_520_0001'
    active = control / 'compat-active.json'
    response = control / 'compat-response.json'
    marker = profile / 'startup-marker.json'
    history = profile / 'startup-history.json'
    request = control / 'request.json'
    engine = control / 'engine.json'
    loops = 0

    def publish(file, **payload):
        file.write_text(json.dumps(payload))

    def check_ident(receipt):
        for key, value in base.items():
            assert type(receipt[key]) is type(value) and receipt[key] == value
        assert receipt['participant'] == 'infinity-compat' and receipt['addon_version'] == '0.7.2'
        assert receipt['participant_api'] == 1 and receipt['global_safe_to_terminate'] is False

    def wait(seconds):
        nonlocal loops
        loops += 1
        assert seconds == 1 and marker.exists() and history.exists() and not response.exists()
        assert loops <= 3, 'service failed to reach its writer fence'
        if loops == 1:
            assert not active.exists(), 'wrong PID registered'
            publish(engine, **base, native_api=1)
            if scenario == 'early':
                publish(request, **base, session=session, phase='PREPARE')
        elif loops == 2:
            receipt = json.loads(active.read_bytes())
            check_ident(receipt)
            assert receipt['status'] == 'ACTIVE'
            if scenario == 'changed-owner':
                publish(engine, **dict(base, owner='test_owner_520_0002'), native_api=1)
            else:
                publish(request, **dict(base, pid=base['pid'] + 1), session=session, phase='PREPARE')
        else:
            if scenario == 'write-error':
                try:
                    with sys.modules['checkpoint_runtime'].critical_write(history):
                        raise OSError('planned critical write error')
                except OSError:
                    pass
            publish(request, **base, session=session, phase='PREPARE')
        return False

    def park(ms):
        assert ms == 250
        raise FenceReached()

    def translate(value):
        if value == 'special://profile/addon_data/script.infinity.commandcenter/.android-checkpoint':
            return str(control)
        assert Path(value).is_relative_to(root)
        return value

    def addon(name=ID):
        folder = root / name
        return SimpleNamespace(getSetting=lambda _: '',
                               getAddonInfo=lambda k: str({'path': folder, 'profile': profile}[k]))

    publish(engine, **dict(base, pid=base['pid'] + 1), native_api=1)
    mocks = {
        'xbmc': SimpleNamespace(LOGINFO=1, LOGWARNING=2, log=lambda *_: None,
                                getInfoLabel=lambda _: '', getSkinDir=lambda: 'skin.infinity.diggz',
                                sleep=park, Monitor=lambda: SimpleNamespace(
                                    abortRequested=lambda: False, waitForAbort=wait)),
        'xbmcgui': SimpleNamespace(Window=lambda _: SimpleNamespace(setProperty=lambda *_: None)),
        'xbmcaddon': SimpleNamespace(Addon=addon),
        'xbmcvfs': SimpleNamespace(translatePath=translate),
    }
    with patch.dict(sys.modules, mocks):
        for name in ('checkpoint_runtime', 'compat_runtime', 'service'):
            module = ModuleType(name)
            sys.modules[name] = module
            exec(compile(files[name + '.py'], PREFIX + name + '.py', 'exec'), vars(module))
        try:
            module.main()
        except FenceReached:
            pass
        else:
            raise AssertionError('participant returned without holding the writer fence')
        assert loops == {'changed-owner': 2, 'early': 1}.get(scenario, 3)
        receipt = json.loads(active.read_bytes())
        check_ident(receipt)
        assert receipt['status'] == 'ACTIVE'
        if scenario == 'changed-owner':
            assert marker.exists() and not response.exists()
            return
        receipt = json.loads(response.read_bytes())
        check_ident(receipt)
        assert receipt['session'] == session and receipt['guard_frozen'] is True
        if scenario == 'write-error':
            assert receipt['status'] == 'CHECKPOINT_FAILED' and marker.exists()
            assert 'prior critical compatibility write failed' in receipt['error']
        else:
            assert receipt['status'] == 'PARTICIPANT_COMPLETE' and not marker.exists()
            assert receipt['operations'] == [
                {'name': 'critical_files', 'ok': True}, {'name': 'clean_marker', 'ok': True}]
            assert json.loads(history.read_bytes())['unclean_starts'] == []


if __name__ == '__main__':
    if not __debug__:
        raise ValueError('Assertions required')
    scripts = service_sources(*map(Path, sys.argv[1:]))
    for case in ('normal', 'early', 'changed-owner', 'write-error'):
        with TemporaryDirectory() as scratch:
            check(scripts, Path(scratch), case)
        print('compat host only', case, 'PASS')
