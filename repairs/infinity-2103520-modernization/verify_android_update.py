"""Android 17 package upgrade and focused startup checks on a disposable emulator."""
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'repairs/infinity-2103518-empty-shell-20261119'))
import verify_android_startup as startup
from verify_android import PACKAGE, PROCESS, PROFILE, adb, observe, launch_and_verify, package_record
from verify_android_mutex_qa import fetch
import common_release as release

require = release.require
OUTPUT = Path('quick520-android')
REPORT = OUTPUT / 'INSTALL-OVER.json'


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
    sentinel = fixture / 'userdata/infinity-quick520-sentinel'
    sentinel.write_text('preserved Android 17 QA marker\n')
    require('Success' in adb('install', baseline), '520 installation failed')
    before = package_record()
    require(before['versionCode'] == '2103520' and int(before['uid']) >= 10000, 'Wrong baseline identity')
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


def check_boot(manifest, report):
    boot = launch_and_verify(manifest, with_trace=True)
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
    for addon in [startup.DRIVER, *startup.WORKERS[0]]:
        if not addon_info(addon)['enabled']:
            require(startup.rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': True}) == 'OK',
                    'Synthetic worker registration failed')
    require(startup.rpc('Addons.ExecuteAddon', {'addonid': startup.DRIVER, 'wait': False}) == 'OK',
            'Worker driver failed')
    deadline = time.monotonic() + 50
    while True:
        require(observe('shell', 'pidof', PROCESS) == pid, 'Engine exited')
        events, markers = startup.records(pid)
        workers = startup.analyze(events, markers)
        complete = all(r.get('complete') and 'end' in r['timing'] for r in workers.values())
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
    baseline = fetch(request['baseline'], 'quick520-install')
    qa = fetch(request['QA'], 'quick520-upgrade')
    recovery = fetch(request['Recovery'], 'quick520-recovery')
    before, sentinel, manifest = seed(baseline)
    report = dict(status='INCOMPLETE', android_api=37, baseline=before, owner_profile_used=False,
                  shutdown='NOT_SELECTED', physical_acceptance=False)
    report['candidate'] = upgrade(qa, request['QA']['versionCode'], before, sentinel)
    release.save(REPORT, report)
    check_boot(manifest, report)
    adb('root')
    adb('wait-for-device')
    report['recovery'] = upgrade(recovery, request['Recovery']['versionCode'], before, sentinel)
    report.update(status='PASS_INSTALL_OVER_STARTUP_AND_FORWARD_RECOVERY', profiles_preserved=True)
    release.save(REPORT, report)


if __name__ == '__main__':
    run()
