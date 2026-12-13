"""Android 17 package upgrade and focused startup checks on a disposable emulator."""
import os
import re
from xml.etree import ElementTree
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'repairs/infinity-2103518-empty-shell-20261119'))
import verify_android_startup as startup
import verify_android
from verify_android import PACKAGE, PROCESS, PROFILE, adb, observe, launch_and_verify, package_record
from verify_android_mutex_qa import fetch
import common_release as release

require = release.require
OUTPUT = Path('startup521-android')
REPORT = OUTPUT / 'INSTALL-OVER.json'
OVERLAP = 'script.infinityqastartup.overlap'


def check_context():
    path = HERE / 'ANDROID-REQUEST.json'
    request = release.load(path)
    require(os.environ.get('GITHUB_ACTIONS') == 'true' and
            os.environ.get('GITHUB_REPOSITORY') == release.REPO and
            os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch' and
            os.environ.get('GITHUB_REF') == 'refs/heads/work/infinity-2103520-modernization' and
            os.environ['SELECTED_AUTHORIZATION'] == release.sha(path), 'Wrong verification request')
    for member, digest in request['sources'].items():
        require(release.sha(ROOT / member) == digest, 'Unverified feature test dependency')
    require(adb('shell', 'getprop', 'ro.kernel.qemu').strip() == '1' and
            adb('shell', 'getprop', 'ro.build.version.sdk').strip() == '37' and
            'arm64-v8a' in adb('shell', 'getprop', 'ro.product.cpu.abilist') and
            'versionCode=' not in observe('shell', 'dumpsys', 'package', PACKAGE),
            'A fresh Android 17 emulator with ARM64 support is required')
    return request


def seed(baseline):
    startup.WORKERS = [['script.infinityqastartup.w0.s0', 'script.infinityqastartup.w0.s1']]
    fixture, manifest = startup.build_fixture(OUTPUT, baseline)
    startup.stage_addon(fixture / 'addons', OVERLAP, (HERE / 'android_overlap.py').read_text())
    sentinel = fixture / 'userdata/infinity-startup521-sentinel'
    sentinel.write_text('preserved Android 17 QA marker\n')
    require('Success' in adb('install', baseline), '521 installation failed')
    before = package_record()
    require(before['versionCode'] == '2103521' and int(before['uid']) >= 10000, 'Wrong baseline identity')
    adb('shell', 'input', 'keyevent', '82')
    adb('shell', 'appops', 'set', PACKAGE, 'MANAGE_EXTERNAL_STORAGE', 'allow')
    observe('shell', 'pm', 'grant', PACKAGE, 'android.permission.POST_NOTIFICATIONS')
    adb('root')
    adb('wait-for-device')
    require(adb('shell', 'id', '-u').strip() == '0' and adb('shell', 'getenforce').strip() == 'Enforcing',
            'Emulator fixture requires enforcing SELinux')
    adb('shell', 'mkdir', '-p', PROFILE)
    adb('push', str(fixture) + '/.', PROFILE + '/')
    backing = f'/data/media/0/Android/data/{PACKAGE}/files/.kodi'
    uid = before['uid']
    adb('shell', 'chown', '-R', f'{uid}:{uid}', backing)
    adb('shell', 'restorecon', '-RF', backing)
    return before, sentinel, manifest


def upgrade(path, version, before, sentinel):
    require('Success' in adb('install', '-r', path), 'Update rejected')
    after = package_record()
    require(after['versionCode'] == str(version) and
            all(after[key] == before[key] for key in ('uid', 'dataDir', 'firstInstallTime')) and
            adb('shell', 'cat', PROFILE + '/userdata/' + sentinel.name) == sentinel.read_text(),
            'Package identity or profile marker changed')
    return after


def addon_info(addon):
    return startup.rpc('Addons.GetAddonDetails',
                       {'addonid': addon, 'properties': ['enabled', 'version']})['addon']


