"""Independent Android 17 normal Exit and live-lock refusal. Disposable emulators only."""
import json
import os
import re
import time
from verify_android_locks import (OUTPUT, PACKAGE, PROCESS, PROFILE, adb, observe, release,
                                  startup, require, check_context, candidate, ADDON, DIRECTORY,
                                  launch_and_verify)


RESULT = OUTPUT / 'LOCK-EXIT.json'
PRIVATE = '/data/user/0/' + PACKAGE + '/files/infinity-checkpoint-close.json'


def monitor_events(pid):
    log = observe('logcat', '-d', '-v', 'raw', '--pid=' + str(pid), '-s', 'Kodi:I')
    return re.findall(r'INFINITY529_MONITOR_(WAITING|RECEIVED|CLOSED)\b', log)


def exercise(pid, report):
    rpc, until = startup.rpc, startup.until
    adb('forward', 'tcp:19090', 'tcp:9090')
    until(lambda: rpc('JSONRPC.Ping') == 'pong', 'Existing Kodi process readiness', 90)
    details = rpc('Addons.GetAddonDetails', {'addonid': ADDON, 'properties': ['enabled']})['addon']
    if not details['enabled']:
        require(rpc('Addons.SetAddonEnabled', {'addonid': ADDON, 'enabled': True}) == 'OK',
                'Test script unavailable')
    require(rpc('Addons.ExecuteAddon', {'addonid': ADDON, 'wait': False}) == 'OK', 'Fixture refused')

    def finished():
        events, _ = startup.records(str(pid))
        owner = next((e for e in events if e['stage'] == 'interpreter.create' and e['addon'] == ADDON), None)
        if not owner:
            return False
        report['fixture_stages'] = {e['stage']: e['value'] for e in events
                                    if e['invoker'] == owner['invoker'] and e['tid'] == owner['tid']}
        if report['case'] == 'nested':
            report['before_exit'] = monitor_events(pid)
            return report['before_exit'] == ['WAITING']
        return 'execution.finished' in report['fixture_stages']

    try:
        until(finished, 'Embedded Python fixture execution', 60)
    finally:
        log = observe('logcat', '-d', '-v', 'raw', '--pid=' + str(pid), '-s', 'Kodi:I')
        report['fd_checks'] = re.findall(r'LOCK529_FSTAT (\d+) (\d+) (\d+)', log)
        report['after_close'] = re.findall(r'LOCK531_CLOSE (\d+) (gone|occupied|unknown)', log)
        report['denied_classes'] = re.findall(r'LOCK531_DENIED (\d+) ([a-z]+) ([a-z_]+)', log)
        report['marker'] = re.findall(r'LOCK529_TEST_DONE (\d+) ([01])', log)
        if not report['marker'] and not report.get('before_exit'):
            kodi = observe('shell', 'cat', PROFILE + '/temp/kodi.log')
            report['fixture_diagnostics'] = [line[-200:] for line in (log + '\n' + kodi).splitlines()
                                             if 'script.infinityqa.locks' in line or
                                             re.search(r'Error (?:Type|Contents):|\w+Error:', line)][-18:]
        release.save(RESULT, report)
    stages = report['fixture_stages']
    if report['case'] == 'nested':
        require('execution.finished' not in stages and not report['marker'] and
                report['before_exit'] == ['WAITING'], 'Monitor did not keep the invocation active')
    else:
        require(stages['execution.finished'] == 0 and stages.get('bytecode.returned') == 0
                and len(report['marker']) == 1 and int(report['marker'][0][0]) >= 2
                and int(report['marker'][0][1]) == int(report['case'] == 'duplicate'),
                'Script did not complete the requested case')
    require(observe('shell', 'pidof', PROCESS) == str(pid), 'Lost engine during script')
    require(adb('shell', 'cat', DIRECTORY + '/embedded-settings.lock') == 'x' * 19, 'Buffer loss')


def sample_emulator_handles(pid, report, stage):
    # Independent point-in-time observation by adbd on the disposable
    # emulator. Filter on device and bound the output. This sample is
    # never authority to grant a checkpoint.
    if observe('shell', 'pidof', PROCESS) != str(pid):
        return
    query = ("set -o pipefail; ls -l /proc/%d/fd 2>/dev/null | "
             "awk '/ -> / {n++} /script[.]infinityqa[.]locks\\/embedded-(settings|service)[.]lock/ {m++} "
             "END{print n+0,m+0}'") % int(pid)
    pair = observe('shell', query).strip()
    sample = dict(stage=stage)
    if re.fullmatch(r'[0-9]+ [0-9]+', pair):
        sample['visible'], sample['fixture_handles'] = map(int, pair.split())
    report.setdefault('external_samples', []).append(sample)


