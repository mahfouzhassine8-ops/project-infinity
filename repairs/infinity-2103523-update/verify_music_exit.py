"""Independent normal Exit after a completed native music scan on a disposable emulator."""
import base64
import json
import re
import sqlite3
import time
import zlib

from verify_android_update import (OUTPUT, PACKAGE, PROCESS, PROFILE, adb, observe, release, startup,
                                   require, check_context, candidate)

# Four seconds of synthesized silence with FLAC title metadata. No personal media.
SAMPLE = 'eJxN0V1IU3EcxvF/7rjmy7KpramVJ8vmspbT5oKcYKkQLmgZVATRtI1O6YR5Ti+SZVTUhRVkF71eVDfe2EVEd4O6iAhi9EIXsYhCL0SKDEJGEOv3vaqLA5/zwvnzPE8iEtuulKrTxrQxpUqUctpm1bxSv1VhNq2/v/LNujnzqL1+t5q6oNRgqXwaiR1PtAb8IX+gqUWT+xq5TMMciId3JBNG0jBP6b39saTebZw0rVTcIa9jA33WYDjaUY5TpjFs/vs22lEpT+PJ/qHD8VT4/5/nc0GHssnLo51wEYfZ22CBU/j4CbQVCz+/hlqt8MB9WOgRhj5Cu0t4PgoXu4U/fNCxVVh0FRa1cf4CLA4K356BJc3CtB2WeoVbjkGnLtxTAZf4hF/uwDK/cHwaLh0WTr2BLlP4fBKWjwotHVaMCKv2wcoh4d0gXHZEOL8TumPCzhdweULYkIaeHmGmGlZFhA/6YHWX0D0Ha7YJR67DFXuF+TxcuUs4cQmu2i/0lsHag8KeE1CfJrwBV89QiQvWfSf8Lbhmjkq+wrV5wo/D+hyV/ILrfhL+NPQuUIkGG7KM9RD6PjFhFq7/wFi9sPEdEzbCDS8ZqxtufMaE7dD/irGewk0ZJszApgnC/4GBG1RyETbfI7wTttymEgtuvkZ4DwxeppJDsPUc4WfzOcsRKjhLP6PZv+4jAN0='
TITLE = 'Infinity Scan Fixture'
PRIVATE = '/data/user/0/' + PACKAGE + '/files/infinity-checkpoint-close.json'
RESULT = OUTPUT / 'MUSIC-EXIT.json'


def scan():
    rpc, until = startup.rpc, startup.until
    adb('forward', 'tcp:19090', 'tcp:9090')
    until(lambda: rpc('JSONRPC.Ping') == 'pong', 'Kodi readiness', 90)
    key = 'Library.IsScanningMusic'

    def idle():
        flags = rpc('XBMC.GetInfoBooleans', {'booleans': [key]})
        return {k.lower(): v for k, v in flags.items()}.get(key.lower()) is False

    def visible():
        result = rpc('AudioLibrary.GetSongs', {'properties': ['title', 'file']})
        return any(s.get('title') == TITLE and s.get('file', '').endswith('/scan523/fixture.flac')
                   for s in result.get('songs', []))

    until(idle, 'idle library before requested scan', 60)
    require(not visible(), 'Emulator already contains this fixture')
    directory = '/sdcard/Android/data/' + PACKAGE + '/files/scan523/'
    track = OUTPUT / 'fixture.flac'
    track.write_bytes(zlib.decompress(base64.b64decode(SAMPLE)))
    adb('shell', 'mkdir', '-p', directory)
    adb('push', track, directory + 'fixture.flac')
    require(rpc('AudioLibrary.Scan', {'directory': directory, 'showdialogs': False}) == 'OK',
            'Music scan not accepted')
    until(lambda: visible() and idle(), 'new scanned song and finished scan', 90)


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
    scan()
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
