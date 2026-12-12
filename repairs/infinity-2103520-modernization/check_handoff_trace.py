"""Compare the request 74 overlap signature to a filtered 520 capture, offline."""
from collections import defaultdict
from pathlib import Path
import sys
import zipfile
from review_events import milestone


def compare(records):
    requests, workers = defaultdict(list), defaultdict(list)
    loss, partial = set(), set()
    created = returned = fresh = 0
    for raw in records:
        if not raw.startswith('{'):
            _, _, pid, _, tag, body = raw.rstrip().split(' ', 5)
            if tag != 'Kodi':
                continue
            if not milestone(body):
                raise ValueError('Unexpected startup record')
            event = dict(field.split('=', 1) for field in body.split()[1:])
            request, invoker, tid, us = (int(event[k]) for k in ('request', 'invoker', 'tid', 'us'))
            stage = event['stage']
            if stage == 'trace.overflow':
                loss.add(pid)
            created += stage == 'interpreter.create'
            returned += stage == 'interpreter.returned'
            fresh += stage == 'dispatch.fresh'
            if request:
                requests[pid, tid, request].append((us, stage, invoker))
            if invoker >= 0:
                workers[pid, invoker].append((us, stage, tid))
    matches = 0
    for (pid, caller, req), events in requests.items():
        locked = sorted((us, inv) for us, stage, inv in events if stage == 'dispatch.locked')
        dispatched = [(us, inv) for us, stage, inv in events if stage == 'dispatch.fresh']
        if len(locked) != 2 or len(dispatched) != 1 or pid in loss:
            continue
        (first, previous), (last, current) = locked
        when, new = dispatched[0]
        if previous < 0 or previous != current or new < 0 or new == previous or last > when:
            continue
        partial.add((pid, caller, req))
        finished = [(us, tid) for us, stage, tid in workers[pid, previous]
                    if us < first and stage == 'execution.finished']
        restores = [(us, tid) for us, stage, tid in workers[pid, new]
                    if us >= when and stage == 'gil.restore_wait']
        if not finished or not restores or max(finished)[1] == min(restores)[1]:
            continue
        if any(stage.startswith('interpreter.') or stage in ('gil.wait', 'gil.acquired')
               for us, stage, tid in workers[pid, new] if us <= min(restores)[0]):
            continue
        # Require another caller inside the first caller's dispatch window.
        if any(first < us < last and stage == 'lookup.locked'
               for (p, t, r), other in requests.items() if p == pid and t != caller and r != req
               for us, stage, inv in other):
            matches += 1
    return dict(creation=created, returned=returned, fresh=fresh, loss_pids=len(loss),
                reassigned=len(partial), overlap_with_restore=matches)


def controlled():
    # Relative monotonic spacing from the separate retained incident. All thread
    # and process numbers are fixture labels. No PID was present in that source.
    def sample(stage, us, inv, req, tid, pid=1):
        return (f'01-01 00:00:00.000 {pid} 80 Kodi InfinityStartupTrace stage={stage} '
                f'request={req} invoker={inv} tid={tid} us={us} value=0 flags=0 tracked=1')
    rows = [sample('execution.finished', 1, 69, 0, 1),
            sample('dispatch.locked', 10, 69, 74, 2),
            sample('lookup.locked', 13, -1, 75, 3),
            sample('dispatch.locked', 24, -1, 75, 3),
            sample('dispatch.locked', 31, 69, 74, 2),
            sample('dispatch.fresh', 53, 70, 74, 2),
            sample('gil.restore_wait', 264, 70, 0, 4)]
    def count(stream):
        return compare(stream)['overlap_with_restore']
    assert count(rows) == count(reversed(rows)) == 1
    assert count(rows[1:]) == 0
    assert count(rows + [sample('interpreter.create', 74, 70, 0, 4)]) == 0
    assert count(rows + [sample('trace.overflow', 60, -1, 0, 6)]) == 0
    for index, other in [(2, sample('lookup.locked', 13, -1, 75, 3, 2)),
                         (2, sample('lookup.locked', 30, -1, 75, 2)),
                         (4, sample('dispatch.locked', 31, 69, 74, 5)),
                         (5, sample('dispatch.reused', 53, 69, 74, 2)),
                         (6, sample('gil.restore_wait', 264, 70, 0, 1)),
                         (6, sample('gil.restore_wait', 264, 70, 0, 4, 2))]:
        assert count(rows[:index] + [other] + rows[index + 1:]) == 0


if __name__ == '__main__':
    if not __debug__:
        raise ValueError('Assertions required')
    controlled()
    with zipfile.ZipFile(Path(sys.argv[1])) as z:
        if z.getinfo('events.txt').file_size > 16 * 1024 * 1024:
            raise ValueError('Unexpected event size')
        print(compare(z.read('events.txt').decode().splitlines()))
