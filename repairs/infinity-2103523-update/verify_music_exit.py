"""Independent normal Exit after a completed native music scan on a disposable emulator."""
import base64
import json
import re
import sqlite3
import time
import zlib

from verify_android_update import (OUTPUT, PACKAGE, PROCESS, PROFILE, adb, observe, release, startup,
                                   require, check_context, candidate)

# Tagged stereo silence for this disposable library only.
SAMPLE = 'eJzt1PtTVGUcx/FDQAjJxZUAAXHlooFx2SBAZbFdXIR2EVguAiK24K5sLLu4LihlFqlZKYppqczgjNcyMxlhNJlkVLxmZjLlMMlkZWZmF2WU2VEn2k8fZ/JfaOZ5z5w55/V9nnnOL2eOSWfIkiQpUibJXDc/SQrwOam+LY0amxQZpN/w/iS3/g7vxCWFfeWvekhS62jXHp2hyZSqSEhLUCQle7oc5rocZofFqMy1msxWs6NZXlRjsMqzzUsdjXYjjjXYHebFjv/WC1XBmFqqG+sfH8pVmPi6lor1qizt7JI8tUavVAS6BkZrjW2B0a58/OUtklwSiUQikUgkEolEIpFIJBKJRCKRSCQSiUQikUj0/2/EWR4i1fE54F3IzUKtHoGeMFK9Rsi9mooNgDyWUBcKIc8GqiIaerKZqumFvJZTd89Do4qoKVMh72Lqcx3kM49adRl6qoKS7YRG51PDP0G+OZRhM+Snosp8If9s6uJSKCCMWvg7NCacur0Vkj1NnXOHxsqoqiYo0IvqSYMebZTi1VCQNxU4AAX7USv2QyFRVOV8aFw0dT4OCo2nhjqhsDjKeAoKn0G1rITGp1NBd6AIBZVYB01IpT6LgORrqL+zoYlrKXMyFLmKKtgLRb1JnRmEojdTUR1QTBvV/Ss0aSvVaocmb6NCvaBnuqhT96DYbkr/BhR3lKoLhab0UA9t0LMHqJAEKP4jav1cKGE7deg4lLiHmtgNJT2g3pFDiodURAn03D1q8kUoeYjq7IFSblDFD6Dnf6D61kGpN6n7gVDan1S9AUrvow5uhKaepGJ+gaZdoMKXQdO/oNZ4QxlXKVsOpBygnEoo8xJ1/ENoxmWqtB964RPqu2pItY/KC4bUOyhHK5S1m7rmhGZ2Ul5HIM1hqu1LKLuX2lsKzTpCZUZBOZuoHy9BuRuppl3Qi+1Ufiak7aAGtJDubSrDB8pbT+17HZr9FvXedSi/hfJsgwoGqf0eUOEVatoiSN9Pud+Cir6lNm2Dio9RDVehkjPUjY+h0q+o75OgOeeoXA1U9jP1wWGo/BrldgKq+I1KL4Pm/kEdiIcqnZTWAs0boQbHQVXD1PUV0Pw7lH0YeklHpXwKGbTUzitQtZpqV0E1Gso3BVpQQN1shIxzqOX//pNNVdSsdmhhOfX1X1Ctg/IfD5kXU1tqoZdfobYPQXWvUamrIUst1X8aqrdRmi7IaqKWxUI2A3WrEmrIoLLOQoumU98cHXE2h9j9Ex99WzFd/wBX1BLN'
TITLE = 'Infinity Scan Fixture'
PRIVATE = '/data/user/0/' + PACKAGE + '/files/infinity-checkpoint-close.json'
RESULT = OUTPUT / 'MUSIC-EXIT.json'