def check_overlap(pid, report):
    # Exercise the actual ordinary Kodi stop and the import wait in the signed
    # binary. Observe the two children separately before dispatching new work.
    require(startup.rpc('Addons.ExecuteAddon', {'addonid': OVERLAP, 'wait': False}) == 'OK',
            'Overlap script dispatch failed')
    deadline = time.monotonic() + 30
    pattern = re.compile(r'INFINITY_STARTUP_OVERLAP_([A-Z]+) (\d+) (\d+)$')
    while True:
        require(observe('shell', 'pidof', PROCESS) == pid, 'Engine exited during cancellation')
        lines = adb('logcat', '-d', '-v', 'raw', '--pid=' + pid, '-s', 'Kodi:I').splitlines()
        found = [m.groups() for line in lines if (m := pattern.search(line))]
        rows = {name: dict(tid=int(tid), ns=int(ns)) for name,tid,ns in found}
        if {'RELEASED','CANCELLED'} <= rows.keys() or 'ENTERED' in rows or time.monotonic() >= deadline:
            break
        time.sleep(1)
    events, _ = startup.records(pid)
    created = [r for r in events if r['stage'] == 'interpreter.create' and r['addon'] == OVERLAP]
    trace = [r for r in events if created and r['invoker'] == created[0]['invoker']]
    report['cancellation'] = dict(children=rows, lifecycle=trace)
    release.save(REPORT, report)
    require(len(found) == 4 and set(rows) == {'REQUESTED','WAITING','CANCELLED','RELEASED'} and
            rows['WAITING']['tid'] == rows['CANCELLED']['tid'] != rows['RELEASED']['tid'] and
            rows['REQUESTED']['ns'] < rows['WAITING']['ns'] <= rows['CANCELLED']['ns'] - 5_000_000_000
            and len(created) == 1 and any(r['stage'] == 'bytecode.returned' for r in trace),
            'Controlled child cancellation not established')


