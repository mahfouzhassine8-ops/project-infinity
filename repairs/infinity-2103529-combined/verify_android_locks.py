"""Android 17 package upgrade and focused startup checks on a disposable emulator."""
import os
from zipfile import ZipFile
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
OUTPUT = Path('combined529-android')
ADDON = 'script.infinityqa.locks'
DIRECTORY = PROFILE + '/userdata/addon_data/' + ADDON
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


def build_fixture(out, apk):
    profile = out / "fixture"
    addons = profile / "addons"
    addons.mkdir(parents=True)
    with ZipFile(apk) as archive:
        raw_manifest = archive.read("assets/addons/" + startup.MANIFEST)
        rows = raw_manifest.decode("ascii").splitlines()
        release.require(rows[:3] == ["INFINITY-MODULES/1", "package\t0.3.5.89", "protocol\t1"],
                        "Exact signed 2103529 module generation required")
        for _, digest, member in (line.split("\t") for line in rows if line.startswith("file\t")):
            name = Path(member)
            release.require(not name.is_absolute() and ".." not in name.parts and len(name.parts) >= 2,
                            "Invalid signed fixture path")
            raw = archive.read("assets/addons/" + member)
            release.require(release.digest(raw) == digest, "Signed module source hash differs")
            target = addons / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        for member in (startup.MANIFEST, startup.MANIFEST + ".sig"):
            (addons / member).write_bytes(archive.read("assets/addons/" + member))
    user = profile / "userdata"
    user.mkdir()
    (user / "guisettings.xml").write_text(
        '<settings version="2"><setting id="lookandfeel.skin">skin.infinity.diggz</setting>'
        '<setting id="general.addonupdates">2</setting><setting id="services.esenabled">true</setting>'
        '<setting id="services.esallinterfaces">false</setting></settings>')
    if os.environ.get('LOCK_CASE'):
        (user / 'addon_data' / ADDON).mkdir(parents=True)
        body = (HERE / 'lock_fixture.py.in').read_text()
        nested = os.environ['LOCK_CASE'] == 'nested'
        startup.stage_addon(addons, ADDON, body.replace('@PATH@', repr(DIRECTORY)).replace(
            '@DUPLICATE@', repr(os.environ['LOCK_CASE'] == 'duplicate')).replace('@NESTED@', repr(nested)))
        if nested:
            (addons / ADDON / 'nested.py').write_bytes((HERE / 'nested.py.in').read_bytes())
    return profile


def seed(baseline):
    fixture = build_fixture(OUTPUT, baseline)
    sentinel = fixture / 'userdata/infinity-combined529-sentinel'
    sentinel.write_text('preserved Android 17 QA marker\n')
    require('Success' in adb('install', baseline), '529 installation failed')
    before = package_record()
    require(before['versionCode'] == '2103529' and int(before['uid']) >= 10000, 'Wrong baseline identity')
    adb('shell', 'input', 'keyevent', '82')
    adb('shell', 'appops', 'set', PACKAGE, 'MANAGE_EXTERNAL_STORAGE', 'allow')
    observe('shell', 'pm', 'grant', PACKAGE, 'android.permission.POST_NOTIFICATIONS')
    # adbd may tear down its transport before the root command returns.
    # Reconnect and require the actual identity on the emulator.
    observe('root')
    adb('wait-for-device')
    startup.until(lambda: observe('shell', 'id', '-u') == '0', 'rooted emulator transport', 20)
    require(adb('shell', 'id', '-u').strip() == '0' and adb('shell', 'getenforce').strip() == 'Enforcing',
            'Emulator fixture requires enforcing SELinux')
    adb('shell', 'mkdir', '-p', PROFILE)
    adb('push', str(fixture) + '/.', PROFILE + '/')
    backing = f'/data/media/0/Android/data/{PACKAGE}/files/.kodi'
    uid = before['uid']
    adb('shell', 'chown', '-R', f'{uid}:{uid}', backing)
    adb('shell', 'restorecon', '-RF', backing)
    return before, sentinel


def upgrade(path, version, before, sentinel):
    require('Success' in adb('install', '-r', path), 'Update rejected')
    after = package_record()
    require(after['versionCode'] == str(version) and
            all(after[key] == before[key] for key in ('uid', 'dataDir', 'firstInstallTime')) and
            adb('shell', 'cat', PROFILE + '/userdata/' + sentinel.name) == sentinel.read_text(),
            'Package identity or profile marker changed')
    return after


def boot(qa, report):
    for action in (('svc', 'power', 'stayon', 'true'), ('input', 'keyevent', 'KEYCODE_WAKEUP'),
                   ('wm', 'dismiss-keyguard')):
        adb('shell', *action)
    if os.environ.get('LOCK_CASE'):
        # Keep the original Command Center trace requirement on the disposable
        # emulator. Its log ring can rotate during ARM translation and startup.
        observe('logcat', '-b', 'main', '-G', '16M')
        report['log_buffer'] = observe('logcat', '-b', 'main', '-g')[:220]
    with ZipFile(qa) as apk:
        payload = apk.read('assets/addons/' + startup.MANIFEST)
        require(payload.splitlines()[1] == b'package\t0.3.5.89', 'Wrong module version')
        status = launch_and_verify(release.digest(payload), with_trace=True)
        report['boot'] = status
        release.save(REPORT, report)
        require(status['complete'], '529 profile did not activate the signed QA module set')
        members = ['plugin.py', 'infinity_search.py', 'NAVIGATION-CONTRACTS.json', 'addon.xml']
        for file in members:
            name = 'addons/script.infinity.commandcenter/' + file
            actual = adb('shell', 'sha256sum', PROFILE + '/' + name).split()[0]
            require(actual == release.digest(apk.read('assets/' + name)), 'Installed mismatch ' + file)
        report['active_module_files'] = members
        return status['engine_pid']


def candidate(request, report):
    OUTPUT.mkdir()
    baseline = fetch(request['baseline'], 'combined529-install')
    qa = fetch(request['QA'], 'combined529-qa')
    before, sentinel = seed(baseline)
    report['baseline'] = before
    report['candidate'] = upgrade(qa, 2103531, before, sentinel)
    release.save(REPORT, report)
    boot(qa, report)
    require(adb('shell', 'cat', PROFILE + '/userdata/' + sentinel.name) == sentinel.read_text(),
            'Profile marker lost on QA startup')
    return before, sentinel


def run():
    request = check_context()
    report = dict(status='INCOMPLETE', android_api=37, owner_profile_used=False,
                  shutdown='NOT_SELECTED', physical_acceptance=False)
    before, sentinel = candidate(request, report)
    recovery = fetch(request['Recovery'], 'combined529-recovery')
    report['recovery'] = upgrade(recovery, 2103532, before, sentinel)
    report['status'] = 'PASS_ANDROID_17_INSTALL_OVER_AND_QA_MODULE_ACTIVATION'
    release.save(REPORT, report)


if __name__ == '__main__':
    run()