def scan(uid, report):
    rpc, until = startup.rpc, startup.until
    adb('forward', 'tcp:19090', 'tcp:9090')
    until(lambda: rpc('JSONRPC.Ping') == 'pong', 'Kodi readiness', 90)
    key = 'Library.IsScanningMusic'

    def idle():
        flags = rpc('XBMC.GetInfoBooleans', {'booleans': [key]})
        return {k.lower(): v for k, v in flags.items()}.get(key.lower()) is False

    def visible():
        result = rpc('AudioLibrary.GetSongs', {'properties': ['title', 'file'], 'includesingles': True})
        report['scan_rows'] = len(result.get('songs', []))
        report['fixture_title'] = any(s.get('title') == TITLE for s in result.get('songs', []))
        return any(s.get('title') == TITLE and s.get('file', '').endswith('/scan523/fixture.flac')
                   for s in result.get('songs', []))

    until(idle, 'idle library before requested scan', 60)
    require(not visible(), 'Emulator already contains this fixture')
    directory = '/sdcard/Android/data/' + PACKAGE + '/files/scan523/'
    track = OUTPUT / 'fixture.flac'
    track.write_bytes(zlib.decompress(base64.b64decode(SAMPLE)))
    adb('shell', 'mkdir', '-p', directory)
    adb('push', track, directory + 'fixture.flac')
    # Match the owner and SELinux labels used to stage the disposable profile.
    backing = '/data/media/0/Android/data/' + PACKAGE + '/files/scan523'
    adb('shell', 'chown', '-R', f'{uid}:{uid}', backing)
    adb('shell', 'restorecon', '-RF', backing)
    require(observe('shell', 'sha256sum', directory + 'fixture.flac').split()[0] ==
            release.sha(track), 'Fixture missing')
    report['fixture_bytes'] = track.stat().st_size
    release.save(RESULT, report)
    require(rpc('AudioLibrary.Scan', {'directory': directory, 'showdialogs': False}) == 'OK',
            'Music scan not accepted')
    try:
        until(lambda: visible() and idle(), 'new scanned song and finished scan', 90)
    finally:
        report['idle_after_scan'] = idle()
        log = observe('shell', 'cat', PROFILE + '/temp/kodi.log')
        report['scanner_events'] = [line[-210:] for line in log.splitlines()
                                    if re.search(r'scan523|MusicInfoScanner|music scan|scanning for music', line, re.I)][-12:]
        release.save(RESULT, report)


def durable_song():
    directory = PROFILE + '/userdata/Database'
    names = observe('shell', 'ls', directory).splitlines()
    files = [n for n in names if re.fullmatch(r'MyMusic\d+\.db', n)]
    require(len(files) == 1, 'Expected one disposable music database')
    name = files[0]
    for member in (name, name + '-wal', name + '-shm'):
        if member in names:
            adb('pull', directory + '/' + member, OUTPUT / member)
    db = sqlite3.connect((OUTPUT / name).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        row = db.execute('SELECT count(*) FROM song WHERE strTitle = ?', (TITLE,)).fetchone()
        return row == (1,) and db.execute('PRAGMA quick_check').fetchone() == ('ok',)
    finally:
        db.close()


def run():
    request = check_context()
    report = dict(status='INCOMPLETE', android_api=37, owner_profile_used=False, physical_acceptance=False)
    before, marker = candidate(request, report)
    pid = report['boot']['engine_pid']
    release.save(RESULT, report)
    scan(before['uid'], report)
    require(observe('shell', 'pidof', PROCESS) == str(pid), 'Scan lost engine')
    report['scan_completed_with_new_song'] = True
    release.save(RESULT, report)
    adb('shell', 'am', 'start', '-n', PACKAGE + '/.InfinityPowerControlActivity',
        '-a', PACKAGE + '.action.CLOSE_KODI')
    end = time.monotonic() + 45
    record = {}
    while time.monotonic() < end:
        try:
            record = json.loads(observe('shell', 'cat', PRIVATE))
        except ValueError:
            record = {}
        if record.get('pid') == pid and record.get('phase') in ('COMPLETE', 'CHECKPOINT_FAILED'):
            break
        time.sleep(.35)
    native = record.get('native_receipt') or record.get('last_native_status') or {}
    report['exit'] = {k: record.get(k) for k in (
        'phase', 'pid', 'error', 'total_duration_ms', 'checkpoint_saved', 'authorization_consumed',
        'process_death_confirmed', 'whole_package_death_confirmed', 'exit_policy')}
    report['safety'] = {k: native.get(k) for k in (
        'essential_writes_sealed', 'essential_writes_durable', 'essential_write_blockers',
        'blocking_jobs', 'required_jobs', 'unknown_job_owners', 'active_native_writers')}
    release.save(RESULT, report)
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
    require(durable_song(), 'Song or music database integrity check failed')
    report.update(status='PASS_MUSIC_SCAN_NORMAL_EXIT', song_preserved=True, engine_absence_verified=True)
    release.save(RESULT, report)


if __name__ == '__main__':
    run()