def check_boot(manifest, report):
    # The original probe polls pidof and the chooser, without reporting
    # whether the foreground Activity ever received a selection.
    adb('shell', 'svc', 'power', 'stayon', 'true')
    adb('shell', 'input', 'keyevent', 'KEYCODE_WAKEUP')
    adb('shell', 'wm', 'dismiss-keyguard')
    original = verify_android.choose_infinity
    attempts = report['chooser'] = []

    def observe_choice():
        focus = observe('shell', 'dumpsys', 'window', 'windows')
        active = re.search(r'mCurrentFocus=.{0,90}? ([a-zA-Z0-9.$_]+/[a-zA-Z0-9.$_]+)', focus)
        clicked = original()
        row = dict(focus=active.group(1) if active else 'unknown', selected=clicked)
        attempts.append(row)
        try:
            tree = ElementTree.fromstring(observe('shell', 'cat', '/sdcard/infinity514-emulator-chooser.xml'))
            row['windows'] = sorted({node.get('package', '') for node in tree.iter('node')})[:6]
            row['choices'] = sorted({node.get('text', '') for node in tree.iter('node')
                                     if node.get('package') == PACKAGE and node.get('text')})[:12]
        except ElementTree.ParseError:
            row['ui_dump_unavailable'] = True
        release.save(REPORT, report)
        return clicked

    verify_android.choose_infinity = observe_choice
    try:
        boot = launch_and_verify(manifest, with_trace=True)
    finally:
        verify_android.choose_infinity = original
    report['startup'] = boot
    release.save(REPORT, report)
    require(boot['complete'], 'Command Center startup incomplete')
    pid = str(boot['engine_pid'])
    adb('unroot')
    adb('wait-for-device')
    require(adb('shell', 'id', '-u').strip() == '2000' and
            observe('shell', 'pidof', PROCESS) == pid, 'Engine PID changed')
    adb('forward', 'tcp:19090', 'tcp:9090')
    startup.until(lambda: startup.rpc('JSONRPC.Ping') == 'pong', 'Kodi readiness', 80)
    items = {}
    for addon in ('service.infinity.compat', 'script.kodihealthcenter', 'plugin.infinity.latestreleases'):
        info = addon_info(addon)
        items[addon] = {name: info[name] for name in ('enabled', 'version')}
    report['registrations'] = items
    release.save(REPORT, report)
    require(items['service.infinity.compat'] == dict(enabled=True, version='0.7.2') and
            items['script.kodihealthcenter'] == dict(enabled=True, version='2.5.28'),
            'Bundled services unavailable')
    # The clean signed package has no Umbrella installation. Its required
    # dependency must stay enforced even when the add-on is discoverable.
    require(items['plugin.infinity.latestreleases'] == dict(enabled=False, version='0.1.1'),
            'Feed unexpectedly enabled without its required dependency')
    for addon in [OVERLAP, startup.DRIVER, *startup.WORKERS[0]]:
        if not addon_info(addon)['enabled']:
            require(startup.rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': True}) == 'OK',
                    'Synthetic worker registration failed')
    check_overlap(pid, report)
    require(startup.rpc('Addons.ExecuteAddon', {'addonid': startup.DRIVER, 'wait': False}) == 'OK',
            'Worker driver failed')
    deadline = time.monotonic() + 50
    while True:
        require(observe('shell', 'pidof', PROCESS) == pid, 'Engine exited')
        events, markers = startup.records(pid)
        workers = startup.analyze(events, markers)
        complete = len(workers) == 2 and all(r.get('complete') and 'end' in r['timing'] for r in workers.values())
        if complete or time.monotonic() >= deadline:
            break
        time.sleep(2)
    log = adb('logcat', '-d', '-v', 'raw', '--pid=' + pid, '-s', 'InfinityPersistenceMutex:I')
    report.update(completed_workers=workers, trace_overflow=any(e['stage'] == 'trace.overflow' for e in events),
                  lost_samples='phase=loss ' in log, observer_started='phase=observer_start' in log.splitlines() and 'phase=observer_start_failed' not in log)
    release.save(REPORT, report)
    require(complete and not report['trace_overflow'] and not report['lost_samples'] and
            report['observer_started'], 'Startup execution or observer evidence incomplete')


def run():
    request = check_context()
    OUTPUT.mkdir()
    baseline = fetch(request['baseline'], 'startup521-install')
    qa = fetch(request['QA'], 'startup521-upgrade')
    recovery = fetch(request['Recovery'], 'startup521-recovery')
    before, sentinel, manifest = seed(baseline)
    report = dict(status='INCOMPLETE', android_api=37, baseline=before, owner_profile_used=False,
                  shutdown='NOT_SELECTED', physical_acceptance=False)
    report['candidate'] = upgrade(qa, request['QA']['versionCode'], before, sentinel)
    release.save(REPORT, report)
    try:
        check_boot(manifest, report)
    except Exception:
        # Diagnostic scope is confined to this unpopulated emulator.
        lines = observe('logcat', '-d', '-v', 'brief', '-s', 'AndroidRuntime:E', 'DEBUG:E',
                        'libc:F', 'linker:E', 'ActivityManager:I', 'ActivityTaskManager:I').splitlines()
        report['launch_diagnostics'] = [line[:240] for line in lines
                                        if PACKAGE in line or 'Fatal signal' in line or
                                        'libkodi.so' in line or 'FATAL EXCEPTION' in line or
                                        'UnsatisfiedLinkError' in line or 'Abort message:' in line][-40:]
        release.save(REPORT, report)
        raise
    finally:
        adb('root')
        adb('wait-for-device')
        report['recovery'] = upgrade(recovery, request['Recovery']['versionCode'], before, sentinel)
        release.save(REPORT, report)
    report.update(status='PASS_INSTALL_OVER_STARTUP_AND_FORWARD_RECOVERY', profiles_preserved=True)
    release.save(REPORT, report)


if __name__ == '__main__':
    run()