def run():
    request = check_context()
    case = os.environ['LOCK_CASE']
    require(case in ('closed', 'duplicate', 'nested'), 'Unknown fixture')
    report = dict(status='INCOMPLETE', case=case, android_api=37,
                  owner_profile_used=False, physical_acceptance=False)
    try:
        _, marker = candidate(request, report)
    finally:
        if not report.get('boot', {}).get('complete'):
            report['launch_pid'] = observe('shell', 'pidof', PROCESS)
            report['crash_present'] = PACKAGE in observe('logcat', '-d', '-b', 'crash')
            report['main_log_trace_events'] = observe('logcat', '-d', '-b', 'main', '-v', 'raw',
                                                       '-s', 'Kodi:I').count('InfinityStartupTrace stage=')
        release.save(RESULT, report)
    pid = report['boot']['engine_pid']
    release.save(RESULT, report)
    exercise(pid, report)
    adb('shell', 'am', 'start', '-n', PACKAGE + '/.InfinityPowerControlActivity',
        '-a', PACKAGE + '.action.CLOSE_KODI')
    end = time.monotonic() + 45
    record = {}
    next_sample = time.monotonic() + 2
    while time.monotonic() < end:
        if time.monotonic() >= next_sample:
            sample_emulator_handles(pid, report, 'requested')
            next_sample = time.monotonic() + 8
        try:
            record = json.loads(observe('shell', 'cat', PRIVATE))
        except ValueError:
            record = {}
        if record.get('pid') == pid and record.get('phase') in ('COMPLETE', 'CHECKPOINT_FAILED'):
            break
        time.sleep(.35)
    if record.get('pid') == pid and record.get('phase') == 'CHECKPOINT_FAILED':
        sample_emulator_handles(pid, report, 'failed')
    native = record.get('native_receipt') or record.get('last_native_status') or {}
    report['exit'] = {k: record.get(k) for k in (
        'phase', 'pid', 'error', 'total_duration_ms', 'checkpoint_saved', 'authorization_consumed',
        'process_death_confirmed', 'whole_package_death_confirmed', 'exit_policy')}
    report['safety'] = {k: native.get(k) for k in (
        'essential_writes_sealed', 'essential_writes_durable', 'essential_write_blockers',
        'blocking_jobs', 'required_jobs', 'unknown_job_owners', 'active_native_writers')}
    release.save(RESULT, report)
    if case == 'nested':
        report['monitor_events'] = monitor_events(pid)
        release.save(RESULT, report)
        require(report['monitor_events'] == ['WAITING', 'RECEIVED', 'CLOSED'],
                'Missing or out-of-order cooperative retirement')
    if case == 'duplicate':
        require(record.get('pid') == pid and record.get('phase') == 'CHECKPOINT_FAILED'
                and not record.get('authorization_consumed') and not record.get('process_death_confirmed')
                and not native.get('essential_writes_durable')
                and 'pending_protected_file_lock_transaction:flock:retired:' in
                json.dumps(native.get('essential_write_blockers'))
                and observe('shell', 'pidof', PROCESS) == str(pid), 'Duplicate lock did not block Exit')
        report.update(status='PASS_RETAINED_DUPLICATE_BLOCKED_EXIT', engine_still_alive=True)
        release.save(RESULT, report)
        return
    require(record.get('pid') == pid and record.get('phase') == 'COMPLETE' and
            record.get('exit_policy') == 'essential_first_process_exit_v1' and
            all(record.get(k) is True for k in ('checkpoint_saved', 'authorization_consumed',
                                                 'process_death_confirmed')), 'Normal Exit failed, see receipt')
    require(native['essential_writes_sealed'] and native['essential_writes_durable'] and
            not native['essential_write_blockers'] and not native.get('blocking_jobs') and
            not native.get('unknown_job_owners'), 'Unsafe exit evidence')
    processes = adb('shell', 'ps', '-A', '-o', 'PID,NAME').splitlines()
    require(len(processes) > 2 and all(row.split()[0] != str(pid) and row.split()[-1] != PROCESS
                                       for row in processes if row.strip()), 'Engine still present')
    require(adb('shell', 'cat', PROFILE + '/userdata/' + marker.name) == marker.read_text(),
            'Profile marker changed')
    require(adb('shell', 'cat', DIRECTORY + '/embedded-settings.lock') == 'x' * 19, 'Lock fixture lost')
    report.update(engine_absence_verified=True, lock_file_preserved=True)
    release.save(RESULT, report)
    status = launch_and_verify(report['boot']['installed_module_sha256'], with_trace=True)
    report['relaunch'] = status
    release.save(RESULT, report)
    require(status['complete'] and status['engine_pid'] != pid and
            adb('shell', 'cat', PROFILE + '/userdata/' + marker.name) == marker.read_text(),
            'Failed same-profile relaunch')
    startup.until(lambda: startup.rpc('JSONRPC.Ping') == 'pong', 'Relaunch readiness', 90)
    report.update(status='PASS_NORMAL_EXIT_AND_RELAUNCH')
    release.save(RESULT, report)


if __name__ == '__main__':
    run()
